"""Reuse immutable receipt projections after fresh, scoped metadata selection."""
import gzip
import hashlib
import json
from functools import lru_cache
from types import SimpleNamespace
from redis import Redis
from redis.exceptions import RedisError
from app.config import get_settings
from app.models.finance import FinanceRideEarnings as Earnings
from app.services.finance_receipt_reads import summary_receipts, fleet_receipts


@lru_cache(maxsize=4)
def _client(url):
    return Redis.from_url(url, socket_connect_timeout=.35, socket_timeout=1)


def receipt_rows(db, query, *, fleet=False, include_activity=False, window_start=None, include_charging=True, include_history=False):
    def project(selected):
        return (fleet_receipts(db,selected,include_activity=include_activity,window_start=window_start,include_history=include_history) if fleet else summary_receipts(db,selected,include_charging=include_charging)).yield_per(512)
    url=get_settings().redis_url
    if include_activity or db.get_bind().dialect.name!='postgresql' or not url:
        return project(query)
    # Authorization and latest-revision selection remain database reads. Payout,
    # status and currency are always fresh; only hash-bound receipt JSON is cached.
    rows=[dict(r._mapping) for r in query.with_entities(*[c for c in Earnings.__table__.c if c.name!='raw_payload']).all()]
    if not rows:return []
    keys={}
    for row in rows:
        if row['source']!='dealer-demo-v1' or row['evidence_level']!='demo_scenario':continue
        variant=('fleet-plan' if window_start and row['completed_at']<window_start else 'fleet-stops-waits-v3') if fleet else 'summary-charge' if include_charging else 'summary'
        if fleet and include_history:variant += '-history-v1'
        identity=[row['partner_id'],row['asset_id'],row['id'],row['payload_hash'],variant]
        keys[row['id']]='finance:receipt-read:v1:'+hashlib.sha256(json.dumps(identity).encode()).hexdigest()
    try:
        client=_client(url);values=client.mget(list(keys.values())) if keys else []
    except (RedisError,ValueError,OSError):return project(query)
    payloads={}
    for identity,encoded in zip(keys,values):
        if not encoded:continue
        try:
            value=json.loads(gzip.decompress(encoded))
            if isinstance(value,dict) and isinstance(value.get('breakdown'),dict):payloads[identity]=value
        except (ValueError,OSError,EOFError):pass
    missing=[r['id'] for r in rows if r['id'] not in payloads]
    if missing:
        for row in project(query.filter(Earnings.id.in_(missing))):payloads[row.id]=row.raw_payload
        try:
            pipe=client.pipeline(transaction=False)
            for identity in missing:
                if identity in keys and identity in payloads:
                    pipe.set(keys[identity],gzip.compress(json.dumps(payloads[identity],allow_nan=False,separators=(',',':')).encode(),compresslevel=1),ex=3600)
            pipe.execute()
        except (RedisError,ValueError,OSError):pass
    return [SimpleNamespace(**row,raw_payload=payloads[row['id']]) for row in rows]
