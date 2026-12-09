"""Stage immutable provider files into a resumable, tenant-bound evidence archive.

Run with the existing data-review Python containing pyarrow. This command cannot
connect to customer production or create mobile trips. Publishing is separate.
"""
import argparse
import hashlib
import json
import sys
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.services.oem_import import HistoryArchive, read_index_claims, encoded, ADAPTERS


def file_hash(path):
    with open(path, "rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def stage(input_dir, archive_path, tenant, dataset, *, index_xlsx=None, reconcile_signals=False):
    import pyarrow.parquet as pq

    started = time.monotonic()
    root = Path(input_dir).resolve(strict=True)
    claims = read_index_claims(root / "vehicle_index.csv", index_xlsx)
    files, expected = [], {}
    for path in sorted(root.glob("*.parquet")):
        if path.stem not in ADAPTERS:
            raise ValueError(f"Source mapping needed: {path.stem}")
        parquet = pq.ParquetFile(path)
        files.append(dict(name=path.name, sha256=file_hash(path), bytes=path.stat().st_size,
                          rows=parquet.metadata.num_rows, columns=parquet.schema_arrow.names))
        expected[path.stem] = sum(int(c["csv"]["rows"]) for c in claims.values() if c["csv"]["oem"] == path.stem)
        if expected[path.stem] != parquet.metadata.num_rows:
            raise ValueError(f"Index/raw row count mismatch: {path.stem}")
    if not files or {c["csv"]["oem"] for c in claims.values()} != set(expected):
        raise ValueError("Index OEMs do not reconcile to delivered files")
    manifest = dict(files=files, index_sha256=file_hash(root / "vehicle_index.csv"),
                    profile_index_sha256=file_hash(index_xlsx) if index_xlsx else None,
                    claims=claims, evidence_basis="provider_history")
    with HistoryArchive(archive_path, tenant, dataset) as archive:
        index=archive.db.execute("SELECT payload FROM manifest WHERE key='signal_index'").fetchone()
        if (not index or index[0]!="earliest-packet-v2") and archive.db.execute("SELECT 1 FROM deliveries LIMIT 1").fetchone() and not reconcile_signals:
            raise ValueError("Existing signal references require --reconcile-signals before a v2 receipt")
        old = archive.db.execute("SELECT payload FROM manifest WHERE key='sources'").fetchone()
        if old and old[0] != encoded(manifest):
            raise ValueError("Changed source files require a new dataset version/archive")
        archive.db.execute("INSERT OR IGNORE INTO manifest VALUES ('sources',?)", (encoded(manifest),))
        archive.db.commit()
        for entry in files:
            count, ordinal = Counter(), 0
            for batch in pq.ParquetFile(root / entry["name"]).iter_batches(batch_size=1000):
                for row in batch.to_pylist():
                    vid = str(row.get("ckvid", ""))
                    if vid not in claims or claims[vid]["csv"]["oem"] != Path(entry["name"]).stem:
                        raise ValueError("Raw asset/OEM is missing or inconsistent in the index")
                    archive.add(Path(entry["name"]).stem, entry["sha256"], ordinal, row, reconcile=reconcile_signals)
                    count[vid] += 1
                    ordinal += 1
                archive.db.commit()
            for vid, amount in count.items():
                if amount != int(claims[vid]["csv"]["rows"]):
                    raise ValueError(f"Asset row count mismatch: {vid}")
            print(json.dumps(dict(file=entry["name"], rows=ordinal, vehicles=len(count), elapsed_seconds=round(time.monotonic()-started, 2))), flush=True)
        archive.db.execute("INSERT OR REPLACE INTO manifest VALUES ('signal_index','earliest-packet-v2')")
        receipt = {**archive.receipt(), "files": files, "vehicle_count": len(claims),
                   "profile_conflict_count": sum(len(c["conflicts"]) for c in claims.values()),
                   "elapsed_seconds": round(time.monotonic()-started, 2), "complete": True}
        if receipt["raw_rows"] != sum(f["rows"] for f in files):
            raise ValueError("Archive delivery count does not reconcile")
        archive.db.execute("INSERT OR REPLACE INTO manifest VALUES ('receipt',?)", (encoded(receipt),))
    Path(str(archive_path)+".receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    return receipt


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True)
    parser.add_argument("--archive", required=True)
    parser.add_argument("--tenant", required=True)
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--index-xlsx")
    parser.add_argument("--reconcile-signals",action="store_true",help="Rebuild earliest packet references from unchanged registered deliveries")
    args = parser.parse_args()
    receipt = stage(args.input, args.archive, args.tenant, args.dataset, index_xlsx=args.index_xlsx, reconcile_signals=args.reconcile_signals)
    print(json.dumps({k: v for k, v in receipt.items() if k != "files"}), flush=True)
