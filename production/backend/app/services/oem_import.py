"""Offline, tenant-bound OEM evidence archive. Never writes operational telemetry.

Raw files remain immutable outside Git. Delivery identities reference their hash and
row ordinal; independent signal versions live in a resumable SQLite evidence file.
Only authorised aggregate projections are published to the application database.
"""

import csv
import hashlib
import json
import math
import re
import sqlite3
import zipfile
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from xml.etree import ElementTree as ET

MAPPING_VERSION = "oem-source-v1"

# (source value, source time, canonical unit, conversion, qualified semantics)
COMMON = {
    "lat": ("latitude", None, "deg", 1, True),
    "lng": ("longitude", None, "deg", 1, True),
    "odometer_km": ("odometer", None, "km", 1, True),
    "speed": ("speed", None, "km/h", 1, True),
}
ADAPTERS = {
    "bajaj": {
        "soc": ("ESS_BMS_Soc_Est_perc_signal", "ESS_BMS_Soc_Est_perc_timestamp", "%", 1, True),
        "soh": ("ESS_BMS_Sohc_Est_perc_signal", "ESS_BMS_Sohc_Est_perc_timestamp", "%", 1, True),
        "temp_max": ("ESS_BMS_Temperature_Act_degC_signal", "ESS_BMS_Temperature_Act_degC_timestamp", "degC", 1, True),
        "cycles": ("ESS_BMS_ChgCycle_Act_count_signal", "ESS_BMS_ChgCycle_Act_count_timestamp", "count", 1, True),
        "odometer_km": ("HMI_ICL_ODO_Act_m_signal", "HMI_ICL_ODO_Act_m_timestamp", "km", .001, True),
        "reported_wh_km": ("ETS_VCU_DriveEff_Est_Whpkm_signal", "ETS_VCU_DriveEff_Est_Whpkm_timestamp", "Wh/km", 1, True),
        "charge_counter_kwh": ("EVC_CHG_InputEnergyCount_Act_kWh_signal", "EVC_CHG_InputEnergyCount_Act_kWh_timestamp", "kWh", 1, False),
    },
    "euler": {
        "soc": ("battery_soc", None, "%", 1, True),
        "soh": ("battery_soh", None, "%", 1, True),
        "temp_max": ("battery_temperature", None, "degC", 1, True),
        "current": ("battery_current", None, "A", 1, False),
        "battery_voltage": ("battery_voltage", None, "V", 1, True),
        "mode": ("vehicle_mode", None, "source code", 1, False),
    },
    "jsa": {
        "soc": ("state_of_charge", None, "%", 1, True),
        "temp_max": ("batt_temp", None, "degC", 1, True),
        "current": ("batt_current", None, "A", 1, False),
        "battery_voltage": ("battery_voltage", None, "V", 1, True),
        "ignition_on": ("key_on_signal", None, "boolean", 1, True),
        "regen_status": ("regen_flag", None, "boolean", 1, True),
    },
    "mahindra": {
        "soc": ("soc", None, "%", 1, True),
        "temp_max": ("battery_temp", None, "degC", 1, True),
        "energy_kwh": ("kwh", None, "kWh", 1, False),
        "mode": ("state", None, "source state", 1, False),
    },
    "montra": {
        "soc": ("soc", None, "%", 1, True),
        "temp_max": ("battery_temperature", None, "degC", 1, True),
        "current": ("battery_current", None, "A", 1, False),
        "battery_voltage": ("battery_voltage", None, "V", 1, True),
        "ignition_on": ("ignition_status", None, "boolean", 1, True),
        "mode": ("vehicle_status", None, "source state", 1, False),
    },
    "piaggio": {
        "soc": ("soc", None, "%", 1, True),
        "temp_max": ("battery_temperature", None, "degC", 1, True),
        "current": ("battery_discharge_current", None, "A", 1, False),
        "battery_voltage": ("battery_voltage", None, "V", 1, True),
        "ignition_on": ("key_on", None, "boolean", 1, True),
        "charge_plug": ("battery_charging", None, "boolean", 1, True),
    },
}
EVENT_CLOCK = {"euler": "vehicle_last_updated_at", "jsa": "device_date",
               "montra": "event_utc_time", "piaggio": "can_timestamp"}
