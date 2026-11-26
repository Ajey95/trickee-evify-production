"""Admin-only finance ingestion; accepts sparse observations without invented CAN data."""

import hashlib
import json
import math
from datetime import datetime, timezone
from fastapi import HTTPException
from app.models.finance import (
    FinanceAsset,
    FinanceIngestBatch,
    FinanceTelemetryEvent,
    FinanceAssessment,
)


def digest(value) -> str:
    return hashlib.sha256(
        json.dumps(
            value, sort_keys=True, separators=(",", ":"), default=str, allow_nan=False
        ).encode()
    ).hexdigest()


def utc_time(value) -> datetime:
    if not value:
        raise ValueError("Missing event timestamp")
    dt = (
        value
        if isinstance(value, datetime)
        else datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    )
    # Naive source times require an explicit offset rather than silently guessing a locale.
    if dt.tzinfo is None:
        raise ValueError("Timestamp requires timezone offset")
    return dt.astimezone(timezone.utc).replace(tzinfo=None)


ALIASES = {
    "lat": ["lat", "latitude", "Latitude"],
    "lng": ["lng", "longitude", "Longitude"],
    "soc": ["soc", "SOC"],
    "odometer_km": ["odometer_km", "odometer"],
    "speed": ["speed", "Speed"],
    "current": ["current"],
    "battery_voltage": ["battery_voltage"],
    "temp_max": ["temp_max"],
    "soh": ["soh"],
    "regen_status": ["regen_status"],
    "charge_plug": ["charge_plug"],
    "ignition_on": ["ignition_on"],
}
BOUNDS = {
    "lat": (-90, 90),
    "lng": (-180, 180),
    "soc": (0, 100),
    "soh": (0, 100),
    "odometer_km": (0, 1e9),
    "speed": (0, 250),
    "current": (-150, 150),
    "battery_voltage": (0, 1500),
    "temp_max": (-50, 150),
}


def normalize(raw, mapping):
    external = (
        raw.get(mapping.get("asset_id", "asset_id"))
        or raw.get("RegNo")
        or raw.get("VehicleId")
    )
    if not external or len(str(external)) > 128:
        raise ValueError("Missing/invalid source asset identity")
    stamp = (
        raw.get(mapping.get("event_at", "event_at"))
        or raw.get("eventTime")
        or raw.get("DateTimeOfLog")
    )
    at = utc_time(stamp)
    values, issues = {}, []
    for key, aliases in ALIASES.items():
        keys = (
            [mapping[key]]
            if key in mapping and isinstance(mapping[key], str)
            else aliases
        )
        v = next((raw[k] for k in keys if k in raw), None)
        if v is None:
            continue
        try:
            if key in {"regen_status", "charge_plug", "ignition_on"}:
                if v not in (True, False, 0, 1, "true", "false", "0", "1"):
                    raise ValueError("boolean required")
                values[key] = v in (True, 1, "true", "1")
            else:
                if isinstance(v, bool):
                    raise ValueError("number required")
                v = float(v)
                if key == "odometer_km" and mapping.get("odometer_unit") == "miles":
                    v *= 1.609344
                low, high = BOUNDS[key]
                if not math.isfinite(v) or not low <= v <= high:
                    raise ValueError("outside accepted range")
                values[key] = v
        except (TypeError, ValueError):
            issues.append(f"{key}: invalid observation")
    if not values:
        raise ValueError("No usable observations")
    return str(external), at, values, issues


