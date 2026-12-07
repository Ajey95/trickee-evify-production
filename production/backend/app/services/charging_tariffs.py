from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from fastapi import HTTPException
from app.models import FinanceChargingTariff
from app.models.finance import FinancePartner
from app.services.finance_ingest import digest
from app.services.geo import haversine_km


def tariff_view(row):
    return {**row.payload, "id": row.id, "is_active": row.is_active}


def lock_partner(db, partner_id):
    row = (
        db.query(FinancePartner)
        .filter_by(id=partner_id)
        .with_for_update()
        .populate_existing()
        .first()
    )
    if not row or not row.is_active:
        raise HTTPException(403, "Finance company is unavailable")
    return row


def publish_tariff(db, command, user):
    partner = lock_partner(db, command.partner_id)
    payload = command.model_dump(mode="json")
    hashed = digest(payload)
    old = (
        db.query(FinanceChargingTariff)
        .filter_by(created_by=user.id, action_id=command.action_id)
        .first()
    )
    if old:
        if old.command_hash != hashed:
            raise HTTPException(409, "Publication ID already used for different values")
        return tariff_view(old)
    today = datetime.now(ZoneInfo(partner.timezone)).date()
    if not today - timedelta(days=90) <= command.source_checked_on <= today:
        raise HTTPException(422, "Review the operator source within the last 90 days")
    if command.supersedes_tariff_id:
        previous = (
            db.query(FinanceChargingTariff)
            .filter_by(id=command.supersedes_tariff_id, partner_id=partner.id)
            .first()
        )
        if not previous:
            raise HTTPException(404, "Previous tariff not found in this company")
        if not previous.is_active:
            raise HTTPException(409, "Previous tariff has already been retired")
        previous.is_active = False
        previous.retired_by = user.id
        previous.retirement = {"replacement_action_id": command.action_id}
    # The wire format uses JSON numbers for quantities and prices.
    for key in ("charging_efficiency", "unit_price_per_kwh", "session_fee"):
        payload[key] = float(getattr(command, key))
    row = FinanceChargingTariff(
        partner_id=partner.id,
        payload=payload,
        action_id=command.action_id,
        created_by=user.id,
        command_hash=hashed,
        is_active=True,
    )
    db.add(row)
    db.flush()
    return tariff_view(row)


def retire_tariff(db, tariff_id, command, user):
    lock_partner(db, command.partner_id)
    table = db.query(FinanceChargingTariff)
    payload = command.model_dump(mode="json") | {"tariff_id": tariff_id}
    replay = table.filter_by(
        retired_by=user.id, retire_action_id=command.action_id
    ).first()
    if replay:
        if replay.retirement != payload:
            raise HTTPException(409, "Retirement ID already used for different values")
        return tariff_view(replay)
    row = table.filter_by(id=tariff_id, partner_id=command.partner_id).first()
    if not row:
        raise HTTPException(404, "Tariff not found")
    if not row.is_active:
        raise HTTPException(409, "Tariff has already been retired")
    row.is_active = False
    row.retired_by = user.id
    row.retire_action_id = command.action_id
    row.retirement = payload
    return tariff_view(row)


def select_tariff(db, partner, day, location, currency, tariff_id):
    today = datetime.now(ZoneInfo(partner.timezone)).date()
    cutoff = (today - timedelta(days=90)).isoformat()
    exact, areas = [], []
    for row in db.query(FinanceChargingTariff).filter_by(
        partner_id=partner.id, is_active=True
    ):
        rate = row.payload
        if tariff_id and row.id != tariff_id:
            continue
        if not (
            rate["currency"] == currency
            and rate["valid_from"] <= day.isoformat() <= rate["valid_to"]
            and cutoff <= rate["source_checked_on"] <= today.isoformat()
        ):
            continue
        if rate.get("station_place_id"):
            if location["place_id"] == rate["station_place_id"]:
                exact.append(row)
            continue
        if location["place_id"]:
            continue  # A geofence cannot establish the identity of a selected station.
        # A named stop supplies station evidence. Do not replace that identity
        # with an unrelated reviewed business just because their fences overlap.
        name = location.get("station_name")
        if name and not tariff_id and name.casefold() != rate["name"].casefold():
            continue
        if location["latitude"] is not None and rate["latitude"] is not None:
            meters = 1000 * haversine_km(
                location["latitude"],
                location["longitude"],
                rate["latitude"],
                rate["longitude"],
            )
            if meters <= rate["radius_m"]:
                areas.append(row)
    eligible = exact or areas
    if len(eligible) == 1:
        return eligible[0], None
    if len(eligible) > 1:
        return (
            None,
            "Multiple reviewed tariffs match this charge. Select the applicable tariff.",
        )
    return None, "No reviewed tariff matches this location, date and currency."
