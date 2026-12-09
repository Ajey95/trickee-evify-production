"""Qualify earliest packet references using immutable, sorted provider exports.

This shortcut is valid only after every asset's original packet order is proven
monotonic. Unsorted files must use the full --reconcile-signals import instead.
"""
import argparse,json,sys,time
from collections import Counter
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.services.oem_import import HistoryArchive,stamp,encoded
from scripts.import_oem_history import file_hash


def verify_packets(rows,previous,counts):
    for row in rows:
        asset=str(row["ckvid"]);instant=stamp(row["recorded_at"])
        if instant is None or (asset in previous and instant<previous[asset]):
            raise ValueError("Packet order is unqualified; use full signal reconciliation")
        previous[asset]=instant;counts[asset]+=1


def qualify(input_dir,archive_path,tenant,dataset):
    import pyarrow.parquet as pq
    started=time.monotonic();proof=[]
    with HistoryArchive(archive_path,tenant,dataset) as archive:
        source=json.loads(archive.db.execute("SELECT payload FROM manifest WHERE key='sources'").fetchone()[0])
        for entry in source["files"]:
            path=Path(input_dir)/entry["name"]
            if file_hash(path)!=entry["sha256"]:raise ValueError("Immutable source hash changed")
            previous,counts={},Counter()
            for batch in pq.ParquetFile(path).iter_batches(batch_size=10000,columns=["ckvid","recorded_at"]):
                verify_packets(batch.to_pylist(),previous,counts)
            expected={vid:int(c["csv"]["rows"]) for vid,c in source["claims"].items() if c["csv"]["oem"]==path.stem}
            if dict(counts)!=expected or sum(counts.values())!=entry["rows"]:raise ValueError("Source/index row counts differ")
            proof.append(dict(file=entry["name"],sha256=entry["sha256"],rows=entry["rows"],assets=len(counts),packet_order="monotonic per asset"))
            print(json.dumps(proof[-1]),flush=True)
        bad=archive.db.execute("SELECT 1 FROM signals s LEFT JOIN deliveries d ON d.id=s.first_delivery WHERE d.id IS NULL OR d.asset<>s.asset LIMIT 1").fetchone()
        if bad:raise ValueError("A canonical reference is missing or misattributed")
        archive.db.execute("INSERT OR REPLACE INTO manifest VALUES ('signal_index','earliest-packet-v2')")
        receipt=dict(files=proof,raw_rows=sum(p["rows"] for p in proof),availability_basis="maximum of own signal time and earliest export packet time",knowledge_basis="Historical ingestion timing unverified; no knowledge-time claim",elapsed_seconds=round(time.monotonic()-started,2))
        archive.db.execute("INSERT OR REPLACE INTO manifest VALUES ('packet_order_qualification',?)",(encoded(receipt),))
    Path(str(archive_path)+".order.json").write_text(json.dumps(receipt,indent=2),encoding="utf-8")
    print(json.dumps({"qualified_rows":receipt["raw_rows"],"elapsed_seconds":receipt["elapsed_seconds"]}))
    return receipt


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("input","archive","tenant","dataset"):p.add_argument("--"+name,required=True)
    args=p.parse_args();qualify(args.input,args.archive,args.tenant,args.dataset)
