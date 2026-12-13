"""Build a fresh, local-only Finance history from the six masked provider files."""
import argparse
import csv
import hashlib
import io
import math
import os
import secrets
import sys
import zipfile
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
PARTNER = "company-telemetry"
# Source event time, then Finance field -> source field. Do not infer missing signals.
SOURCES = {
    "euler": ("vehicle_last_updated_at", dict(speed="speed", odometer_km="odometer",
        soc="battery_soc", soh="battery_soh", temp_max="battery_temperature",
        battery_voltage="battery_voltage")),
    "mahindra": ("last_connected", dict(odometer_km="odometer", soc="soc", temp_max="battery_temp")),
    "montra": ("event_utc_time", dict(speed="speed", soc="soc", temp_max="battery_temperature",
        battery_voltage="battery_voltage", odometer_km="odometer")),
    "jsa": ("device_date", dict(speed="speed", odometer_km="odometer", soc="state_of_charge",
        temp_max="batt_high_temp", battery_voltage="battery_voltage")),
    "piaggio": ("can_timestamp", dict(speed="speed", odometer_km="odometer",
        soc="soc", temp_max="battery_temperature", battery_voltage="battery_voltage")),
    "bajaj": (None, dict(odometer_km="HMI_ICL_ODO_Act_m_signal", soc="ESS_BMS_Soc_Est_perc_signal",
        cycles="ESS_BMS_ChgCycle_Act_count_signal", temp_max="ESS_BMS_Temperature_Act_degC_signal")),
}


def reading(oem, field, value):
    if value is None or not math.isfinite(value):
        return None, "empty"
    if (oem == "piaggio" and field == "battery_voltage"):
        return None, "unit_unconfirmed"
    if oem == "montra" and field == "odometer_km" and value == 0:
        return None, "unknown_semantics"
    if field in ("speed", "cycles", "odometer_km") and value < 0:
        return None, "negative"
    if field in ("soc", "soh") and not 0 <= value <= 100:
        return None, "outside_percent_range"
    if field == "odometer_km" and oem == "bajaj":
        value /= 1000
    return value, None


def gps_columns(oem):
    from app.services.source_vehicle_activity import FIELDS
    config = FIELDS[oem]
    return {"recorded_at", "latitude", "longitude", config["location"]} | {
        config[k] for k in ("invalid", "valid") if k in config
    }


def gps_days(table, oem, cutoff):
    from collections import defaultdict
    from zoneinfo import ZoneInfo
    from app.services.source_vehicle_activity import FIELDS, boolean
    from app.services.vehicle_activity import sample
    config = FIELDS[oem]
    tz = ZoneInfo("Asia/Kolkata")
    fixes = {}
    for row in table.select(sorted(gps_columns(oem) | {"_ordinal"})).to_pylist():
        clock = row[config["location"]]
        recorded = row["recorded_at"]
        lat, lng = row["latitude"], row["longitude"]
        if not clock or not recorded or max(clock, recorded) > cutoff:
            continue
        if not -5 <= (recorded - clock).total_seconds() <= 300:
            continue
        if lat is None or lng is None or not (-90 <= lat <= 90 and -180 <= lng <= 180) or (lat == lng == 0):
            continue
        if boolean(row.get(config.get("invalid"))) or str(row.get(config.get("valid"))).upper() in {"FALSE","V","0","INVALID"}:
            continue
        if clock in fixes:
            old = fixes[clock]
            if old and (old["lat"], old["lng"]) != (lat, lng):
                fixes[clock] = None
            continue
        fixes[clock] = dict(lat=lat, lng=lng, time=clock.isoformat(), ordinal=row["_ordinal"],
                            proxy=bool(config.get("proxy")), clock=config["location"])
    days = defaultdict(list)
    for clock, point in sorted(fixes.items()):
        if point:
            days[str(clock.astimezone(tz).date())].append(point)
    return {day: sample(points, 24) for day, points in days.items()}


