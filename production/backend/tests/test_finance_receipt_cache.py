from datetime import datetime
from types import SimpleNamespace
import gzip,json
from redis.exceptions import RedisError
import app.services.finance_receipt_cache as cache


class Query:
    def __init__(self,rows):self.rows=rows
    def with_entities(self,*args):return self
    def all(self):return [SimpleNamespace(_mapping=r) for r in self.rows]
    def filter(self,clause):return Query([r for r in self.rows if r['id'] in clause.right.value])


class Store:
    def __init__(self):self.values={};self.requested=[]
    def mget(self,keys):self.requested.extend(keys);return [self.values.get(k) for k in keys]
    def pipeline(self,transaction=False):assert not transaction;return self
    def set(self,key,value,ex):assert ex==3600;self.values[key]=value
    def execute(self):pass


def setup(monkeypatch):
    store=Store();calls=[];payload={'work_km':'0','energy_kwh':None,'breakdown':{'totals':{'payout':'0'}}}
    def project(db,query,**kwargs):
        calls.append([r['id'] for r in query.rows]);return SimpleNamespace(yield_per=lambda size:[SimpleNamespace(**r,raw_payload=payload.copy()) for r in query.rows])
    monkeypatch.setattr(cache,'summary_receipts',project);monkeypatch.setattr(cache,'fleet_receipts',project)
    monkeypatch.setattr(cache,'get_settings',lambda:SimpleNamespace(redis_url='redis://test'))
    monkeypatch.setattr(cache,'_client',lambda url:store)
    db=SimpleNamespace(get_bind=lambda:SimpleNamespace(dialect=SimpleNamespace(name='postgresql')))
    row={'id':'one','partner_id':'company','asset_id':'vehicle','payload_hash':'hash-one','source':'dealer-demo-v1','evidence_level':'demo_scenario','completed_at':datetime(2026,12,2),'status':'completed','payout':'0'}
    return db,row,store,calls


def test_cache_reuses_only_payload_and_keeps_metadata_and_revision_fresh(monkeypatch):
    db,row,store,calls=setup(monkeypatch)
    first=cache.receipt_rows(db,Query([row]));assert first[0].raw_payload['energy_kwh'] is None
    assert first[0].raw_payload['work_km']=='0' and len(calls)==1
    row['status']='cancelled';assert cache.receipt_rows(db,Query([row]))[0].status=='cancelled';assert len(calls)==1
    row['payload_hash']='hash-two';cache.receipt_rows(db,Query([row]));assert len(calls)==2
    assert cache.receipt_rows(db,Query([]))==[]


def test_company_and_projection_scope_do_not_share_receipt_cache_keys(monkeypatch):
    db,row,store,calls=setup(monkeypatch)
    cache.receipt_rows(db,Query([row]));first=store.requested[-1]
    other={**row,'partner_id':'other-company','asset_id':'other-vehicle'}
    cache.receipt_rows(db,Query([other]));assert store.requested[-1]!=first and len(calls)==2
    cache.receipt_rows(db,Query([row]),fleet=True,window_start=datetime(2026,12,3));plan=store.requested[-1]
    cache.receipt_rows(db,Query([row]),fleet=True,window_start=datetime(2026,12,1));assert store.requested[-1]!=plan
    ordinary=store.requested[-1]
    cache.receipt_rows(db,Query([row]),fleet=True,window_start=datetime(2026,12,1),include_history=True)
    assert store.requested[-1] not in {ordinary,plan}


def test_corrupt_or_failed_cache_reads_fall_back_to_source_and_details_bypass(monkeypatch):
    db,row,store,calls=setup(monkeypatch)
    cache.receipt_rows(db,Query([row]));key=store.requested[-1];store.values[key]=b'corrupt'
    assert cache.receipt_rows(db,Query([row]))[0].raw_payload['work_km']=='0' and len(calls)==2
    def unavailable(keys):raise RedisError('offline')
    monkeypatch.setattr(store,'mget',unavailable)
    fallback=cache.receipt_rows(db,Query([row]));assert fallback[0].raw_payload['energy_kwh'] is None
    before=len(store.requested);cache.receipt_rows(db,Query([row]),fleet=True,include_activity=True)
    assert len(store.requested)==before
