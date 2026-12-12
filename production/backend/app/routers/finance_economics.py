import csv
import io
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from fastapi import APIRouter, Depends, HTTPException, Response, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.database import get_db
from app.config import get_settings
from app.models import User, MobileTripSession, FinanceChargingCost
from app.models.finance import FinancePartner, FinanceAsset, FinanceEarningsOutbox
from app.models.finance_economics import FinanceRateCard
from app.schemas.finance_economics import (
    RateCommand,
    AssignRates,
    TripCommand,
    ExpenseCommand,
    CoverageCommand,
    AdminAmountCommand,
)
from app.services.auth import get_current_user, require_roles
from app.schemas.api import ok
from app.services.audit import record_security_event
from app.services.finance_access import require_finance_scope, assert_finance_asset
from app.services.finance_economics import (
    driver_scope,
    lock_asset,
    rate_dict,
    publish_rate,
    record_statement,
    record_expense,
    record_coverage,
    record_admin_amount,
)
from app.services.finance_daily import daily_summary
from app.routers.finance import finance_gate

router = APIRouter(
    prefix="/finance/economics",
    tags=["finance economics"],
    dependencies=[Depends(finance_gate)],
)
admin_router = APIRouter(
    prefix="/admin/finance",
    tags=["finance economics admin"],
    dependencies=[Depends(finance_gate), Depends(require_roles("trickee_admin"))],
)


def mobile_gate(response: Response, user: User = Depends(require_roles("driver"))):
    response.headers["Cache-Control"] = "no-store"
    if not get_settings().finance_enabled:
        raise HTTPException(404, "Finance workspace is not enabled")


driver_router = APIRouter(
    prefix="/mobile/finance/economics",
    tags=["driver earnings"],
    dependencies=[Depends(mobile_gate)],
)

from app.services.driver_insights import Preview as InsightsPreview