LOCATION_CLOCK = {"bajaj": "lastLocationUpdated", "euler": "location_last_updated_at",
                  "piaggio": "gps_timestamp"}
BOUNDS = {"soc": (0, 100), "soh": (0, 100), "lat": (-90, 90),
          "lng": (-180, 180), "speed": (0, 250), "odometer_km": (0, 1e9),
          "temp_max": (-50, 150), "battery_voltage": (0, 1500), "cycles": (0, 1e7)}


def clean(value):
    if isinstance(value, dict):
        return {str(k): clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [clean(v) for v in value]
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, float) and not math.isfinite(value):
        return {"nonfinite": repr(value)}
    return value


def encoded(value):
    return json.dumps(clean(value), sort_keys=True, separators=(",", ":"), allow_nan=False)


def fingerprint(value):
    return hashlib.sha256(encoded(value).encode()).hexdigest()


def stamp(value):
    if value is None or value == "":
        return None
    try:
        at = value if isinstance(value, datetime) else datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if at.tzinfo is None:
            return None
        # Preserve the source precision (including pandas/Arrow nanoseconds) in identity.
        at = at.astimezone(timezone.utc)
        fraction = re.search(r"\.(\d+)", value) if isinstance(value, str) else None
        nanos = int((fraction[1] + "000000000")[6:9]) if fraction else getattr(at, "nanosecond", 0)
        return at.strftime("%Y-%m-%dT%H:%M:%S") + f".{at.microsecond:06d}{nanos:03d}+00:00"
    except (ValueError, TypeError, OverflowError):
        return None


def normalize_snapshot(oem, row):
    if oem not in ADAPTERS:
        raise ValueError("An explicit versioned source adapter is required")
    result = {}
    for key, (column, clock, unit, factor, qualified) in {**COMMON, **ADAPTERS[oem]}.items():
        if column not in row:
            continue
        if clock is None:
            clock = LOCATION_CLOCK.get(oem, EVENT_CLOCK.get(oem, "recorded_at")) if key in {"lat", "lng"} else EVENT_CLOCK.get(oem, "recorded_at")
        # A missing dedicated clock cannot be replaced with receipt/ingestion time.
        at = stamp(row.get(clock))
        raw = row[column]
        value, reason = None, None
        if raw is None or (isinstance(raw, str) and not raw.strip()):
            reason = "empty"
        elif not qualified:
            reason = "unknown_semantics"
        elif unit == "boolean":
            if raw in (True, False, 0, 1):
                value = bool(raw)
            else:
                reason = "invalid_value"
        else:
            try:
                if isinstance(raw, bool):
                    raise ValueError()
                value = float(raw) * factor
                low, high = BOUNDS.get(key, (-1e12, 1e12))
                if not math.isfinite(value) or not low <= value <= high:
                    raise ValueError()
            except (TypeError, ValueError, OverflowError):
                value, reason = None, "invalid_value"
        if at is None:
            value, reason = None, "missing_source_clock"
        result[key] = dict(at=at, value=value, raw_value=clean(raw), unit=unit,
                           raw_unit="m" if factor == .001 else unit,
                           source_column=column, source_clock=clock,
                           timestamp_basis="signal" if clock != "recorded_at" else "packet_event",
                           reason=reason, mapping_version=MAPPING_VERSION)
    return result


