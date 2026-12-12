"""Partner-scoped finance workspace and audited administration."""

import csv
import io
from datetime import datetime, timedelta, date
from decimal import Decimal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from typing import Any, Literal
from fastapi import APIRouter, Depends, HTTPException, Response, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session
from app.database import get_db
from app.config import get_settings
from app.models import User, AccessRequest, Vehicle, Driver, MobileTripSession
from app.models.finance import (
    FinancePartner,
    FinanceMembership,
    FinanceAsset,
    FinanceInsurancePlan,
    FinanceInsuranceDecision,
    FinanceAssessment,
    FinanceEarningsOutbox,
    FinanceRideEarnings,
)
from app.schemas.api import ok
from app.services.auth import get_current_user, require_roles
from app.services.audit import record_security_event
from app.services.finance_access import require_finance_scope, assert_finance_asset
from app.services.finance_ingest import import_records, utc_time, digest
from app.services.finance_metrics import asset_metrics, SLOTS
from app.services.finance_emi import StatementCsv
from app.services.finance_loan_estimate import LoanTerms
from app.services.finance_insurance_estimate import InsuranceTerms
from app.services.finance_forecast import EmiForecastTerms, RenewalForecastTerms
from app.services.finance_earnings import accept_bill, earnings_summary, amount
from app.services.finance_insurance import assess, payment_summary


