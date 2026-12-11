from dataclasses import dataclass
from fastapi import HTTPException
from sqlalchemy.orm import Session
from app.models import User
from app.models.finance import FinancePartner, FinanceMembership, FinanceAsset
from app.config import get_settings
from app.services.audit import record_security_event


@dataclass(frozen=True)
class FinanceScope:
    user_id: str
    partner_id: str
    is_admin: bool = False
    data_tag: str = "finance"


def require_finance_scope(db: Session, user: User, partner_id: str) -> FinanceScope:
    if user.auth_provider == "demo":
        from app.services.finance_demo import is_demo_user, DEMO_PARTNERS
        if not is_demo_user(user) or partner_id not in DEMO_PARTNERS:
            raise HTTPException(403, "Demo access is limited to the showcase companies")
    if not get_settings().finance_enabled:
        raise HTTPException(404, "Finance workspace is not enabled")
    if (
        not user.is_active
        or user.deleted_at
        or user.role not in {"finance_partner", "trickee_admin"}
    ):
        raise HTTPException(403, "Finance workspace access required")
    partner = db.get(FinancePartner, partner_id)
    if not partner or not partner.is_active:
        raise HTTPException(403, "Finance partner is inactive or unavailable")
    admin = user.role == "trickee_admin"
    if (
        not admin
        and not db.query(FinanceMembership)
        .filter_by(partner_id=partner_id, user_id=user.id, is_active=True)
        .first()
    ):
        raise HTTPException(403, "Finance partner membership required")
    if admin:
        record_security_event(
            db,
            event_type="finance_admin_access",
            user=user,
            metadata={"partner_id": partner_id},
        )
    from app.services.serving_access import narrow_scope
    narrow_scope(db, partner=partner_id)
    return FinanceScope(user.id, partner_id, admin)


def assert_finance_asset(
    db: Session, scope: FinanceScope, asset_id: str
) -> FinanceAsset:
    asset = (
        db.query(FinanceAsset)
        .filter_by(id=asset_id, partner_id=scope.partner_id, data_tag="finance")
        .first()
    )
    if not asset:
        raise HTTPException(404, "Finance asset not found")
    return asset