class HistoryArchive:
    def __init__(self, path, tenant, dataset):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.path)
        # Rebuildable evidence cache: bounded page cache avoids random-index I/O per signal.
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=NORMAL")
        self.db.execute("PRAGMA cache_size=-65536")
        self.db.executescript("""
          CREATE TABLE IF NOT EXISTS identity(tenant TEXT NOT NULL, dataset TEXT NOT NULL);
          CREATE TABLE IF NOT EXISTS deliveries(
            id TEXT PRIMARY KEY, file_hash TEXT NOT NULL, ordinal INTEGER NOT NULL,
            asset TEXT NOT NULL, oem TEXT NOT NULL, event_at TEXT, received_at TEXT,
            snapshot_hash TEXT NOT NULL, invalid_clock INTEGER NOT NULL);
          CREATE INDEX IF NOT EXISTS deliveries_snapshot ON deliveries(snapshot_hash);
          CREATE TABLE IF NOT EXISTS signals(
            observation_key TEXT NOT NULL, version_hash TEXT NOT NULL, asset TEXT NOT NULL,
            field TEXT NOT NULL, observed_at TEXT NOT NULL, received_at TEXT,
            payload TEXT NOT NULL, first_delivery TEXT NOT NULL,
            PRIMARY KEY(observation_key,version_hash));
          CREATE INDEX IF NOT EXISTS signals_window ON signals(asset,observed_at,field);
          CREATE TABLE IF NOT EXISTS manifest(key TEXT PRIMARY KEY,payload TEXT NOT NULL);
        """)
        identity = self.db.execute("SELECT tenant,dataset FROM identity").fetchone()
        if identity is None:
            self.db.execute("INSERT INTO identity VALUES (?,?)", (tenant, dataset))
            self.db.commit()
        elif identity != (tenant, dataset):
            self.db.close()
            raise ValueError("Archive identity does not match tenant/dataset")
        if self.db.execute("SELECT payload FROM manifest WHERE key='signal_index'").fetchone() is None and not self.db.execute("SELECT 1 FROM deliveries LIMIT 1").fetchone():
            self.db.execute("INSERT INTO manifest VALUES ('signal_index','earliest-packet-v2')");self.db.commit()
        self.tenant, self.dataset = tenant, dataset
        contract=encoded(dict(version=MAPPING_VERSION,common=COMMON,adapters=ADAPTERS,event_clocks=EVENT_CLOCK,location_clocks=LOCATION_CLOCK,bounds=BOUNDS))
        prior=self.db.execute("SELECT payload FROM manifest WHERE key='mapping_contract'").fetchone()
        if prior and prior[0]!=contract:
            self.db.close()
            raise ValueError("Mapping contract changed; use a new versioned archive")
        if not prior:
            self.db.execute("INSERT INTO manifest VALUES ('mapping_contract',?)",(contract,));self.db.commit()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        if args[0] is None:
            self.db.commit()
        else:
            self.db.rollback()
        self.db.close()

    def close(self):
        self.db.commit()
        self.db.close()

    def add(self, oem, file_hash, ordinal, row, *, reconcile=False):
        asset = str(row.get("ckvid") or "")
        if not asset or len(asset) > 128:
            raise ValueError("A masked source asset identity is required")
        delivery = fingerprint([self.tenant, self.dataset, file_hash, ordinal])
        if not reconcile and self.db.execute("SELECT 1 FROM deliveries WHERE id=?", (delivery,)).fetchone():
            return "duplicate_delivery"
        snapshot = fingerprint({k: v for k, v in row.items() if k != "ingested_at"})
        received = stamp(row.get("ingested_at"))
        at = stamp(row.get("recorded_at"))
        signals = normalize_snapshot(oem, row)
        invalid_clock = not any(s["at"] for s in signals.values())
        duplicate = self.db.execute("SELECT 1 FROM deliveries WHERE snapshot_hash=? LIMIT 1", (snapshot,)).fetchone()
        inserted = self.db.execute("INSERT OR IGNORE INTO deliveries VALUES (?,?,?,?,?,?,?,?,?)",
                                   (delivery, file_hash, ordinal, asset, oem, at, received, snapshot, int(invalid_clock)))
        if not inserted.rowcount and not reconcile:
            return "duplicate_delivery"
        for field, signal in signals.items():
            if not signal["at"]:
                continue
            key = fingerprint([self.tenant, self.dataset, oem, asset, field, signal["at"]])
            version = fingerprint([key, signal["raw_value"], signal["unit"], signal["reason"]])
            self.db.execute("""INSERT INTO signals(observation_key,version_hash,asset,field,observed_at,received_at,payload,first_delivery)
                VALUES (?,?,?,?,?,?,?,?) ON CONFLICT(observation_key,version_hash) DO UPDATE SET
                first_delivery=CASE WHEN coalesce((SELECT event_at FROM deliveries WHERE id=excluded.first_delivery),excluded.observed_at)<coalesce((SELECT event_at FROM deliveries WHERE id=signals.first_delivery),signals.observed_at)
                  OR (coalesce((SELECT event_at FROM deliveries WHERE id=excluded.first_delivery),excluded.observed_at)=coalesce((SELECT event_at FROM deliveries WHERE id=signals.first_delivery),signals.observed_at) AND excluded.first_delivery<signals.first_delivery) THEN excluded.first_delivery ELSE signals.first_delivery END,
                received_at=CASE WHEN signals.received_at IS NULL THEN excluded.received_at WHEN excluded.received_at IS NULL THEN signals.received_at ELSE min(signals.received_at,excluded.received_at) END""",
                (key,version,asset,field,signal["at"],received,encoded(signal),delivery))
        return "redelivery" if duplicate else "accepted"

    def observations(self, asset, as_of, *, start=None, knowledge_cutoff=None):
        cutoff = stamp(as_of)
        if cutoff is None:
            raise ValueError("An offset-aware as-of is required")
        if knowledge_cutoff and self.db.execute("SELECT 1 FROM manifest WHERE key='sources'").fetchone():
            raise ValueError("Exact historical ingestion timing is not verified for provider exports")
        # Fixed-width UTC keys compare exactly without SQLite's sub-ms truncation.
        rows = self.db.execute("SELECT s.field,s.observed_at,s.received_at,s.payload,s.first_delivery FROM signals s JOIN deliveries d ON d.id=s.first_delivery WHERE s.asset=? AND s.observed_at<=? AND s.observed_at>=? AND max(s.observed_at,coalesce(d.event_at,s.observed_at))<=? ORDER BY s.observed_at,s.field,s.version_hash", (asset, cutoff, stamp(start) if start else "", cutoff))
        grouped = defaultdict(list)
        for field, at, received, payload, delivery in rows:
            if start and at < stamp(start):
                continue
            if knowledge_cutoff and (not received or received > stamp(knowledge_cutoff)):
                continue
            grouped[(field, at)].append({**json.loads(payload), "source_reference": delivery})
        result = defaultdict(list)
        for (field, at), versions in grouped.items():
            measurements = [s for s in versions if s["reason"] != "empty"]
            if len(measurements) > 1:
                signal = {**measurements[0], "value": None, "reason": "conflicting_same_signal_time", "conflict_count": len(measurements)}
            else:
                signal = (measurements or versions)[0]
            result[field].append(signal)
        return dict(result)

    def versions(self,asset,as_of):
        cutoff=stamp(as_of)
        if cutoff is None:raise ValueError("An offset-aware as-of is required")
        rows=self.db.execute("""SELECT s.observation_key,s.field,s.observed_at,s.payload,s.first_delivery,
          max(s.observed_at,coalesce(d.event_at,s.observed_at)) available_at,d.file_hash,d.ordinal
          FROM signals s JOIN deliveries d ON d.id=s.first_delivery
          WHERE s.asset=? AND s.observed_at<=? AND max(s.observed_at,coalesce(d.event_at,s.observed_at))<=?
          ORDER BY available_at,s.observation_key,s.version_hash""",(asset,cutoff,cutoff))
        for key,field,observed,payload,reference,available,file_hash,ordinal in rows:
            yield {**json.loads(payload),"observation_key":key,"field":field,"source_reference":reference,"available_at":available,"source_file_hash":file_hash,"source_row_ordinal":ordinal}

    def receipt(self):
        total, snapshots, invalid = self.db.execute("SELECT count(*),count(DISTINCT snapshot_hash),coalesce(sum(invalid_clock),0) FROM deliveries").fetchone()
        valid_unique = self.db.execute("SELECT count(DISTINCT snapshot_hash) FROM deliveries WHERE invalid_clock=0").fetchone()[0]
        return dict(tenant=self.tenant, dataset_version=self.dataset,
                    mapping_version=MAPPING_VERSION, raw_rows=total,
                    unique_snapshots=snapshots, duplicate_snapshots=total-snapshots,
                    invalid_clock_rows=invalid,
                    raw_delivery_accounting=dict(valid_clock_unique_snapshots=valid_unique, valid_clock_redeliveries=total-invalid-valid_unique, invalid_clock_rows=invalid),
                    signal_versions=self.db.execute("SELECT count(*) FROM signals").fetchone()[0],
                    raw_reference_basis="file SHA-256 and zero-based Parquet row ordinal",
                    playback_basis="event-time historical playback; knowledge timing not verified")


