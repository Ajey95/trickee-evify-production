from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo
import csv
import io
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select, text
from app.models.programmes import (
    ProgrammePolicy,
    ProgrammeEntry as Entry,
    ServiceRecord,
)
from app.models.planning import PlanningRevision
from app.routers.finance import finance_gate
from app.routers.finance_economics import mobile_gate
from app.routers.planning import DB, Actor
from app.schemas.api import ApiResponse, ok
from app.schemas.programmes import (
    PURPOSE,
    SHARED_FIELDS,
    Action,
    Reserve,
    Service,
    Credit,
    Policy,
    Sharing,
    Summary,
    SharedSummary,
    Page,
    Carbon,
)
from app.schemas.programmes import (
    RewardAction,
    ServiceView,
    CreditCase,
    CreditView,
    MeterView,
    PolicyView,
    InsuranceView,
    Meter,
)
from app.schemas.planning import SharingCommand
from app.services.planning_access import planner_session, authorize, PlannerScope
from app.services.planning_commands import save, scope_rows, view
from app.services.financial_planner import instant
from app.services.programme_views import (
    summary,
    totals,
    owned,
    page,
    entry_view,
    service_view,
)
from app.services.programme_commands import record_service, credit, credit_state
from app.services.rewards import action
from app.services.auth import require_roles

driver = APIRouter(
    prefix="/mobile/programmes",
    dependencies=[Depends(mobile_gate)],
    tags=["driver programmes"],
)
partner = APIRouter(
    prefix="/finance/programmes",
    dependencies=[Depends(finance_gate)],
    tags=["shared programmes"],
)
admin = APIRouter(
    prefix="/admin/finance/programmes",
    dependencies=[Depends(finance_gate), Depends(require_roles("trickee_admin"))],
    tags=["programme administration"],
)


def owner(db, user, asset, intent="read"):
    return authorize(db, user.id, asset=asset, intent=intent, purpose=PURPOSE)


def shared(db, user, partner, handle):
    return authorize(db, user.id, partner=partner, handle=handle, purpose=PURPOSE)


def local_today(sc):
    return datetime.now(ZoneInfo(sc.timezone)).date()


@driver.put("/sharing", response_model=ApiResponse[Sharing])
def put_sharing(cmd: SharingCommand, db: DB, user: Actor):
    with planner_session(db, write=True) as private:
        sc = owner(private, user, cmd.asset_id, "write" if cmd.granted else "revoke")
        return ok(
            save(
                private,
                sc,
                cmd,
                "sharing",
                purpose=PURPOSE,
                shared_fields=SHARED_FIELDS,
            )
        )


@driver.get("/sharing", response_model=ApiResponse[Sharing])
def get_sharing(asset_id: str, db: DB, user: Actor):
    with planner_session(db) as private:
        sc = owner(private, user, asset_id)
        r = private.scalar(
            scope_rows(sc, "sharing")
            .where(PlanningRevision.record_key == PURPOSE)
            .order_by(PlanningRevision.revision.desc())
            .limit(1)
        )
        if not r:
            raise HTTPException(404, "No programme consent")
        return ok(view(r, sc, shared_fields=SHARED_FIELDS))


@driver.get("/summary", response_model=ApiResponse[Summary])
def get_summary(asset_id: str, month: date, db: DB, user: Actor, as_of: datetime | None = None):
    with planner_session(db) as private:
        sc = owner(private, user, asset_id)
        at=instant(as_of)
        today=at.replace(tzinfo=timezone.utc).astimezone(ZoneInfo(sc.timezone)).date()
        result = summary(private, sc, month, at, today)
    with planner_session(db) as private:
        current = owner(private, user, asset_id)
        recheck_maintenance(private, sc, current, result)
    return ok(result)


@partner.get("/{handle}/summary", response_model=ApiResponse[SharedSummary])
def get_shared(handle: str, partner_id: str, month: date, db: DB, user: Actor, as_of: datetime | None = None):
    with planner_session(db) as private:
        sc = shared(private, user, partner_id, handle)
        at=instant(as_of)
        today=at.replace(tzinfo=timezone.utc).astimezone(ZoneInfo(sc.timezone)).date()
        data = summary(private, sc, month, at, today, shared=True)
    with planner_session(db) as private:
        current = shared(private, user, partner_id, handle)
        recheck_maintenance(private, sc, current, data)
    return ok(data)


def recheck_maintenance(db, prior_scope, sc, result):
    from app.services.programme_views import asset_status, condition, maintenance_view

    if prior_scope != sc:
        result["maintenance"] = asset_status(db, sc, local_today(sc), instant(None))
        return
    prior = result["maintenance"]
    if prior["state"] == "fault":
        return
    fresh = maintenance_view(
        prior["routine"], prior["policy_id"], condition(db, sc, instant(None))
    )
    if (
        fresh["state"] not in {"fault", "unknown"}
        and fresh["safety"]["revision"] != prior["safety"]["revision"]
    ):
        fresh.update(
            state="unknown", service_action="Verify current vehicle safety status"
        )
    result["maintenance"] = fresh


