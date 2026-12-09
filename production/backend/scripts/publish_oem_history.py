"""Publish approved history projections into a LOCAL isolated showcase SQLite DB.

This deliberately accepts a filesystem path, never a production database URL.
The canonical archive and original files remain outside the serving database.
"""
import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from app.database import Base
from app import models
from app.models.finance import FinancePartner, FinanceAsset, FinanceDailyMetric, FinanceIngestBatch
from app.services.oem_import import HistoryArchive
from app.services.oem_analytics import VERSION
from app.services.oem_projection import snapshots
from app.services.finance_quality import VERSION as QUALITY_VERSION
from app.services.finance_ingest import digest


# Source-unit qualification is separate from generic anomaly detection.
SOURCE_QUALIFICATION={"piaggio":{"odometer_km":"unit_unconfirmed"}}


def publish(archive_path, database_path, tenant, dataset, *, timezone_name="Asia/Kolkata"):
    target = Path(database_path).resolve()
    if target.suffix not in {".sqlite", ".db"} or target == Path(archive_path).resolve():
        raise ValueError("Select a distinct local showcase .sqlite/.db path")
    target.parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine("sqlite:///"+target.as_posix(), hide_parameters=True)
    Base.metadata.create_all(engine)
    with HistoryArchive(archive_path, tenant, dataset) as archive, Session(engine,expire_on_commit=False) as db:
        receipt = archive.db.execute("SELECT payload FROM manifest WHERE key='receipt'").fetchone()
        sources = archive.db.execute("SELECT payload FROM manifest WHERE key='sources'").fetchone()
        if not receipt or not json.loads(receipt[0]).get("complete"):
            raise ValueError("Finish and reconcile staging before publishing")
        index=archive.db.execute("SELECT payload FROM manifest WHERE key='signal_index'").fetchone()
        if not index or index[0]!="earliest-packet-v2":raise ValueError("Reconcile the earliest packet signal index before publishing")
        source = json.loads(sources[0])
        partner = db.get(FinancePartner, tenant)
        if partner is None:
            partner = FinancePartner(id=tenant, name="Trickee OEM showcase · isolated demo", timezone=timezone_name)
            db.add(partner); db.flush()
        elif partner.name != "Trickee OEM showcase · isolated demo":
            raise ValueError("Target tenant is not the dedicated showcase")
        projection_version = "oem-v1:"+digest([dataset, source, VERSION, QUALITY_VERSION,"earliest-packet-v2",SOURCE_QUALIFICATION])[:24]
        tz = ZoneInfo(partner.timezone)
        # One archive cutoff for every asset; date windows do not change knowledge.
        first = min(datetime.fromisoformat(c["csv"]["first_record"]).astimezone(tz).date() for c in source["claims"].values())
        last = max(datetime.fromisoformat(c["csv"]["last_record"]).astimezone(tz).date() for c in source["claims"].values())
        final_cutoff = datetime.combine(last+timedelta(days=1), datetime.min.time(), tz).astimezone(timezone.utc)
        counts = []
        for vid, claim in source["claims"].items():
            profile = claim["csv"]
            asset = db.query(FinanceAsset).filter_by(partner_id=tenant, source="provider-oem-history", external_asset_id=vid).first()
            if asset is None:
                asset = FinanceAsset(partner_id=tenant, source="provider-oem-history", external_asset_id=vid, label=vid)
                db.add(asset); db.flush()
            simulation=asset.mapping.get("oem_history",{}).get("simulated_driver_id")
            start = datetime.fromisoformat(profile["first_record"]).astimezone(tz).date()
            end = datetime.fromisoformat(profile["last_record"]).astimezone(tz).date()
            # Profile conflicts stay unresolved rather than inheriting CSV precedence.
            effective = {key: profile.get(key) if key not in claim["conflicts"] else None for key in ("oem", "variant", "vehicle_class", "region")}
            days, revisions = set(), 0
            fields = {r[0] for r in archive.db.execute("SELECT DISTINCT field FROM signals WHERE asset=?", (vid,))}
            db.commit()
            projected=list(snapshots(archive.versions(vid, final_cutoff.isoformat()), first, last, partner.timezone, dataset, available_fields=fields,withheld_fields=SOURCE_QUALIFICATION.get(profile["oem"])))
            # Compute outside the serving transaction; API audits must not wait for history.
            db.refresh(asset)
            simulation=asset.mapping.get("oem_history",{}).get("simulated_driver_id")
            asset.mapping = {**asset.mapping, "oem_profile": {**effective, "conflicts": claim["conflicts"], "claims": claim, "provenance": "provider index claims"},
                "oem_history": dict(dataset_version=dataset, projection_version=projection_version,
                    start_date=start.isoformat(), end_date=end.isoformat(), as_of=final_cutoff.isoformat(), source_mapping_version="oem-source-v1",
                    playback_basis="event-time historical playback at reporting-day close",**({"simulated_driver_id":simulation} if simulation else {}))}
            for local_day,cutoff,identity,payload in projected:
                version = projection_version+":"+cutoff.strftime("%Y%m%d")
                existing = db.query(FinanceDailyMetric).filter_by(partner_id=tenant, asset_id=asset.id, local_date=local_day, version=version).first()
                if existing is None:
                    db.add(FinanceDailyMetric(partner_id=tenant, asset_id=asset.id, local_date=local_day, version=version, input_hash=identity, payload=payload))
                elif existing.input_hash != identity:
                    raise ValueError("Changed calculation requires a new projection version")
                days.add(local_day); revisions += 1
            counts.append(dict(asset=vid, days=len(days), revisions=revisions, conflicts=claim["conflicts"]))
            db.commit()
            print(json.dumps(counts[-1]), flush=True)
        batch = FinanceIngestBatch(partner_id=tenant, source="provider-oem-history", mapping_version="oem-source-v1", payload_hash=digest([source, projection_version]), summary={"receipt": json.loads(receipt[0]), "projection_version": projection_version, "counting_basis": "Immutable raw deliveries and distinct signal versions; daily analytical snapshots are not trips"})
        if not db.query(FinanceIngestBatch).filter_by(partner_id=tenant, payload_hash=batch.payload_hash).first():
            db.add(batch)
        db.commit()
    engine.dispose()
    return dict(tenant=tenant, dataset=dataset, projection_version=projection_version, assets=counts, database_basis="local SQLite showcase; PostgreSQL role/migration qualification separate")


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive",required=True); p.add_argument("--database",required=True)
    p.add_argument("--tenant",required=True); p.add_argument("--dataset",required=True)
    args=p.parse_args()
    result=publish(args.archive,args.database,args.tenant,args.dataset)
    Path(args.database+".publish.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    print(json.dumps({"published_assets":len(result["assets"]),"projection_version":result["projection_version"]}))
