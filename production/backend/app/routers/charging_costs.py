from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import FinanceChargingTariff, User, MobileChargingSession
from app.models.finance import FinanceAsset
from app.routers.finance import finance_gate
from app.routers.finance_economics import mobile_gate, saved
from app.schemas.api import ApiResponse, ok
from app.schemas.finance_charging import (
    ChargingCostCommand,
    ChargingCostView,
    ChargingTariffCommand,
    RetireTariffCommand,
)
from app.services.auth import get_current_user, require_roles
from app.services.charging_tariffs import publish_tariff, retire_tariff, tariff_view
from app.services.finance_access import require_finance_scope
from app.services.finance_charging import (
    require_receipt,
    receipt_view,
    record_charging,
    enrolled,
)
from app.services.finance_economics import driver_scope

driver = APIRouter(
    prefix="/mobile/finance/economics", dependencies=[Depends(mobile_gate)]
)
admin = APIRouter(
    prefix="/admin/finance/economics",
    dependencies=[Depends(finance_gate), Depends(require_roles("trickee_admin"))],
)
finance = APIRouter(prefix="/finance/economics", dependencies=[Depends(finance_gate)])


@driver.get("/charging/{session_id}", response_model=ApiResponse[ChargingCostView])
def read_charge(
    session_id: str,
    asset_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    scope = driver_scope(db, user, asset_id)
    row = require_receipt(db, scope, asset_id, session_id, user)
    return ok(
        receipt_view(
            row,
            enrolled(
                db.get(FinanceAsset, asset_id),
                db.get(MobileChargingSession, session_id),
            ),
        )
    )


@driver.post("/charging/{session_id}", response_model=ApiResponse[ChargingCostView])
def driver_charge(
    session_id: str,
    command: ChargingCostCommand,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    scope = driver_scope(db, user, command.asset_id, write=True)
    if command.partner_id not in {None, scope.partner_id}:
        raise HTTPException(403, "Company does not match your finance asset")
    return saved(
        db,
        user,
        scope.partner_id,
        "finance_driver_charging_cost",
        lambda: record_charging(db, scope, session_id, command, user),
    )


@admin.post("/charging/{session_id}", response_model=ApiResponse[ChargingCostView])
def admin_charge(
    session_id: str,
    command: ChargingCostCommand,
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
        "finance_admin_charging_cost",
        lambda: record_charging(db, scope, session_id, command, user),
    )


@admin.get("/charging-tariffs")
@finance.get("/charging-tariffs")
def list_tariffs(
    partner_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_finance_scope(db, user, partner_id)
    return ok(
        [
            tariff_view(row)
            for row in db.query(FinanceChargingTariff)
            .filter_by(partner_id=partner_id)
            .order_by(FinanceChargingTariff.created_at.desc())
        ]
    )


@admin.post("/charging-tariffs")
def create_tariff(
    command: ChargingTariffCommand,
    partner_id: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if partner_id is not None and partner_id != command.partner_id:
        raise HTTPException(422, "Company must match the tariff publication")
    require_finance_scope(db, user, command.partner_id)
    return saved(
        db,
        user,
        command.partner_id,
        "finance_charging_tariff_published",
        lambda: publish_tariff(db, command, user),
    )


@admin.post("/charging-tariffs/{tariff_id}/retire")
def retire(
    tariff_id: str,
    command: RetireTariffCommand,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_finance_scope(db, user, command.partner_id)
    return saved(
        db,
        user,
        command.partner_id,
        "finance_charging_tariff_retired",
        lambda: retire_tariff(db, tariff_id, command, user),
    )