@driver.get("/insurance", response_model=ApiResponse[InsuranceView])
def insurance(asset_id: str, month: date, db: DB, user: Actor):
    from app.services.programme_insurance import assess_driver

    with planner_session(db) as private:
        return ok(
            assess_driver(private, owner(private, user, asset_id), month, instant(None))
        )


@driver.get("/history", response_model=ApiResponse[Page])
def history(
    asset_id: str,
    db: DB,
    user: Actor,
    domain: str = Query(pattern="^(trips|rewards|services|credits)$"),
    limit: int = Query(25, ge=1, le=100),
    offset: int = Query(0, ge=0, le=100000),
):
    with planner_session(db) as private:
        sc = owner(private, user, asset_id)
        if domain == "services":
            if not sc.active_assignment:
                raise HTTPException(404, "No current vehicle assignment")
            query = (
                select(ServiceRecord)
                .filter_by(vehicle_id=sc.vehicle_id)
                .order_by(ServiceRecord.created_at.desc(), ServiceRecord.id.desc())
            )
            mapper = service_view
        else:
            if domain == "rewards":
                query = (
                    select(Entry)
                    .filter_by(
                        partner_id=sc.partner_id, beneficiary_id=sc.beneficiary_id
                    )
                    .where(Entry.kind != "credit")
                )
                mapper = lambda r: dict(
                    id=r.id,
                    posted_at=r.created_at,
                    kind=r.kind,
                    points=r.points,
                    source=r.subject,
                    reversal_of=r.reversal_of,
                )
            else:
                query = owned(Entry, sc).where(
                    Entry.kind.in_(
                        ["trip", "trip_reversal"] if domain == "trips" else ["credit"]
                    )
                )
                mapper = entry_view
            query = query.order_by(Entry.created_at.desc(), Entry.id.desc())
        rows = private.scalars(query.offset(offset).limit(limit + 1)).all()
        return ok(page(rows, offset, limit, mapper))


@driver.post("/rewards/reserve", response_model=ApiResponse[RewardAction])
def reserve(cmd: Reserve, db: DB, user: Actor):
    with planner_session(db, write=True) as private:
        sc = owner(private, user, cmd.asset_id, "write")
        return ok(
            action(private, sc, cmd, "reserve", None, local_today(sc), instant(None))
        )


@driver.post(
    "/rewards/{reservation}/{operation}", response_model=ApiResponse[RewardAction]
)
def settle(reservation: str, operation: str, cmd: Action, db: DB, user: Actor):
    if operation not in {"consume", "release"}:
        raise HTTPException(404, "Unknown reservation command")
    with planner_session(db, write=True) as private:
        sc = owner(private, user, cmd.asset_id, "write")
        return ok(
            action(
                private, sc, cmd, operation, reservation, local_today(sc), instant(None)
            )
        )


@driver.post("/services", response_model=ApiResponse[ServiceView])
def service(cmd: Service, db: DB, user: Actor):
    with planner_session(db, write=True) as private:
        sc = owner(private, user, cmd.asset_id, "write")
        return ok(record_service(private, sc, user.id, cmd, local_today(sc)))


@driver.post("/carbon/meter", response_model=ApiResponse[MeterView])
def meter(cmd: Meter, db: DB, user: Actor):
    from app.services.programme_commands import meter_command

    with planner_session(db, write=True) as private:
        return ok(
            meter_command(private, owner(private, user, cmd.asset_id, "write"), cmd)
        )


@driver.get("/carbon", response_model=ApiResponse[Carbon])
def monthly(
    asset_id: str, month: date, db: DB, user: Actor, as_of: datetime | None = None
):
    with planner_session(db) as private:
        return ok(
            totals(private, owner(private, user, asset_id), month, instant(as_of))[0]
        )


def export(data):
    stream = io.StringIO()
    writer = csv.DictWriter(stream, fieldnames=list(data))
    writer.writeheader()
    writer.writerow(data)
    return Response(
        stream.getvalue(),
        media_type="text/csv",
        headers={
            "Cache-Control": "no-store",
            "Content-Disposition": "attachment; filename=programme-carbon.csv",
        },
    )


@driver.get("/carbon/export")
def driver_export(
    asset_id: str, month: date, db: DB, user: Actor, as_of: datetime | None = None
):
    with planner_session(db) as private:
        return export(
            totals(private, owner(private, user, asset_id), month, instant(as_of))[0]
        )


