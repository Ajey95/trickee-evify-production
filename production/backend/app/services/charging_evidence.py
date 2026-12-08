"""Only attributable location samples and meter or battery measurements enter receipts."""

from datetime import timedelta, timezone
from math import isfinite
from urllib.parse import urlencode
from app.models import MobileLocationPoint, Telemetry, Vehicle
from app.models.finance_economics import FinanceRateCard
from app.services.finance_energy import dec, money
from app.services.charging_tariffs import select_tariff


def utc_naive(value):
    return (
        value.astimezone(timezone.utc).replace(tzinfo=None) if value.tzinfo else value
    )


def own_coordinates(db, user_id, driver_id, vehicle_id, at):
    at = utc_naive(at)
    earliest = at - timedelta(minutes=5)
    points = db.query(MobileLocationPoint).filter_by(
        user_id=user_id, driver_id=driver_id
    )
    if vehicle_id:
        points = points.filter(
            MobileLocationPoint.vehicle_id.in_([vehicle_id])
            | MobileLocationPoint.vehicle_id.is_(None)
        )
    point = (
        points.filter(MobileLocationPoint.captured_at.between(earliest, at))
        .order_by(MobileLocationPoint.captured_at.desc())
        .first()
    )
    readings = (
        db.query(Telemetry)
        .filter_by(driver_id=driver_id, vehicle_id=vehicle_id)
        .filter(
            Telemetry.recorded_at.between(earliest, at),
            Telemetry.lat.is_not(None),
            Telemetry.lng.is_not(None),
        )
    )
    reading = (
        readings.order_by(Telemetry.recorded_at.desc()).first() if vehicle_id else None
    )
    candidates = []
    if point:
        candidates.append((point.captured_at, point.lat, point.lng))
    if reading:
        candidates.append((reading.recorded_at, reading.lat, reading.lng))
    for _, lat, lng in sorted(candidates, reverse=True):
        if -90 <= lat <= 90 and -180 <= lng <= 180:
            return lat, lng
    return None, None


def location_view(inputs):
    lat, lng = inputs.get("latitude"), inputs.get("longitude")
    place = inputs.get("station_place_id")
    params = {"api": 1, "query": f"{lat},{lng}"}
    if place:
        params["query_place_id"] = place
    return dict(
        latitude=lat,
        longitude=lng,
        place_id=place,
        station_name=inputs.get("station_name"),
        area=None,
        maps_url="https://www.google.com/maps/search/?" + urlencode(params)
        if lat is not None and lng is not None
        else None,
    )


def current_polarity(db, asset, day):
    # Assigned, dated, reviewed vehicle rate cards carry the existing polarity declaration.
    ids = asset.mapping.get("economics_rate_card_ids", [])
    cards = (
        db.query(FinanceRateCard)
        .filter(
            FinanceRateCard.id.in_(ids),
            FinanceRateCard.partner_id == asset.partner_id,
            FinanceRateCard.is_active.is_(True),
            FinanceRateCard.valid_from <= day,
            FinanceRateCard.valid_to >= day,
        )
        .all()
    )
    polarities = {card.rates.get("positive_current", "unknown") for card in cards}
    return polarities.pop() if len(polarities) == 1 else "unknown"


def observed_battery_kwh(db, asset, charge, day):
    polarity = current_polarity(db, asset, day)
    if polarity not in {"charge", "discharge"} or charge.ended_at <= charge.started_at:
        return None
    rows = (
        db.query(Telemetry.recorded_at, Telemetry.current, Telemetry.battery_voltage, Telemetry.charge_plug)
        .filter_by(driver_id=charge.driver_id, vehicle_id=charge.vehicle_id)
        .filter(Telemetry.recorded_at.between(charge.started_at, charge.ended_at))
        .order_by(Telemetry.recorded_at)
        .all()
    )
    if len(rows) < 5:
        return None
    sign = 1 if polarity == "charge" else -1
    seconds_covered = watt_seconds = 0
    useful = set()
    for a, b in zip(rows, rows[1:]):
        seconds = (b.recorded_at - a.recorded_at).total_seconds()
        if not (0 < seconds <= 600 and a.charge_plug and b.charge_plug):
            continue
        if any(
            not isfinite(r.current)
            or not isfinite(r.battery_voltage)
            or r.battery_voltage <= 0
            for r in (a, b)
        ):
            continue
        watt_seconds += (
            sign
            * (a.current * a.battery_voltage + b.current * b.battery_voltage)
            * seconds
            / 2
        )
        seconds_covered += seconds
        useful.update((a.recorded_at, b.recorded_at))
    if (
        len(useful) >= 5
        and seconds_covered
        >= 0.9 * (charge.ended_at - charge.started_at).total_seconds()
        and watt_seconds > 0
    ):
        return watt_seconds / 3600000
    return None