def read_xlsx(path):
    ns = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    with zipfile.ZipFile(path) as archive:
        strings = []
        if "xl/sharedStrings.xml" in archive.namelist():
            root = ET.fromstring(archive.read("xl/sharedStrings.xml"))
            strings = ["".join(x.itertext()) for x in root.findall("s:si", ns)]
        sheets = [name for name in archive.namelist() if name.startswith("xl/worksheets/sheet") and name.endswith(".xml")]
        root = None
        for name in sheets:
            candidate = ET.fromstring(archive.read(name))
            first = candidate.find(".//s:row", ns)
            if first is not None:
                texts = []
                for cell in first.findall("s:c", ns):
                    v = cell.find("s:v", ns)
                    text = v.text if v is not None else "".join(cell.itertext())
                    texts.append(strings[int(text)] if cell.attrib.get("t") == "s" else text)
                if "ckvid" in [str(t).strip().lower() for t in texts]:
                    root = candidate
                    break
        if root is None:
            raise ValueError("Workbook has no vehicle index sheet with ckvid header")
        rows = []
        for row in root.findall(".//s:row", ns):
            values = {}
            for cell in row.findall("s:c", ns):
                ref = "".join(c for c in cell.attrib["r"] if c.isalpha())
                value = cell.find("s:v", ns)
                text = value.text if value is not None else "".join(cell.itertext())
                values[ref] = strings[int(text)] if cell.attrib.get("t") == "s" else text
            rows.append(values)
        if not rows:
            return []
        headers = rows[0]
        return [{headers[k].strip().lower().replace(" ", "_"): v for k, v in r.items() if k in headers} for r in rows[1:]]


def read_index_claims(csv_path, xlsx_path=None):
    with open(csv_path, encoding="utf-8-sig", newline="") as handle:
        records = list(csv.DictReader(handle))
    claims = {r["ckvid"]: {"csv": r, "xlsx": None, "conflicts": []} for r in records}
    if xlsx_path:
        for row in read_xlsx(xlsx_path):
            vid = row.get("ckvid") or row.get("vehicle_id")
            if vid not in claims:
                continue
            claim = claims[vid]
            claim["xlsx"] = row
            for field in ("oem", "vehicle_class", "profile", "loan_type", "region", "variant"):
                if field in row and str(row[field]).strip().casefold() != str(claim["csv"].get(field, "")).strip().casefold():
                    claim["conflicts"].append(field)
    return claims