def import_records(db, scope, source, records, mapping, *, preview=False):
    if not scope.is_admin:
        raise HTTPException(403, "Admin import required")
    if not source or len(source) > 80 or not 1 <= len(records) <= 500:
        raise HTTPException(422, "Source and 1–500 records required")
    mapping_keys = set(ALIASES) | {
        "asset_id",
        "event_at",
        "version",
        "odometer_unit",
        "max_gap_seconds",
        "max_speed_kmph",
    }
    if set(mapping) - mapping_keys:
        raise HTTPException(422, "Unknown/reserved source mapping keys")
    for key in set(ALIASES) | {"asset_id", "event_at", "version"}:
        if key in mapping and (
            not isinstance(mapping[key], str) or not 1 <= len(mapping[key]) <= 128
        ):
            raise HTTPException(
                422, "Field mapping names/version must be nonempty strings"
            )
    if mapping.get("odometer_unit", "km") not in {"km", "miles"}:
        raise HTTPException(422, "Odometer unit must be km or miles")
    for key, default in [("max_gap_seconds", 600), ("max_speed_kmph", 120)]:
        value = mapping.get(key, default)
        if (
            isinstance(value, bool)
            or not isinstance(value, (float, int))
            or value <= 0
            or value > 86400
        ):
            raise HTTPException(422, f"Invalid {key}")
    if any(
        "partner_id" in r or ("data_tag" in r and r["data_tag"] != "finance")
        for r in records
    ):
        raise HTTPException(
            422, "Ownership/tag fields must not be supplied in source records"
        )
    previous_source = (
        db.query(FinanceAsset)
        .filter_by(partner_id=scope.partner_id, source=source)
        .order_by(FinanceAsset.created_at.desc())
        .first()
    )
    if previous_source:
        mapping = {
            **{k: v for k, v in previous_source.mapping.items() if k in mapping_keys},
            **mapping,
        }
    summary = {
        "accepted": 0,
        "quarantined": 0,
        "duplicates": 0,
        "revisions": 0,
        "available_fields": [],
        "issues": [],
    }
    batch = None
    if not preview:
        batch = FinanceIngestBatch(
            partner_id=scope.partner_id,
            source=source,
            payload_hash=digest(records),
            imported_by=scope.user_id,
            mapping_version=str(mapping.get("version", "v1")),
        )
        db.add(batch)
        db.flush()
    fields = set()
    for i, raw in enumerate(records):
        try:
            external, at, values, issues = normalize(raw, mapping)
        except (ValueError, TypeError) as exc:
            summary["quarantined"] += 1
            summary["issues"].append({"row": i, "reason": str(exc)})
            continue
        fields.update(values)
        if preview:
            summary["accepted"] += 1
            continue
        # Lock the namespace while resolving/creating assets, and serialize source revisions.
        from app.models.finance import FinancePartner

        partner = (
            db.query(FinancePartner)
            .filter_by(id=scope.partner_id)
            .with_for_update()
            .populate_existing()
            .one()
        )
        if not partner.is_active:
            raise HTTPException(403, "Finance partner inactive")
        asset = (
            db.query(FinanceAsset)
            .filter_by(
                partner_id=scope.partner_id, source=source, external_asset_id=external
            )
            .first()
        )
        if not asset:
            asset = FinanceAsset(
                partner_id=scope.partner_id,
                source=source,
                external_asset_id=external,
                label=external,
                mapping=mapping,
            )
            db.add(asset)
            db.flush()
        elif mapping:
            asset.mapping = {**asset.mapping, **mapping}
        key = str(raw.get("event_id") or at.isoformat())
        if len(key) > 160:
            raise HTTPException(422, "Source event ID too long")
        raw_hash = digest(raw)
        effective_mapping = {
            k: v for k, v in asset.mapping.items() if k in mapping_keys
        }
        # Keep source rows immutable while recording normalization changes as revisions.
        same_raw = (
            db.query(FinanceTelemetryEvent)
            .filter_by(
                partner_id=scope.partner_id, asset_id=asset.id, raw_hash=raw_hash
            )
            .order_by(FinanceTelemetryEvent.revision.desc())
            .first()
        )
        if same_raw:
            key = same_raw.event_key
        h = digest({"raw": raw, "mapping": effective_mapping})
        old = (
            db.query(FinanceTelemetryEvent)
            .filter_by(partner_id=scope.partner_id, asset_id=asset.id, event_key=key)
            .all()
        )
        if any(r.payload_hash == h for r in old):
            summary["duplicates"] += 1
            continue
        rev = max([r.revision for r in old], default=0) + 1
        db.add(
            FinanceTelemetryEvent(
                partner_id=scope.partner_id,
                asset_id=asset.id,
                batch_id=batch.id,
                event_key=key,
                payload_hash=h,
                raw_hash=raw_hash,
                mapping_snapshot=effective_mapping,
                revision=rev,
                event_at=at,
                values=values,
                issues=issues,
                raw_payload=raw,
            )
        )
        summary["accepted"] += 1
        summary["revisions"] += bool(old)
        db.query(FinanceAssessment).filter_by(
            partner_id=scope.partner_id, asset_id=asset.id
        ).update({"superseded": True})
        db.flush()
    summary["available_fields"] = sorted(fields)
    if batch:
        # Quarantined raw records stay admin-only inside the batch, never in read API DTOs.
        batch.summary = {
            **summary,
            "quarantine_raw": [records[x["row"]] for x in summary["issues"]],
        }
        db.flush()
    return {**summary, "batch_id": batch.id if batch else None, "data_tag": "finance"}