def purchased_energy(db, asset, charge, day, inputs, efficiency):
    supplied = inputs.get("charged_kwh")
    if supplied is not None:
        return float(supplied), "driver_reported"
    if efficiency is None:
        return None, None
    observed = observed_battery_kwh(db, asset, charge, day)
    if observed is not None:
        return round(observed / efficiency, 6), "charging_telemetry"
    vehicle = db.get(Vehicle, charge.vehicle_id)
    capacity = vehicle.battery_capacity_kwh if vehicle else None
    if (
        capacity
        and isfinite(capacity)
        and capacity > 0
        and charge.soc_start is not None
        and charge.soc_end is not None
        and 0 <= charge.soc_start < charge.soc_end <= 100
    ):
        return round(
            capacity * (charge.soc_end - charge.soc_start) / 100 / efficiency, 6
        ), "battery_capacity_soc"
    return None, None


def empty_basis(inputs, reason, status="unavailable"):
    return dict(
        status=status,
        estimated_amount=None,
        currency=inputs.get("currency", "INR"),
        energy_kwh=inputs.get("charged_kwh"),
        energy_source="driver_reported"
        if inputs.get("charged_kwh") is not None
        else None,
        unit_price_per_kwh=None,
        session_fee=None,
        charging_efficiency=None,
        source=status,
        source_url=None,
        source_checked_on=None,
        source_quote=None,
        location=location_view(inputs),
        reason=reason,
        tariff_id=None,
        google_search_html=None,
    )


def estimate(db, partner, asset, charge, day, inputs, investigation=None):
    basis = empty_basis(inputs, None)
    location = basis["location"]
    row, reason = select_tariff(
        db, partner, day, location, basis["currency"], inputs.get("tariff_id")
    )
    if not row:
        # Provider names, addresses, quotes and HTML are ephemeral. Generate the
        # Maps investigation link locally from a confirmed identifier and own GPS.
        if investigation:
            match = (investigation.get("location") or {}).get("place_id")
            if (
                match
                and isinstance(match, str)
                and len(match) <= 255
                and (not location["place_id"] or match == location["place_id"])
            ):
                location.update(location_view(inputs | {"station_place_id": match}))
            if (
                reason.startswith("No reviewed")
                and investigation.get("status") == "unavailable"
            ):
                reason = investigation.get("reason") or reason
        basis["reason"] = reason
        return basis
    rate = row.payload
    efficiency = rate["charging_efficiency"]
    energy, source = purchased_energy(db, asset, charge, day, inputs, efficiency)
    basis.update(
        energy_kwh=energy,
        energy_source=source,
        unit_price_per_kwh=rate["unit_price_per_kwh"],
        session_fee=rate["session_fee"],
        charging_efficiency=efficiency,
        source="reviewed_tariff",
        source_url=rate["source_url"],
        source_checked_on=rate["source_checked_on"],
        tariff_id=row.id,
    )
    location.update(
        area=rate["region"], station_name=location["station_name"] or rate["name"]
    )
    if energy is None:
        basis["reason"] = (
            "Purchased kWh unavailable. Enter meter kWh or the paid amount."
        )
    else:
        basis.update(
            status="estimated",
            estimated_amount=money(
                dec(energy) * dec(rate["unit_price_per_kwh"]) + dec(rate["session_fee"])
            ),
        )
    return basis
