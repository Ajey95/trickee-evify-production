"""Partner-scoped finance workspace and audited administration."""

import csv
import io
from datetime import datetime, timedelta, date
from decimal import Decimal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from typing import Literal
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
from app.services.finance_ingest import import_records, utc_time
from app.services.finance_metrics import asset_metrics, SLOTS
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
        or user.role not in {"finance_partner", "trickee_admin"}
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


def window(start: str | None, end: str | None):
    try:
        finish = utc_time(end) if end else datetime.utcnow()
        begin = utc_time(start) if start else finish - timedelta(days=30)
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
    if user.role != "trickee_admin":
        query = query.join(
            FinanceMembership, FinanceMembership.partner_id == FinancePartner.id
        ).filter(
            FinanceMembership.user_id == user.id,
            FinanceMembership.is_active.is_(True),
            FinancePartner.is_active.is_(True),
        )
    return ok(
        [
            {
                "id": p.id,
                "name": p.name,
                "timezone": p.timezone,
                "is_active": p.is_active,
            }
            for p in query.order_by(FinancePartner.name).all()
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
    begin, finish = window(start, end)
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
    begin, finish = window(start, end)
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
    begin, finish = window(start, end)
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
    begin, finish = window(start, end)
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
    begin, finish = window(start, end)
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
    begin, finish = window(start, end)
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
    begin, finish = window(start, end)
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