def finance_gate(
    response: Response,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    if not get_settings().finance_enabled:
        raise HTTPException(404, "Finance workspace is not enabled")
    if (
        not user.is_active
        or user.deleted_at
        or user.role not in {"finance_partner", "trickee_admin", "fleet_operator"}
    ):
        raise HTTPException(403, "Finance access required")
    audit_read = user.role == "trickee_admin"
    yield
    # Commit explicit admin access audit events even on endpoints that only read data.
    if audit_read:
        db.commit()


router = APIRouter(
    prefix="/finance", tags=["finance"], dependencies=[Depends(finance_gate)]
)
admin_router = APIRouter(
    prefix="/admin/finance",
    tags=["finance admin"],
    dependencies=[Depends(finance_gate), Depends(require_roles("trickee_admin"))],
)
driver_router = APIRouter(prefix="/mobile/finance", tags=["driver finance submissions"])


def window(start: str | None, end: str | None, timezone_name="UTC"):
    try:
        from datetime import timezone
        def parse(value, exclusive=False):
            if len(value) == 10:
                day = date.fromisoformat(value)+(timedelta(days=1) if exclusive else timedelta())
                return datetime.combine(day, datetime.min.time(), ZoneInfo(timezone_name)).astimezone(timezone.utc).replace(tzinfo=None)
            return utc_time(value)
        finish = parse(end, True) if end else datetime.utcnow()
        begin = parse(start) if start else finish - timedelta(days=30)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    if not begin < finish or finish - begin > timedelta(days=366):
        raise HTTPException(422, "Select a period of 1–366 days")
    return begin, finish


def asset_dict(a):
    return {
        "id": a.id,
        "partner_id": a.partner_id,
        "data_tag": "finance",
        "source": a.source,
        "external_asset_id": a.external_asset_id,
        "label": a.label,
        "driver_reference": a.driver_reference if a.driver_verified else None,
        "driver_verified": a.driver_verified,
        "enrollment_active": a.enrollment_active,
        "has_history": bool(a.mapping.get("oem_history")),
    }


def latest_plan(db, scope, asset_id):
    return (
        db.query(FinanceInsurancePlan)
        .filter_by(partner_id=scope.partner_id, asset_id=asset_id, data_tag="finance")
        .filter(FinanceInsurancePlan.effective_at <= datetime.utcnow())
        .order_by(FinanceInsurancePlan.effective_at.desc())
        .first()
    )


@router.get("/partners")
def partners(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    query = db.query(FinancePartner)
    if user.auth_provider == "demo":
        from app.services.finance_demo import DEMO_PARTNERS
        query = query.filter(FinancePartner.id.in_(DEMO_PARTNERS))
    if user.role == "fleet_operator":
        from app.services.finance_access import fleet_partner_allowed
        query = query.filter(FinancePartner.id.in_(['dealer-finance-demo'] if fleet_partner_allowed(db,user,'dealer-finance-demo') else []))
    elif user.role != "trickee_admin":
        query = query.join(
            FinanceMembership, FinanceMembership.partner_id == FinancePartner.id
        ).filter(
            FinanceMembership.user_id == user.id,
            FinanceMembership.is_active.is_(True),
            FinancePartner.is_active.is_(True),
        )
    permitted = query.order_by(FinancePartner.name).all()
    metadata = db.query(FinanceAsset.partner_id, FinanceAsset.mapping).filter(FinanceAsset.partner_id.in_([p.id for p in permitted])).all()
    def history(partner_id):
        items = [mapping.get("oem_history", {}) for pid, mapping in metadata if pid == partner_id]
        starts = [x["start_date"] for x in items if x.get("start_date")]
        ends = [x["end_date"] for x in items if x.get("end_date")]
        return {"start": min(starts), "end": max(ends)} if starts and ends else None
    return ok(
        [
            {
                "id": p.id,
                "name": p.name,
                "timezone": p.timezone,
                "is_active": p.is_active,
                "history": history(p.id),
            }
            for p in permitted
        ]
    )


@router.get("/portfolio")
def portfolio(
    partner_id: str,
    start: str | None = None,
    end: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    source: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    scope = require_finance_scope(db, user, partner_id)
    begin, finish = window(start, end, db.get(FinancePartner, scope.partner_id).timezone)
    q = db.query(FinanceAsset).filter_by(partner_id=partner_id, data_tag="finance")
    if source:
        q = q.filter(FinanceAsset.source == source)
    assets = (
        q.order_by(FinanceAsset.external_asset_id)
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    result = []
    for a in assets:
        m = asset_metrics(db, scope, a.id, begin, finish)
        result.append(
            {
                **asset_dict(a),
                "metrics": m["metrics"],
                "archetype": m["archetype"],
                "quality": m["quality"],
            }
        )
    db.commit()
    return ok(
        {
            "assets": result,
            "total": q.count(),
            "page": page,
            "page_size": page_size,
            "source_blocker": "Automatic ride bill/payout source has not been selected",
            "metric_count": 20,
        }
    )


@router.get("/assets/{asset_id}")
def asset_detail(
    asset_id: str,
    partner_id: str,
    start: str | None = None,
    end: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    scope = require_finance_scope(db, user, partner_id)
    a = assert_finance_asset(db, scope, asset_id)
    begin, finish = window(start, end, db.get(FinancePartner, scope.partner_id).timezone)
    m = asset_metrics(db, scope, asset_id, begin, finish)
    plan = latest_plan(db, scope, asset_id)
    result = {
        **asset_dict(a),
        "analytics": m,
        "earnings": earnings_summary(db, scope, asset_id, begin, finish),
        "assessment": assess(db, scope, a, m, plan, begin, finish),
        "insurance": payment_summary(db, plan),
    }
    db.commit()
    return ok(result)


@router.get("/assets/{asset_id}/metrics")
def metrics_endpoint(
    asset_id: str,
    partner_id: str,
    start: str | None = None,
    end: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    scope = require_finance_scope(db, user, partner_id)
    begin, finish = window(start, end, db.get(FinancePartner, scope.partner_id).timezone)
    result = asset_metrics(db, scope, asset_id, begin, finish)
    db.commit()
    return ok(result)


@router.get("/assets/{asset_id}/earnings")
def asset_earnings(
    asset_id: str,
    partner_id: str,
    start: str | None = None,
    end: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    scope = require_finance_scope(db, user, partner_id)
    begin, finish = window(start, end, db.get(FinancePartner, scope.partner_id).timezone)
    result = earnings_summary(db, scope, asset_id, begin, finish)
    db.commit()
    return ok(result)


@router.get("/drivers/{driver_reference}/earnings")
def driver_earnings(
    driver_reference: str,
    partner_id: str,
    start: str | None = None,
    end: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    scope = require_finance_scope(db, user, partner_id)
    begin, finish = window(start, end, db.get(FinancePartner, scope.partner_id).timezone)
    asset_ids = [
        r[0]
        for r in db.query(FinanceRideEarnings.asset_id)
        .filter_by(
            partner_id=partner_id,
            driver_reference=driver_reference,
            driver_verified=True,
            data_tag="finance",
        )
        .distinct()
        .all()
    ]
    assets = (
        db.query(FinanceAsset)
        .filter(FinanceAsset.partner_id == partner_id, FinanceAsset.id.in_(asset_ids))
        .all()
    )
    if not assets:
        raise HTTPException(404, "Verified finance driver not found")
    return ok(
        {
            "driver_reference": driver_reference,
            "assets": [
                earnings_summary(
                    db, scope, a.id, begin, finish, driver_reference=driver_reference
                )
                for a in assets
            ],
        }
    )


@router.get("/assets/{asset_id}/assessments")
def history(
    asset_id: str,
    partner_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    scope = require_finance_scope(db, user, partner_id)
    assert_finance_asset(db, scope, asset_id)
    return ok(
        [
            {
                "id": r.id,
                "computed_at": r.created_at.isoformat() + "Z",
                "superseded": r.superseded,
                **r.payload,
            }
            for r in db.query(FinanceAssessment)
            .filter_by(partner_id=partner_id, asset_id=asset_id, data_tag="finance")
            .order_by(FinanceAssessment.created_at.desc())
            .limit(100)
            .all()
        ]
    )


@router.get("/assets/{asset_id}/insurance")
def insurance(
    asset_id: str,
    partner_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    scope = require_finance_scope(db, user, partner_id)
    assert_finance_asset(db, scope, asset_id)
    plans = (
        db.query(FinanceInsurancePlan)
        .filter_by(partner_id=partner_id, asset_id=asset_id, data_tag="finance")
        .order_by(FinanceInsurancePlan.effective_at.desc())
        .all()
    )
    return ok(
        {
            "plans": [payment_summary(db, p) for p in plans],
            "decisions": [
                {
                    "id": d.id,
                    "plan_id": d.plan_id,
                    "approved_premium": float(d.approved_premium),
                    "effective_at": d.effective_at.isoformat(),
                    "evidence_reference": d.evidence_reference,
                }
                for d in db.query(FinanceInsuranceDecision)
                .filter_by(partner_id=partner_id, asset_id=asset_id, data_tag="finance")
                .order_by(FinanceInsuranceDecision.effective_at.desc())
                .all()
            ],
        }
    )


@router.get("/recommendations")
def recommendations(
    partner_id: str,
    start: str | None = None,
    end: str | None = None,
    page: int = Query(1, ge=1),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    scope = require_finance_scope(db, user, partner_id)
    begin, finish = window(start, end, db.get(FinancePartner, scope.partner_id).timezone)
    assets = (
        db.query(FinanceAsset)
        .filter_by(partner_id=partner_id, data_tag="finance")
        .order_by(FinanceAsset.external_asset_id)
        .offset((page - 1) * 25)
        .limit(25)
        .all()
    )
    results = [
        {
            **asset_dict(a),
            "assessment": assess(
                db,
                scope,
                a,
                asset_metrics(db, scope, a.id, begin, finish),
                latest_plan(db, scope, a.id),
                begin,
                finish,
            ),
        }
        for a in assets
    ]
    db.commit()
    return ok(results)


@router.get("/export.csv")
def export(
    partner_id: str,
    start: str | None = None,
    end: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    scope = require_finance_scope(db, user, partner_id)
    begin, finish = window(start, end, db.get(FinancePartner, scope.partner_id).timezone)
    assets = (
        db.query(FinanceAsset)
        .filter_by(partner_id=partner_id, data_tag="finance")
        .order_by(FinanceAsset.external_asset_id)
        .limit(501)
        .all()
    )
    if len(assets) > 500:
        raise HTTPException(422, "Export up to 500 assets using a smaller portfolio")
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["asset_id", "label", "data_tag", *SLOTS])

    def cell(v):
        text = "" if v is None else str(v)
        return (
            "'" + text
            if text.lstrip().startswith(("=", "+", "-", "@", "\t", "\r"))
            else text
        )

    for a in assets:
        m = asset_metrics(db, scope, a.id, begin, finish)
        w.writerow(
            [
                cell(a.external_asset_id),
                cell(a.label),
                "finance",
                *[cell(m["metrics"][k]["value"]) for k in SLOTS],
            ]
        )
    record_security_event(
        db,
        event_type="finance_export",
        user=user,
        metadata={"partner_id": partner_id, "assets": len(assets)},
    )
    db.commit()
    return Response(
        out.getvalue(),
        media_type="text/csv",
        headers={
            "Content-Disposition": 'attachment; filename="finance-portfolio.csv"',
            "Cache-Control": "no-store",
        },
    )


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PartnerCreate(Strict):
    name: str = Field(min_length=1, max_length=255)
    timezone: str = "Asia/Kolkata"


class ReportPreference(Strict):
    partner_id: str
    enabled: bool
    cadence: Literal["daily", "weekly"] = "weekly"


def history_view(db, user, partner_id, start, end, **filters):
    from app.services.oem_analytics import portfolio_history
    scope = require_finance_scope(db, user, partner_id)
    partner = db.get(FinancePartner, partner_id)
    tz = ZoneInfo(partner.timezone)
    histories = [a.mapping.get("oem_history", {}) for a in db.query(FinanceAsset).filter_by(partner_id=partner_id, data_tag="finance").all()]
    starts = [h["start_date"] for h in histories if h.get("start_date")]
    ends = [h["end_date"] for h in histories if h.get("end_date")]
    def local_day(value, default, exclusive=False):
        if not value:
            return date.fromisoformat(default)
        try:
            if len(value) == 10:
                return date.fromisoformat(value)
            instant = utc_time(value) - (timedelta(microseconds=1) if exclusive else timedelta())
            from datetime import timezone
            return instant.replace(tzinfo=timezone.utc).astimezone(tz).date()
        except (ValueError, TypeError):
            raise HTTPException(422, "Use a calendar date or offset-aware timestamp")
    today = datetime.now(tz).date().isoformat()
    begin, finish = local_day(start, min(starts) if starts else today), local_day(end, max(ends) if ends else today, True)
    from app.services.demo_replay import replay_view
    replay=replay_view(db,partner_id)
    if replay and replay.get("as_of"):
        finish=min(finish,date.fromisoformat(replay["as_of"]))
        if begin>finish:raise HTTPException(422,"The replay cutoff precedes this selected date window")
    cutoff=datetime.combine(date.fromisoformat(replay["as_of"])+timedelta(days=1),datetime.min.time(),tz) if replay and replay.get("as_of") else None
    result=portfolio_history(db, scope, begin, finish, as_of=cutoff, **filters)
    if user.role!="trickee_admin":
        for asset in result["assets"]:
            for points in asset["series"].values():
                for point in points:point.pop("evidence",None)
    result["replay"]=replay
    if replay and replay.get("generation"):result["scope_fingerprint"]=digest([result["scope_fingerprint"],replay["generation"]])
    return result


@router.get("/replay")
def historical_replay(partner_id:str,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    require_finance_scope(db,user,partner_id)
    from app.services.demo_replay import replay_view
    return ok(replay_view(db,partner_id))


class ReplayCommand(Strict):
    partner_id:str
    action_id:str=Field(min_length=1,max_length=80)
    action:Literal["start","pause","step","speed","reset","exit"]
    days:int=Field(default=1,ge=1,le=31,strict=True)
    speed:float=Field(default=.1,ge=1/60,le=1)


@admin_router.post("/replay")
def control_historical_replay(payload:ReplayCommand,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    from app.services.demo_replay import command
    return ok(command(db,user,payload.partner_id,payload.action_id,payload.action,days=payload.days,speed=payload.speed))


@router.get("/oems")
def oem_cards(partner_id: str, start: str | None = None, end: str | None = None,
              vehicle_class: str | None = None, variant: str | None = None, city: str | None = None, search: str | None = Query(None, max_length=128),
              db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return ok(history_view(db, user, partner_id, start, end, vehicle_class=vehicle_class, variant=variant, city=city, search=search))


@router.get("/oems/{oem_key}")
def oem_overview(oem_key: str, partner_id: str, start: str | None = None, end: str | None = None,
                 vehicle_class: str | None = None, variant: str | None = None, city: str | None = None, search: str | None = Query(None, max_length=128),
                 db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return ok(history_view(db, user, partner_id, start, end, oem=oem_key, vehicle_class=vehicle_class, variant=variant, city=city, search=search))


@router.get("/assets/{asset_id}/history")
def asset_history(asset_id: str, partner_id: str, start: str | None = None, end: str | None = None,
                  db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    scope = require_finance_scope(db, user, partner_id)
    assert_finance_asset(db, scope, asset_id)
    return ok(history_view(db, user, partner_id, start, end, asset_id=asset_id, include_series=True))


@router.get("/attention")
def attention(partner_id: str, start: str | None = None, end: str | None = None,
              db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    data = history_view(db, user, partner_id, start, end)
    payments=servicing_view(db,user,partner_id)
    titles={'overdue':'EMI overdue','due_today':'EMI due today','due_soon':'EMI due soon','verification':'Payment needs review'}
    payment_items=[]
    names={a.id:a.mapping.get('dealer_profile',{}).get('customer') for a in db.query(FinanceAsset).filter_by(partner_id=partner_id).all()} if partner_id=='dealer-finance-demo' else {}
    demo_prefix='Assumed · ' if payments.get('provenance')=='declared_scenario' else ''
    for row in payments['items']:
        due=date.fromisoformat(row['due_date']).strftime('%d %b %Y')
        balance=f"{'₹' if row['currency']=='INR' else row['currency']+' '}{Decimal(row['outstanding']):,.2f} recorded unpaid" if row['outstanding'] is not None else 'Payment amount needs confirmation'
        payment_items.append(dict(id='payment:'+row['id'],title=f"{demo_prefix}{names.get(row['asset_id']) or row['account_ref']} · {titles.get(row['kind'],'Payment update')}",message=f"{row['account_ref']} · {balance}. Due {due}.",detail=row['suggestion'],href=row['href'],category='payment',basis=f"Repayment statement as of {row['source_as_of']}"))
    return ok(dict(items=payment_items+data["attention"], scope_fingerprint=digest([data["scope_fingerprint"],payments["revision"]]), as_of=data["as_of"],financial_as_of=payments["as_of"], evidence_basis=data["evidence_basis"]))


@router.get("/reports/showcase.{format}")
def showcase_report(format: Literal["csv", "json"], partner_id: str, start: str | None = None, end: str | None = None,
                    oem: str | None = None, asset_id: str | None = None, vehicle_class: str | None = None,
                    variant: str | None = None, city: str | None = None, search: str | None = Query(None, max_length=128),
                    db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    import json
    data = history_view(db, user, partner_id, start, end, oem=oem, asset_id=asset_id,
                        vehicle_class=vehicle_class, variant=variant, city=city, search=search, include_series=bool(asset_id))
    if partner_id=='dealer-finance-demo':
        from app.services.activity_ledger_views import account_financial_export
        ledger=dealer_workspace(partner_id,start=date.fromisoformat(data['window_start']),end=date.fromisoformat(data['window_end']),db=db,user=user)['data']
        accounts={a['asset_id']:a for a in ledger['accounts'] if (a.get('alignment') or {}).get('version')=='dataset-activity-v2'}
        for asset in data['assets']:
            if asset['id'] in accounts:asset['financial_activity']=account_financial_export(accounts[asset['id']],ledger['as_of'])
    if format == "json":
        content = json.dumps(data, indent=2, allow_nan=False)
    else:
        from app.services.oem_reports import history_csv
        content = history_csv(data)
    record_security_event(db, event_type="finance_showcase_export", user=user, metadata={"partner_id": partner_id, "scope_fingerprint": data["scope_fingerprint"], "format": format})
    db.commit()
    return Response(content, media_type="text/csv" if format == "csv" else "application/json", headers={"Content-Disposition": f'attachment; filename="trickee-portfolio.{format}"', "Cache-Control": "no-store"})


@driver_router.get("/history")
def driver_history(asset_id: str, start: date | None = None, end: date | None = None, export: bool = False, clock_only:bool=False,
                   response: Response = None, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    settings=get_settings()
    response.headers["Cache-Control"]="no-store"
    if not settings.oem_showcase_enabled or settings.environment.lower() in {"prod","production"}:
        raise HTTPException(404,"Historical demonstration is not enabled")
    from app.services.finance_economics import driver_scope
    from app.services.oem_analytics import portfolio_history
    scope=driver_scope(db,user,asset_id)
    asset=assert_finance_asset(db,scope,asset_id)
    metadata=asset.mapping.get("oem_history",{})
    if metadata.get("simulated_driver_id")!=user.driver_id or asset.operational_driver_id!=user.driver_id or not asset.enrollment_active:
        raise HTTPException(403,"This historical demonstration is not assigned to you")
    begin=start or date.fromisoformat(metadata["start_date"])
    finish=end or date.fromisoformat(metadata["end_date"])
    from app.services.demo_replay import replay_view
    replay=replay_view(db,scope.partner_id)
    if clock_only:
        cutoff=None
        if replay and replay.get("as_of"):
            partner=db.get(FinancePartner,scope.partner_id)
            cutoff=(datetime.combine(date.fromisoformat(replay["as_of"])+timedelta(days=1),datetime.min.time(),ZoneInfo(partner.timezone))-timedelta(microseconds=1)).isoformat()
        return ok({"replay":replay,"cutoff":cutoff})
    if replay and replay.get("as_of"):
        finish=min(finish,date.fromisoformat(replay["as_of"]))
        if begin>finish:raise HTTPException(422,"The replay cutoff precedes this selected date window")
    partner=db.get(FinancePartner,scope.partner_id)
    cutoff=datetime.combine(date.fromisoformat(replay["as_of"])+timedelta(days=1),datetime.min.time(),ZoneInfo(partner.timezone)) if replay and replay.get("as_of") else None
    data=portfolio_history(db,scope,begin,finish,asset_id=asset.id,include_series=True,point_limit=96,as_of=cutoff)
    for item in data["assets"]:
        for points in item["series"].values():
            for point in points:point.pop("evidence",None)
    data["replay"]=replay
    if replay and replay.get("generation"):data["scope_fingerprint"]=digest([data["scope_fingerprint"],replay["generation"]])
    data["assignment_basis"]="Simulated access to masked provider history; not evidence that this driver performed the work"
    if export:
        from app.services.oem_reports import history_csv
        record_security_event(db,event_type="driver_history_export",user=user,metadata={"asset_id":asset.id,"scope_fingerprint":data["scope_fingerprint"]})
        db.commit()
        return Response(history_csv(data),media_type="text/csv",headers={"Cache-Control":"no-store","Content-Disposition":'attachment; filename="trickee-driver-history.csv"'})
    response.headers["Cache-Control"]="no-store"
    return ok(data)


@router.get("/reports/subscription")
def report_subscription(partner_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    from app.services.finance_reports import subscription_view
    return ok(subscription_view(db, user, partner_id))


@router.put("/reports/subscription")
def change_report_subscription(payload: ReportPreference, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    from app.services.finance_reports import configure_subscription, subscription_view
    configure_subscription(db, user, payload.partner_id, payload.enabled, payload.cadence)
    db.commit()
    return ok(subscription_view(db, user, payload.partner_id))


@router.get('/reports/preview')
def preview_report_email(partner_id:str,cadence:Literal['daily','weekly']='daily',db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    from app.services.finance_reports import preview_digest
    return ok(preview_digest(db,user,partner_id,cadence))


@router.get('/reports/deliveries')
def report_email_deliveries(partner_id:str,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    from app.services.finance_reports import delivery_history
    return ok(delivery_history(db,user,partner_id))


class MembershipChange(Strict):
    partner_id: str
    user_id: str
    is_active: bool = True


class Approval(Strict):
    partner_id: str


class ImportRequest(Strict):
    partner_id: str
    source: str = Field(min_length=1, max_length=80)
    records: list[dict] = Field(min_length=1, max_length=500)
    mapping: dict = Field(default_factory=dict)


class EarningsCoverage(Strict):
    dates: list[date] = Field(max_length=366)
    currency: str = Field(pattern="^[A-Z]{3}$")
    evidence_level: Literal["documented", "provider_confirmed"]
    source_reference: str = Field(min_length=1, max_length=255)
    driver_reference: str | None = None


class AssetUpdate(Strict):
    partner_id: str
    label: str | None = Field(default=None, max_length=255)
    driver_reference: str | None = Field(default=None, max_length=128)
    driver_verified: bool = False
    operational_vehicle_id: str | None = None
    operational_driver_id: str | None = None
    enrollment_active: bool = False
    earnings_coverage: EarningsCoverage | None = None


class BillRequest(Strict):
    partner_id: str
    asset_id: str
    bill: dict
    collection_job_id: str | None = None


class Condition(Strict):
    metric: str
    op: Literal["gte", "lte"]
    threshold: float
    outcome: Literal["consider_discount", "maintain", "review_increase"]
    reason: str = Field(min_length=1, max_length=255)
    premium_multiplier: Decimal | None = Field(default=None, ge=0, le=10)


class InsurerRules(Strict):
    purpose: Literal["finance_observations", "driving_behaviour"] = (
        "finance_observations"
    )
    provenance: Literal["supplied", "synthetic_demo_assumptions"] = "supplied"
    min_moving_seconds: int = Field(default=60, ge=60, le=31536000)
    version: str = Field(min_length=1, max_length=80)
    min_samples: int = Field(ge=5)
    min_days: int = Field(ge=1, le=366)
    require_verified_driver: bool = True
    conditions: list[Condition] = Field(min_length=1, max_length=30)


class PlanRequest(Strict):
    partner_id: str
    asset_id: str
    policy_reference: str = Field(min_length=1, max_length=128)
    insurer: str = Field(min_length=1, max_length=255)
    currency: str = Field(default="INR", pattern="^[A-Z]{3}$")
    frequency: Literal["monthly", "annual"] = "monthly"
    loan_monthly: str | None = None
    premium: str | None = None
    effective_at: str
    source_reference: str = Field(min_length=1, max_length=255)
    rules: InsurerRules | None = None


class DecisionRequest(Strict):
    partner_id: str
    asset_id: str
    plan_id: str
    assessment_id: str | None = None
    approved_premium: str
    effective_at: str
    evidence_reference: str = Field(min_length=1, max_length=255)


@admin_router.post("/partners")
def create_partner(
    payload: PartnerCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    try:
        ZoneInfo(payload.timezone)
    except ZoneInfoNotFoundError:
        raise HTTPException(422, "Unknown timezone")
    p = FinancePartner(**payload.model_dump())
    db.add(p)
    db.flush()
    record_security_event(
        db,
        event_type="finance_partner_created",
        user=user,
        metadata={"partner_id": p.id},
    )
    db.commit()
    return ok(
        {"id": p.id, "name": p.name, "timezone": p.timezone, "is_active": p.is_active}
    )


@admin_router.patch("/partners/{partner_id}")
def toggle_partner(
    partner_id: str,
    is_active: bool,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    p = db.query(FinancePartner).filter_by(id=partner_id).with_for_update().first()
    if not p:
        raise HTTPException(404, "Partner not found")
    p.is_active = is_active
    record_security_event(
        db,
        event_type="finance_partner_status",
        user=user,
        metadata={"partner_id": p.id, "is_active": is_active},
    )
    db.commit()
    return ok({"is_active": is_active})


@admin_router.get("/memberships")
def memberships(
    partner_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_finance_scope(db, user, partner_id)
    return ok(
        [
            {
                "id": m.id,
                "user_id": m.user_id,
                "email": u.email,
                "is_active": m.is_active,
            }
            for m, u in db.query(FinanceMembership, User)
            .join(User, User.id == FinanceMembership.user_id)
            .filter(FinanceMembership.partner_id == partner_id)
            .all()
        ]
    )


@admin_router.post("/memberships")
def membership_change(
    payload: MembershipChange,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_finance_scope(db, user, payload.partner_id)
    target = db.get(User, payload.user_id)
    if not target or target.role != "finance_partner":
        raise HTTPException(422, "Select an approved finance user")
    m = (
        db.query(FinanceMembership)
        .filter_by(partner_id=payload.partner_id, user_id=target.id)
        .first()
    )
    if not m:
        m = FinanceMembership(
            partner_id=payload.partner_id, user_id=target.id, granted_by=user.id
        )
        db.add(m)
    m.is_active = payload.is_active
    record_security_event(
        db,
        event_type="finance_membership_changed",
        user=user,
        metadata=payload.model_dump(),
    )
    db.commit()
    return ok({"is_active": m.is_active})


@admin_router.post("/access-requests/{request_id}/approve")
def approve_finance(
    request_id: str,
    payload: Approval,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_finance_scope(db, user, payload.partner_id)
    row = db.get(AccessRequest, request_id)
    if not row or row.status != "pending":
        raise HTTPException(409, "Pending access request required")
    # The public request can suggest a role, but only this admin operation grants it.
    target = db.query(User).filter_by(email=row.email).first()
    if target and target.role == "trickee_admin":
        raise HTTPException(409, "Do not convert an administrator to finance")
    if not target:
        target = User(
            email=row.email,
            full_name=row.full_name,
            role="finance_partner",
            auth_provider="google",
            supabase_user_id=row.supabase_user_id,
        )
        db.add(target)
        db.flush()
    target.role = "finance_partner"
    target.is_active = True
    target.deleted_at = None
    target.fleet_id = None
    target.driver_id = None
    if row.supabase_user_id:
        conflict = (
            db.query(User)
            .filter(User.supabase_user_id == row.supabase_user_id, User.id != target.id)
            .first()
        )
        if conflict:
            raise HTTPException(409, "Identity already assigned")
        target.supabase_user_id = row.supabase_user_id
    m = (
        db.query(FinanceMembership)
        .filter_by(partner_id=payload.partner_id, user_id=target.id)
        .first()
    )
    if not m:
        db.add(
            FinanceMembership(
                partner_id=payload.partner_id, user_id=target.id, granted_by=user.id
            )
        )
    else:
        m.is_active = True
    row.status = "approved"
    row.reviewed_at = datetime.utcnow()
    row.reviewed_by_user_id = user.id
    record_security_event(
        db,
        event_type="finance_access_approved",
        user=user,
        metadata={"partner_id": payload.partner_id, "target_user_id": target.id},
    )
    db.commit()
    return ok(
        {
            "user_id": target.id,
            "role": "finance_partner",
            "partner_id": payload.partner_id,
        }
    )


@admin_router.post("/imports/{mode}")
def import_data(
    mode: Literal["preview", "commit"],
    payload: ImportRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    scope = require_finance_scope(db, user, payload.partner_id)
    result = import_records(
        db,
        scope,
        payload.source,
        payload.records,
        payload.mapping,
        preview=mode == "preview",
    )
    record_security_event(
        db,
        event_type="finance_import_" + mode,
        user=user,
        metadata={
            "partner_id": payload.partner_id,
            "batch_id": result["batch_id"],
            "accepted": result["accepted"],
        },
    )
    db.commit()
    return ok(result)


@admin_router.get("/assets/{asset_id}")
def admin_asset_mapping(
    asset_id: str,
    partner_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    scope = require_finance_scope(db, user, partner_id)
    a = assert_finance_asset(db, scope, asset_id)
    return ok(
        {
            **asset_dict(a),
            "operational_vehicle_id": a.operational_vehicle_id,
            "operational_driver_id": a.operational_driver_id,
            "earnings_coverage": a.mapping.get("earnings_coverage"),
        }
    )


@admin_router.patch("/assets/{asset_id}")
def update_asset(
    asset_id: str,
    payload: AssetUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    scope = require_finance_scope(db, user, payload.partner_id)
    a = assert_finance_asset(db, scope, asset_id)
    db.query(FinancePartner).filter_by(id=scope.partner_id).with_for_update().one()
    changes = payload.model_dump(
        exclude_unset=True, exclude={"partner_id", "earnings_coverage"}
    )
    effective = {
        key: changes.get(key, getattr(a, key))
        for key in (
            "driver_reference",
            "driver_verified",
            "operational_vehicle_id",
            "operational_driver_id",
            "enrollment_active",
        )
    }
    if effective["driver_verified"] and not effective["driver_reference"]:
        raise HTTPException(422, "Verified driver reference required")
    if effective["operational_vehicle_id"] and not db.get(
        Vehicle, effective["operational_vehicle_id"]
    ):
        raise HTTPException(404, "Operational vehicle not found")
    if effective["operational_driver_id"] and not db.get(
        Driver, effective["operational_driver_id"]
    ):
        raise HTTPException(404, "Operational driver not found")
    if effective["enrollment_active"] and not effective["operational_vehicle_id"]:
        raise HTTPException(422, "Trip enrollment requires a verified vehicle link")
    if (
        "driver_reference" in changes
        and changes["driver_reference"] != a.driver_reference
    ):
        a.mapping = {**a.mapping, "earnings_coverage": {}}
    if payload.earnings_coverage is not None:
        coverage = payload.earnings_coverage.model_dump(mode="json")
        if (
            coverage.get("driver_reference")
            and coverage["driver_reference"] != effective["driver_reference"]
        ):
            raise HTTPException(422, "Coverage belongs to another driver")
        coverage["driver_reference"] = effective["driver_reference"]
        a.mapping = {**a.mapping, "earnings_coverage": coverage}
    for k, v in changes.items():
        setattr(a, k, v)
    if effective["enrollment_active"] and not a.enrolled_at:
        a.enrolled_at = datetime.utcnow()
    record_security_event(
        db,
        event_type="finance_asset_mapping",
        user=user,
        metadata={"partner_id": scope.partner_id, "asset_id": a.id},
    )
    db.commit()
    return ok(asset_dict(a))


@admin_router.post("/earnings")
def record_earnings(
    payload: BillRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    scope = require_finance_scope(db, user, payload.partner_id)
    if payload.collection_job_id:
        job = (
            db.query(FinanceEarningsOutbox)
            .filter_by(
                id=payload.collection_job_id,
                partner_id=scope.partner_id,
                asset_id=payload.asset_id,
            )
            .first()
        )
        if not job:
            raise HTTPException(404, "Collection job not found")
        if job.ride_id and job.ride_id != payload.bill.get("ride_id"):
            raise HTTPException(409, "Ride reference does not match collection job")
        job.ride_id = payload.bill.get("ride_id")
        db.flush()
    row = accept_bill(
        db, scope, payload.asset_id, payload.bill, evidence_level="documented"
    )
    record_security_event(
        db,
        event_type="finance_bill_recorded",
        user=user,
        metadata={"partner_id": scope.partner_id, "earnings_id": row.id},
    )
    db.commit()
    return ok({"id": row.id, "evidence_level": row.evidence_level})


@admin_router.post("/insurance/plans")
def create_plan(
    payload: PlanRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    scope = require_finance_scope(db, user, payload.partner_id)
    assert_finance_asset(db, scope, payload.asset_id)
    from app.services.insurer_rules import supported

    if payload.rules and not supported(payload.rules, payload.rules.purpose):
        raise HTTPException(
            422,
            "Use observed numeric evidence; battery score/archetype alone is not insurance risk",
        )
    data = payload.model_dump(
        exclude={"loan_monthly", "premium", "effective_at", "rules"}
    )
    try:
        at = utc_time(payload.effective_at)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    row = FinanceInsurancePlan(
        **data,
        loan_monthly=amount(payload.loan_monthly),
        premium=amount(payload.premium),
        effective_at=at,
        rules=payload.rules.model_dump(mode="json") if payload.rules else None,
    )
    db.add(row)
    db.flush()
    record_security_event(
        db,
        event_type="finance_plan_recorded",
        user=user,
        metadata={"partner_id": scope.partner_id, "plan_id": row.id},
    )
    db.commit()
    return ok({"id": row.id})


@admin_router.post("/insurance/decisions")
def record_decision(
    payload: DecisionRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    scope = require_finance_scope(db, user, payload.partner_id)
    assert_finance_asset(db, scope, payload.asset_id)
    plan = (
        db.query(FinanceInsurancePlan)
        .filter_by(
            id=payload.plan_id, partner_id=scope.partner_id, asset_id=payload.asset_id
        )
        .first()
    )
    if not plan:
        raise HTTPException(404, "Finance policy not found")
    if (
        payload.assessment_id
        and not db.query(FinanceAssessment)
        .filter_by(
            id=payload.assessment_id,
            partner_id=scope.partner_id,
            asset_id=payload.asset_id,
        )
        .first()
    ):
        raise HTTPException(404, "Assessment not found")
    try:
        at = utc_time(payload.effective_at)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    row = FinanceInsuranceDecision(
        partner_id=scope.partner_id,
        asset_id=payload.asset_id,
        plan_id=plan.id,
        assessment_id=payload.assessment_id,
        approved_premium=amount(payload.approved_premium),
        effective_at=at,
        evidence_reference=payload.evidence_reference,
        recorded_by=user.id,
    )
    db.add(row)
    record_security_event(
        db,
        event_type="finance_insurer_decision_recorded",
        user=user,
        metadata={"partner_id": scope.partner_id, "plan_id": plan.id},
    )
    db.commit()
    return ok(
        {
            "recorded": True,
            "provenance": (plan.rules or {}).get("provenance", "supplied")
            if isinstance(plan.rules, dict)
            else "supplied",
            "provider_execution": False,
        }
    )


class DriverBillRequest(Strict):
    asset_id: str
    ride_id: str = Field(min_length=1, max_length=128)
    gross: str | None = None
    payout: str | None = None
    currency: str = Field(default="INR", pattern="^[A-Z]{3}$")
    source_reference: str = Field(min_length=1, max_length=255)


@driver_router.post("/trips/{session_id}/earnings")
def submit_driver_bill(
    session_id: str,
    payload: DriverBillRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("driver")),
):
    if not get_settings().finance_enabled:
        raise HTTPException(404, "Finance workspace is not enabled")
    trip = (
        db.query(MobileTripSession)
        .filter_by(
            id=session_id, driver_id=user.driver_id, user_id=user.id, status="completed"
        )
        .first()
    )
    if not trip:
        raise HTTPException(404, "Your completed trip was not found")
    job = (
        db.query(FinanceEarningsOutbox)
        .filter_by(
            asset_id=payload.asset_id, origin="mobile_session", origin_id=session_id
        )
        .first()
    )
    if not job:
        raise HTTPException(404, "Trip is not enrolled for finance earnings")
    p = db.query(FinancePartner).filter_by(id=job.partner_id).with_for_update().first()
    a = (
        db.query(FinanceAsset)
        .filter_by(id=job.asset_id, partner_id=job.partner_id, enrollment_active=True)
        .first()
    )
    if (
        not p
        or not p.is_active
        or not a
        or a.operational_vehicle_id != trip.vehicle_id
        or (a.operational_driver_id and a.operational_driver_id != user.driver_id)
    ):
        raise HTTPException(403, "Trip finance enrollment unavailable")
    if job.ride_id and job.ride_id != payload.ride_id:
        raise HTTPException(409, "Ride reference does not match the completed trip")
    job.ride_id = payload.ride_id
    from app.services.finance_access import FinanceScope

    row = accept_bill(
        db,
        FinanceScope(user.id, p.id),
        a.id,
        {
            "ride_id": payload.ride_id,
            "gross": payload.gross,
            "payout": payload.payout,
            "currency": payload.currency,
            "source_reference": payload.source_reference,
            "completed_at": trip.ended_at.isoformat() + "Z",
        },
        evidence_level="driver_reported",
    )
    record_security_event(
        db,
        event_type="finance_driver_amount_submitted",
        user=user,
        metadata={"partner_id": p.id, "earnings_id": row.id},
    )
    db.commit()
    return ok({"id": row.id, "evidence_level": "driver_reported"})


@driver_router.get("/trips/{session_id}/collection")
def driver_collection(
    session_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("driver")),
):
    if not get_settings().finance_enabled:
        return ok({"enrolled": False, "jobs": []})
    trip = (
        db.query(MobileTripSession)
        .filter_by(id=session_id, driver_id=user.driver_id, user_id=user.id)
        .first()
    )
    if not trip:
        raise HTTPException(404, "Trip not found")
    rows = (
        db.query(FinanceEarningsOutbox)
        .join(FinancePartner, FinancePartner.id == FinanceEarningsOutbox.partner_id)
        .filter(
            FinancePartner.is_active.is_(True),
            FinanceEarningsOutbox.origin == "mobile_session",
            FinanceEarningsOutbox.origin_id == session_id,
        )
        .all()
    )
    return ok(
        {
            "enrolled": bool(rows),
            "jobs": [
                {
                    "id": j.id,
                    "asset_id": j.asset_id,
                    "ride_id": j.ride_id,
                    "status": j.status,
                    "reason": j.last_error,
                }
                for j in rows
            ],
        }
    )


@admin_router.get("/collection")
def collection_queue(
    partner_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_finance_scope(db, user, partner_id)
    return ok(
        [
            {
                "id": j.id,
                "asset_id": j.asset_id,
                "origin": j.origin,
                "origin_id": j.origin_id,
                "ride_id": j.ride_id,
                "status": j.status,
                "attempts": j.attempt_count,
                "reason": j.last_error,
                "completed_at": j.completed_at.isoformat() + "Z",
            }
            for j in db.query(FinanceEarningsOutbox)
            .filter_by(partner_id=partner_id)
            .order_by(FinanceEarningsOutbox.completed_at.desc())
            .limit(100)
            .all()
        ]
    )


class RetryRequest(Strict):
    partner_id: str
    ride_id: str | None = Field(default=None, max_length=128)


@admin_router.post("/collection/{job_id}/retry")
def retry_collection(
    job_id: str,
    payload: RetryRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_finance_scope(db, user, payload.partner_id)
    job = (
        db.query(FinanceEarningsOutbox)
        .filter_by(id=job_id, partner_id=payload.partner_id)
        .first()
    )
    if not job:
        raise HTTPException(404, "Collection job not found")
    if job.status == "collected":
        raise HTTPException(409, "Bill already collected")
    if (
        job.status == "processing"
        and job.lease_until
        and job.lease_until > datetime.utcnow()
    ):
        raise HTTPException(409, "Collection is in progress")
    if payload.ride_id:
        job.ride_id = payload.ride_id
    job.status = "queued"
    job.next_attempt_at = datetime.utcnow()
    job.lease_until = None
    job.lease_owner = None
    record_security_event(
        db,
        event_type="finance_collection_retried",
        user=user,
        metadata={"partner_id": payload.partner_id, "job_id": job.id},
    )
    db.commit()
    return ok({"status": job.status})


def servicing_view(db,user,partner_id):
    from app.services.finance_emi import attention
    from app.services.demo_replay import replay_view
    require_finance_scope(db,user,partner_id)
    replay=replay_view(db,partner_id)
    cutoff=datetime.fromisoformat(replay["cutoff"]) if replay and replay.get("cutoff") else None
    return attention(db,partner_id,cutoff=cutoff)


@router.get("/emi/attention")
def payment_attention(partner_id:str,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    return ok(servicing_view(db,user,partner_id))


@router.get("/dealer", response_model=Any)
def dealer_workspace(partner_id:str,asset_id:str|None=None,oem:str|None=None,currency:Literal['INR','USD','EUR','GBP']='INR',start:date|None=None,end:date|None=None,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    from app.services.finance_dealer import overview
    from app.services.demo_replay import replay_view
    scope=require_finance_scope(db,user,partner_id)
    replay=replay_view(db,partner_id)
    cutoff=datetime.fromisoformat(replay['cutoff']) if replay and replay.get('cutoff') else None
    return ok(overview(db,scope,asset_id=asset_id,oem=oem,currency=currency,cutoff=cutoff,work_start=start,work_end=end))


@router.get("/dealer/day")
def dealer_day(partner_id:str,asset_id:str,local_date:date,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    from app.services.finance_dealer_daily import daily_details
    from app.services.demo_replay import replay_view
    scope=require_finance_scope(db,user,partner_id)
    assert_finance_asset(db,scope,asset_id)
    replay=replay_view(db,partner_id)
    cutoff=datetime.fromisoformat(replay['cutoff']) if replay and replay.get('cutoff') else None
    return ok(daily_details(db,scope,asset_id,local_date,cutoff))


@router.post('/dealer/loan-estimate')
def dealer_loan_estimate(terms:LoanTerms,partner_id:str,asset_id:str,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    from app.services.finance_loan_estimate import calculate
    scope=require_finance_scope(db,user,partner_id)
    assert_finance_asset(db,scope,asset_id)
    # A what-if calculation never changes the account's lender schedule or collections.
    return ok(calculate(terms))


@router.post('/dealer/insurance-estimate')
def dealer_insurance_estimate(terms:InsuranceTerms,partner_id:str,asset_id:str,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    from app.services.finance_insurance_estimate import quote
    account=dealer_workspace(partner_id,asset_id=asset_id,db=db,user=user)['data']['accounts'][0]
    example=account.get('insurance_estimate')
    if not example:raise HTTPException(422,'A declared insurance example and driving evidence are required')
    return ok(quote(terms,example['driving_score'],qualifying_trips=example['qualifying_trips'],distinct_days=example['distinct_days']))


def forecast_account(db,user,partner_id,asset_id,selected_day=None,**terms):
    from app.services.finance_dealer import overview
    from app.services.demo_replay import replay_view
    scope=require_finance_scope(db,user,partner_id)
    assert_finance_asset(db,scope,asset_id)
    replay=replay_view(db,partner_id)
    cutoff=datetime.fromisoformat(replay['cutoff']) if replay and replay.get('cutoff') else None
    window=dict(work_start=selected_day,work_end=selected_day) if selected_day else {}
    account=overview(db,scope,asset_id=asset_id,cutoff=cutoff,forecast_detail=True,**window,**terms)['accounts'][0]
    if not account.get('emi_outlook'):raise HTTPException(422,'Complete shared work and repayment inputs are required for an outlook')
    if selected_day:
        day=next((d for d in account['days'] if d['date']==str(selected_day)),None)
        account['emi_outlook']['cash_explanation']['reference_day']=dict(date=str(selected_day),summary=day.get('summary') if day else None,
            complete_day=((day.get('alignment') or {}).get('complete_day') if (day.get('alignment') or {}).get('version')=='recorded-distance-v3' else day.get('summary') is not None) if day else None,
            provenance=('Estimated' if account.get('demo') or day.get('alignment') else 'Recorded') if day else 'Unavailable')
    return account


@router.get('/dealer/emi-outlook')
def dealer_emi_outlook(partner_id:str,asset_id:str,selected_day:date|None=None,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    return ok(forecast_account(db,user,partner_id,asset_id,selected_day=selected_day)['emi_outlook'])


@router.post('/dealer/emi-outlook')
def dealer_emi_preview(terms:EmiForecastTerms,partner_id:str,asset_id:str,selected_day:date|None=None,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    return ok(forecast_account(db,user,partner_id,asset_id,selected_day=selected_day,emi_terms=terms)['emi_outlook'])


@router.post('/dealer/renewal-outlook')
def dealer_renewal_preview(terms:RenewalForecastTerms,partner_id:str,asset_id:str,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    insurance=forecast_account(db,user,partner_id,asset_id,renewal_terms=terms).get('insurance_estimate')
    if not insurance:raise HTTPException(422,'Qualified driving inputs and a policy example are required')
    return ok(insurance['renewal_outlook'])


@router.get("/dealer/day.csv")
def dealer_day_export(partner_id:str,asset_id:str,local_date:date,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    from app.services.finance_dealer_daily import daily_csv
    data=dealer_day(partner_id,asset_id,local_date,db,user)
    content=daily_csv(data['data'])
    db.expire_all();require_finance_scope(db,user,partner_id)
    record_security_event(db,event_type='finance_day_export',user=user,metadata={'partner_id':partner_id,'asset_id':asset_id,'date':str(local_date)});db.commit()
    return Response(content,media_type='text/csv',headers={'Content-Disposition':'attachment; filename="trickee-day-breakdown.csv"','Cache-Control':'no-store'})


@router.get('/dealer/cash.csv')
def dealer_cash_export(partner_id:str,asset_id:str,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    from app.services.finance_dealer_charts import cash_csv
    data=dealer_workspace(partner_id,asset_id=asset_id,db=db,user=user)['data']
    scenario=(data['accounts'][0].get('work') or {}).get('cash_scenario')
    if not scenario:raise HTTPException(404,'A shared declared cash scenario has not been supplied')
    content=cash_csv(scenario)
    db.expire_all();scope=require_finance_scope(db,user,partner_id);assert_finance_asset(db,scope,asset_id)
    return Response(content,media_type='text/csv',headers={'Content-Disposition':'attachment; filename="trickee-cash-scenario.csv"','Cache-Control':'no-store'})


@router.get("/emi/export.csv")
def export_payment_attention(partner_id:str,statement:bool=False,asset_id:str|None=None,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    from app.services.finance_emi import report_csv,statement_csv
    data=servicing_view(db,user,partner_id)
    if asset_id:
        assert_finance_asset(db,require_finance_scope(db,user,partner_id),asset_id)
        data['records']=[r for r in data['records'] if r['asset_id']==asset_id]
    content=statement_csv(data) if statement else report_csv(data)
    db.expire_all();require_finance_scope(db,user,partner_id)
    record_security_event(db,event_type="finance_emi_export",user=user,metadata={"partner_id":partner_id,"revision":data["revision"]});db.commit()
    return Response(content,media_type="text/csv",headers={"Content-Disposition":'attachment; filename="trickee-repayment-attention.csv"',"Cache-Control":"no-store"})


@admin_router.post("/emi/preview")
def preview_payment_statement(payload:StatementCsv,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    from app.services.finance_emi import import_statement
    return ok(import_statement(db,user,payload))


@admin_router.post("/emi/import")
def import_payment_statement(payload:StatementCsv,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    from app.services.finance_emi import import_statement
    result=import_statement(db,user,payload,apply=True)
    record_security_event(db,event_type="finance_emi_statement_import",user=user,metadata={"partner_id":payload.partner_id,"revision":result.get("revision"),"input_hash":result["input_hash"]});db.commit()
    return ok(result)


@router.get("/emi/template.csv")
def repayment_template(partner_id:str,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    from app.services.finance_emi import template_csv
    require_finance_scope(db,user,partner_id)
    content=template_csv(db,partner_id)
    db.expire_all();require_finance_scope(db,user,partner_id)
    return Response(content,media_type="text/csv",headers={"Content-Disposition":'attachment; filename="trickee-repayment-template.csv"',"Cache-Control":"no-store"})