@driver_router.get('/insights')
def driver_insights(asset_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    from app.services.driver_insights import dashboard
    return ok(dashboard(db, user, asset_id))


@driver_router.post('/insights/preview')
def driver_insights_preview(asset_id: str, body: InsightsPreview, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    from app.services.driver_insights import preview_result
    return ok(preview_result(db, user, asset_id, body))


@driver_router.get('/insights/day')
def driver_insights_day(asset_id: str, day: date, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    from app.services.driver_insights import assigned
    from app.services.finance_dealer_daily import daily_details
    return ok(daily_details(db, assigned(db, user, asset_id), asset_id, day))


@driver_router.get('/insights/energy-plan')
def driver_energy_plan(asset_id: str, route_km: float = Query(10, ge=0, le=500), reserve_pct: float = Query(15, ge=0, le=50), end: date | None = None, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    from app.services.driver_insights import assigned
    from app.services.soc_energy_planning import asset_plan
    scope = assigned(db, user, asset_id)
    return ok(asset_plan(db, scope, asset_id, route_km, reserve_pct, end=end))


@driver_router.get('/insights/battery')
def driver_insights_battery(asset_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    from app.services.driver_insights import assigned
    from app.routers.soc5 import internal
    scope = assigned(db, user, asset_id)
    return ok(internal('/v1/vehicle', {'tenant': scope.partner_id, 'vehicle': asset_id, 'comparison': 'false'}))


@driver_router.get('/insights/export.csv')
def driver_insights_export(asset_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    from app.services.driver_insights import dashboard, export_report
    return Response(export_report(dashboard(db, user, asset_id)), media_type='text/csv', headers={'Cache-Control': 'no-store', 'Content-Disposition': 'attachment; filename="trickee-driver-insights.csv"'})


def dates(db, partner_id, start_date, end_date):
    partner = db.get(FinancePartner, partner_id)
    finish = end_date or datetime.now(ZoneInfo(partner.timezone)).date()
    begin = start_date or finish - timedelta(days=29)
    if finish < begin or (finish - begin).days > 92:
        raise HTTPException(422, "Choose up to 93 calendar days")
    return begin, finish


def saved(db, user, partner_id, kind, action):
    try:
        result = action()
        record_security_event(
            db, event_type=kind, user=user, metadata={"partner_id": partner_id}
        )
        db.commit()
        return ok(result)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            409, "A concurrent submission changed this record. Refresh and review"
        )


def owner_for(command, user, driver=False):
    owner = user.driver_id if driver else command.owner_key or "asset"
    if driver and command.owner_key not in {None, owner}:
        raise HTTPException(
            403, "Only your own expenses and daily records can be changed"
        )
    return owner


@admin_router.post("/rates")
def create_rate(
    command: RateCommand,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_finance_scope(db, user, command.partner_id)
    return saved(
        db,
        user,
        command.partner_id,
        "finance_rate_published",
        lambda: publish_rate(db, command, user),
    )


class RateStatus(BaseModel):
    model_config = ConfigDict(extra="forbid")
    partner_id: str
    is_active: bool


@admin_router.patch("/rates/{rate_id}")
def rate_status(
    rate_id: str,
    command: RateStatus,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_finance_scope(db, user, command.partner_id)
    row = (
        db.query(FinanceRateCard)
        .filter_by(id=rate_id, partner_id=command.partner_id)
        .first()
    )
    if not row:
        raise HTTPException(404, "Rate card not found")

    def update():
        row.is_active = command.is_active
        return rate_dict(row)

    return saved(db, user, command.partner_id, "finance_rate_status", update)


@admin_router.post("/assets/{asset_id}/rates")
def assign_rate(
    asset_id: str,
    command: AssignRates,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    scope = require_finance_scope(db, user, command.partner_id)
    asset = lock_asset(db, scope, asset_id)
    ids = set(command.rate_card_ids)
    found = (
        db.query(FinanceRateCard.id)
        .filter(
            FinanceRateCard.partner_id == scope.partner_id,
            FinanceRateCard.id.in_(ids),
            FinanceRateCard.is_active.is_(True),
        )
        .all()
    )
    if {row[0] for row in found} != ids:
        raise HTTPException(404, "An assigned rate card is unavailable in this company")

    def update():
        asset.mapping = {**asset.mapping, "economics_rate_card_ids": sorted(ids)}
        return dict(asset_id=asset.id, rate_card_ids=sorted(ids))

    return saved(db, user, scope.partner_id, "finance_asset_rates_assigned", update)


@router.get("/rates")
def list_rates(
    partner_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_finance_scope(db, user, partner_id)
    rows = (
        db.query(FinanceRateCard)
        .filter_by(partner_id=partner_id)
        .order_by(FinanceRateCard.created_at.desc())
        .limit(501)
        .all()
    )
    if len(rows) > 500:
        raise HTTPException(
            422, "Archive unused rate cards before loading more than 500"
        )
    return ok([rate_dict(row) for row in rows])


@router.get("/assets")
def finance_assets(
    partner_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_finance_scope(db, user, partner_id)
    assets = (
        db.query(FinanceAsset)
        .filter_by(partner_id=partner_id, data_tag="finance")
        .order_by(FinanceAsset.external_asset_id)
        .limit(501)
        .all()
    )
    if len(assets) > 500:
        raise HTTPException(
            422, "This pilot supports up to 500 finance assets per company"
        )
    return ok(
        [
            dict(
                id=a.id,
                label=a.label or a.external_asset_id,
                rate_card_ids=a.mapping.get("economics_rate_card_ids", []),
            )
            for a in assets
        ]
    )


@router.get("")
def finance_daily(
    partner_id: str,
    asset_id: str,
    start_date: date | None = None,
    end_date: date | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    scope = require_finance_scope(db, user, partner_id)
    begin, finish = dates(db, partner_id, start_date, end_date)
    return ok(daily_summary(db, scope, asset_id, begin, finish))


@router.get("/export.csv")
def export_daily(
    partner_id: str,
    asset_id: str,
    start_date: date | None = None,
    end_date: date | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    scope = require_finance_scope(db, user, partner_id)
    begin, finish = dates(db, partner_id, start_date, end_date)
    data = daily_summary(db, scope, asset_id, begin, finish)
    record_security_event(db, event_type="finance_daily_export", user=user, metadata={"partner_id": scope.partner_id, "asset_id": asset_id})
    db.commit()
    return daily_csv(data)


def daily_csv(data, *, driver=False):
    columns = [
        "date",
        "asset_label",
        "driver_reference",
        "currency",
        "gross",
        "payout",
        "energy_cost",
        "other_expenses",
        "charging_cash_paid",
        "net",
        "cash_after_recorded_costs",
        "complete",
        "reported_trip_count",
        "estimated_trip_count",
        "documented_trip_count",
        "unresolved_trip_count",
        "energy_cost_source",
        "charging_estimated_cost",
        "charging_cost_total",
        "estimated_cash_after_costs",
        "missing_charging_cost_count",
        "evidence_status", "activity_revision", "reporting_at",
    ]
    if driver:
        columns.remove("driver_reference")
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(columns)

    def safe(value):
        return (
            "'" + value
            if isinstance(value, str)
            and value.lstrip().startswith(("=", "+", "-", "@"))
            else value
        )

    for row in data["daily"]:
        writer.writerow([safe(row.get(c)) for c in columns])
    return Response(
        out.getvalue(),
        media_type="text/csv",
        headers={
            "Content-Disposition": 'attachment; filename="finance-daily-net.csv"',
            "Cache-Control": "no-store",
        },
    )


@driver_router.get("/export.csv")
def driver_export_daily(
    asset_id: str,
    start_date: date | None = None,
    end_date: date | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    scope = driver_scope(db, user, asset_id)
    begin, finish = dates(db, scope.partner_id, start_date, end_date)
    data = daily_summary(db, scope, asset_id, begin, finish, user.driver_id)
    record_security_event(db, event_type="driver_daily_export", user=user, metadata={"asset_id": asset_id})
    db.commit()
    return daily_csv(data, driver=True)


@admin_router.post("/economics/expenses")
def admin_expense(
    command: ExpenseCommand,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if not command.partner_id:
        raise HTTPException(422, "Select the finance company")
    scope = require_finance_scope(db, user, command.partner_id)
    return saved(
        db,
        user,
        scope.partner_id,
        "finance_expense_recorded",
        lambda: record_expense(db, scope, command, user, owner_for(command, user)),
    )


@admin_router.post("/economics/coverage")
def admin_coverage(
    command: CoverageCommand,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if not command.partner_id:
        raise HTTPException(422, "Select the finance company")
    scope = require_finance_scope(db, user, command.partner_id)
    return saved(
        db,
        user,
        scope.partner_id,
        "finance_day_coverage",
        lambda: record_coverage(db, scope, command, user, owner_for(command, user)),
    )


@driver_router.get("/context")
def driver_context(
    db: Session = Depends(get_db), user: User = Depends(get_current_user)
):
    if not user.driver_id:
        return ok({"assets": []})
    historical = {
        r[0]
        for r in db.query(FinanceEarningsOutbox.asset_id)
        .join(
            MobileTripSession, MobileTripSession.id == FinanceEarningsOutbox.origin_id
        )
        .filter(
            FinanceEarningsOutbox.origin == "mobile_session",
            MobileTripSession.driver_id == user.driver_id,
            MobileTripSession.user_id == user.id,
        )
        .all()
    }
    historical.update(
        r[0]
        for r in db.query(FinanceChargingCost.asset_id)
        .filter_by(user_id=user.id, driver_id=user.driver_id)
        .distinct()
    )
    rows = (
        db.query(FinanceAsset)
        .join(FinancePartner)
        .filter(FinancePartner.is_active.is_(True), FinanceAsset.data_tag == "finance")
        .all()
    )
    assets = []
    for asset in rows:
        mapped = (
            asset.enrollment_active and asset.operational_driver_id == user.driver_id
        )
        if not mapped and asset.id not in historical:
            continue
        partner = db.get(FinancePartner, asset.partner_id)
        cards = (
            db.query(FinanceRateCard)
            .filter(
                FinanceRateCard.partner_id == partner.id,
                FinanceRateCard.id.in_(
                    asset.mapping.get("economics_rate_card_ids", [])
                ),
                FinanceRateCard.is_active.is_(True),
            )
            .all()
            if mapped
            else []
        )
        assets.append(
            dict(
                id=asset.id,
                partner_id=partner.id,
                partner_name=partner.name,
                label=asset.label or asset.external_asset_id,
                timezone=partner.timezone,
                can_write=mapped,
                history=({k:asset.mapping["oem_history"].get(k) for k in ("start_date","end_date","dataset_version")} if get_settings().oem_showcase_enabled and get_settings().environment.lower() not in {"prod","production"} and asset.mapping.get("oem_history",{}).get("simulated_driver_id")==user.driver_id else None),
                rates=[rate_dict(r) for r in cards],
            )
        )
    return ok(dict(assets=assets, automatic_bill_collection="blocked"))


@driver_router.get("")
def driver_daily(
    asset_id: str,
    start_date: date | None = None,
    end_date: date | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    scope = driver_scope(db, user, asset_id)
    begin, finish = dates(db, scope.partner_id, start_date, end_date)
    return ok(daily_summary(db, scope, asset_id, begin, finish, user.driver_id))


@driver_router.get("/trips/{session_id}")
def driver_trip(
    session_id: str,
    asset_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    scope = driver_scope(db, user, asset_id)
    trip = (
        db.query(MobileTripSession)
        .filter_by(
            id=session_id, user_id=user.id, driver_id=user.driver_id, status="completed"
        )
        .first()
    )
    if not trip or not trip.ended_at:
        raise HTTPException(404, "Your completed trip was not found")
    day = (
        trip.ended_at.replace(tzinfo=timezone.utc)
        .astimezone(ZoneInfo(db.get(FinancePartner, scope.partner_id).timezone))
        .date()
    )
    result = daily_summary(db, scope, asset_id, day, day, user.driver_id)
    row = next((r for r in result["trips"] if r["session_id"] == session_id), None)
    if not row:
        raise HTTPException(404, "Trip is not enrolled for finance earnings")
    return ok(row)


@driver_router.post("/trips/{session_id}/statement")
def driver_statement(
    session_id: str,
    command: TripCommand,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    scope = driver_scope(db, user, command.asset_id, write=True)
    job = (
        db.query(FinanceEarningsOutbox)
        .filter_by(
            partner_id=scope.partner_id,
            asset_id=command.asset_id,
            origin="mobile_session",
            origin_id=session_id,
        )
        .first()
    )
    if not job:
        raise HTTPException(404, "Trip is not enrolled for finance earnings")
    return saved(
        db,
        user,
        scope.partner_id,
        "finance_trip_statement",
        lambda: record_statement(db, scope, job.id, command, user, user.driver_id),
    )


@driver_router.post("/expenses")
def driver_expense(
    command: ExpenseCommand,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    scope = driver_scope(db, user, command.asset_id, write=True)
    if command.partner_id not in {None, scope.partner_id}:
        raise HTTPException(403, "Company does not match your assigned asset")
    return saved(
        db,
        user,
        scope.partner_id,
        "finance_driver_expense",
        lambda: record_expense(
            db, scope, command, user, owner_for(command, user, True)
        ),
    )


@driver_router.post("/coverage")
def driver_coverage(
    command: CoverageCommand,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    scope = driver_scope(db, user, command.asset_id, write=True)
    if command.partner_id not in {None, scope.partner_id}:
        raise HTTPException(403, "Company does not match your assigned asset")
    return saved(
        db,
        user,
        scope.partner_id,
        "finance_driver_day_coverage",
        lambda: record_coverage(
            db, scope, command, user, owner_for(command, user, True)
        ),
    )


@admin_router.post("/economics/trips/{job_id}/amount")
def admin_trip_amount(
    job_id: str,
    command: AdminAmountCommand,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    scope = require_finance_scope(db, user, command.partner_id)
    return saved(
        db,
        user,
        scope.partner_id,
        "finance_admin_trip_amount",
        lambda: record_admin_amount(db, scope, job_id, command, user),
    )