def observations(table, oem, filename, checksum):
    clock, fields = SOURCES[oem]
    ordinals = table["_ordinal"].to_pylist()
    result = {}
    for key, col in fields.items():
        stamp = clock or col.removesuffix("_signal") + "_timestamp"
        samples = {}
        for ts, raw, ordinal in zip(table[stamp].to_pylist(), table[col].to_pylist(), ordinals):
            if ts is None:
                continue
            if ts.tzinfo is None:
                raise ValueError("Ambiguous timestamp in " + filename)
            value, reason = reading(oem, key, raw)
            if ts in samples:
                if samples[ts]["raw_value"] != raw:
                    samples[ts].update(value=None, reason="conflicting_readings")
                continue
            samples[ts] = dict(at=ts.isoformat(), value=value, raw_value=raw if raw is not None and math.isfinite(raw) else None,
                               reason=reason, source_column=col, source_clock=stamp,
                               source_reference=filename, source_file_hash=checksum, source_row_ordinal=ordinal)
        result[key] = [samples[t] for t in sorted(samples)]
    return result


def build(archive, destination):
    import pyarrow as pa
    import pyarrow.compute as pc
    import pyarrow.parquet as pq
    from app.database import Base
    from app.models.finance import FinancePartner, FinanceAsset, FinanceDailyMetric
    from app.services.oem_analytics import project_history, at
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    engine = create_engine("sqlite:///" + destination.as_posix())
    Base.metadata.create_all(engine)
    with zipfile.ZipFile(archive) as z, Session(engine) as db:
        rows = list(csv.DictReader(io.StringIO(z.read("vehicle_index.csv").decode("utf-8-sig"))))
        index = {r["ckvid"]: r for r in rows}
        if not rows or len(index) != len(rows):
            raise ValueError("Missing or duplicate vehicle IDs")
        db.add(FinancePartner(id=PARTNER, name="Company telemetry", timezone="Asia/Kolkata"))
        db.flush()
        seen = set()
        for oem, (clock, fields) in SOURCES.items():
            filename = oem + ".parquet"
            data = z.read(filename)
            checksum = hashlib.sha256(data).hexdigest()
            clocks = {clock} if clock else {s.removesuffix("_signal") + "_timestamp" for s in fields.values()}
            table = pq.read_table(io.BytesIO(data), columns=sorted({"ckvid", *clocks, *fields.values()} | gps_columns(oem)))
            table = table.append_column("_ordinal", pa.array(range(len(table))))
            for vehicle in table["ckvid"].unique().to_pylist():
                info = index[vehicle]
                subset = table.filter(pc.equal(table["ckvid"], vehicle))
                if vehicle in seen or oem != info["oem"].lower() or len(subset) != int(info["rows"]):
                    raise ValueError("Vehicle index and provider export disagree")
                seen.add(vehicle)
                obs = observations(subset, oem, filename, checksum)
                cutoff = max(datetime.fromisoformat(s[-1]["at"]) for s in obs.values() if s).isoformat()
                days = project_history(obs, "Asia/Kolkata", cutoff, filename, available_fields=fields)
                positions = gps_days(subset, oem, datetime.fromisoformat(cutoff))
                version = "masked-" + checksum[:16]
                profile = {k: info[k] or None for k in ("oem","variant","vehicle_class","region")}
                history = dict(projection_version=version, as_of=cutoff, start_date=min(days),
                               end_date=max(days), dataset=filename, source_file_hash=checksum, rows=len(subset))
                asset = FinanceAsset(partner_id=PARTNER, external_asset_id=vehicle, source="provider-oem-history",
                                     mapping=dict(oem_profile=profile, oem_history=history))
                db.add(asset)
                db.flush()
                for day, payload in days.items():
                    payload["gps_samples"] = positions.get(day, [])
                    fingerprint = hashlib.sha256((checksum + vehicle + day).encode()).hexdigest()
                    db.add(FinanceDailyMetric(partner_id=PARTNER, asset_id=asset.id, local_date=date.fromisoformat(day),
                                              version=version, input_hash=fingerprint, payload=payload))
                db.flush()
                print(oem, vehicle, len(subset), len(days), flush=True)
                del obs, days
                at.cache_clear()
        if seen != set(index):
            raise ValueError("Missing vehicles")
        db.commit()
    engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("database", type=Path)
    args = parser.parse_args()
    dest = args.database.resolve()
    os.environ.update(ENVIRONMENT="development", DATABASE_URL="sqlite:///:memory:", DEMO_SEED="false",
                      SECRET_KEY=secrets.token_hex(40), LIVE_STATE_REDIS_ENABLED="false")
    dest.touch(exist_ok=False)
    try:
        build(args.archive, dest)
    except Exception:
        dest.unlink(missing_ok=True)
        raise