@partner.get("/{handle}/carbon/export")
def shared_export(
    handle: str,
    partner_id: str,
    month: date,
    db: DB,
    user: Actor,
    as_of: datetime | None = None,
):
    with planner_session(db) as private:
        data = totals(
            private, shared(private, user, partner_id, handle), month, instant(as_of)
        )[0]
    with planner_session(db) as private:
        shared(private, user, partner_id, handle)
    return export(data)


@driver.post("/credit-cases", response_model=ApiResponse[CreditView])
def credit_command(cmd: Credit, db: DB, user: Actor):
    with planner_session(db, write=True) as private:
        return ok(
            credit(
                private,
                owner(private, user, cmd.asset_id, "write"),
                user.id,
                cmd,
            )
        )


@driver.get("/credit-cases/{case_id}", response_model=ApiResponse[CreditCase])
def get_case(asset_id: str, case_id: str, db: DB, user: Actor):
    with planner_session(db) as private:
        return ok(credit_state(private, owner(private, user, asset_id), case_id))


@admin.post("/{handle}/credit-cases", response_model=ApiResponse[CreditView])
def review(handle: str, partner_id: str, cmd: Credit, db: DB, user: Actor):
    with planner_session(db, write=True) as private:
        sc = shared(private, user, partner_id, handle)
        if sc.asset_id != cmd.asset_id:
            raise HTTPException(404, "Case unavailable")
        return ok(credit(private, sc, user.id, cmd, admin=True))


ADMIN_SCOPE = """SELECT a.id AS asset_id,a.partner_id,a.operational_vehicle_id AS vehicle_id,
    a.operational_driver_id AS driver_id,p.timezone FROM finance_assets a JOIN finance_partners p ON p.id=a.partner_id
    JOIN users u ON u.id=:actor AND u.role='trickee_admin' AND u.is_active AND u.deleted_at IS NULL
    WHERE a.id=:asset AND a.partner_id=:partner AND a.enrollment_active AND p.is_active AND a.data_tag='finance'"""


def admin_scope(db, user, asset, partner):
    params = dict(actor=user.id, asset=asset, partner=partner)
    if db.get_bind().dialect.name == "postgresql":
        for k, v in params.items():
            db.execute(
                text("SELECT set_config(:key,:v,true)"), dict(key="programme." + k, v=v)
            )
        row = db.scalar(text("SELECT programme_admin_scope()"))
    else:
        row = db.execute(text(ADMIN_SCOPE), params).mappings().first()
    if not row:
        raise HTTPException(404, "Scoped asset unavailable")
    return PlannerScope(
        **dict(row),
        beneficiary_id=user.id,
        asset_epoch=0,
        user_epoch=0,
        active_assignment=True,
    )


@admin.post("/services", response_model=ApiResponse[ServiceView])
def admin_service(partner_id: str, cmd: Service, db: DB, user: Actor):
    with planner_session(db, write=True) as private:
        sc = admin_scope(private, user, cmd.asset_id, partner_id)
        return ok(record_service(private, sc, user.id, cmd, local_today(sc)))


@admin.post("/policies", response_model=ApiResponse[PolicyView])
def policy(cmd: Policy, db: DB, user: Actor):
    if cmd.effective_at.tzinfo is None:
        raise HTTPException(422, "Policy time requires timezone")
    at = cmd.effective_at.astimezone(timezone.utc).replace(tzinfo=None)
    with planner_session(db, write=True) as private:
        sc = admin_scope(private, user, cmd.asset_id, cmd.partner_id)
        settings = cmd.model_dump(
            mode="json", exclude={"asset_id", "partner_id", "effective_at"}
        )
        prev = private.scalar(
            select(ProgrammePolicy).filter_by(
                partner_id=sc.partner_id, asset_id=sc.asset_id, effective_at=at
            )
        )
        if prev:
            if prev.settings != settings:
                raise HTTPException(409, "Effective policy version already exists")
            return ok(dict(id=prev.id, settings=prev.settings))
        if at < instant(None):
            raise HTTPException(422, "Publish a prospective policy")
        from sqlalchemy.dialects.postgresql import insert as pg_insert
        from sqlalchemy.dialects.sqlite import insert as sqlite_insert

        insert = (
            pg_insert
            if private.get_bind().dialect.name == "postgresql"
            else sqlite_insert
        )
        key = dict(partner_id=sc.partner_id, asset_id=sc.asset_id, effective_at=at)
        private.execute(
            insert(ProgrammePolicy)
            .values(**key, settings=settings)
            .on_conflict_do_nothing(index_elements=list(key))
        )
        row = private.scalar(select(ProgrammePolicy).filter_by(**key))
        if row is None or row.settings != settings:
            raise HTTPException(409, "Effective policy version already exists")
        return ok(dict(id=row.id, settings=row.settings))
