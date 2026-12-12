from datetime import date
import copy
from app.models import User
from app.models.finance import FinanceRideEarnings
from app.services.fleet_dataset import dataset_view
from test_fleet_dataset import fixture

def test_retained_stop_details_keep_state_time_duration_and_missing_locations(db_session):
 fixture(db_session)
 row=db_session.query(FinanceRideEarnings).filter_by(asset_id='a0',revision=2).one();raw=copy.deepcopy(row.raw_payload)
 raw['breakdown']['version']='dataset-activity-v2'
 raw['breakdown']['activity']={'states':[{'state':'waiting','start':'2026-12-01T06:00:00Z','end':'2026-12-01T06:06:00Z'},{'state':'parked','start':'2026-12-01T07:00:00Z','end':'2026-12-01T07:10:00Z'},{'state':'stationary','start':'2026-12-01T08:00:00Z','end':'2026-12-01T08:10:00Z'}],'coordinate_samples':[{'lat':0,'lng':0,'observed_at':'2026-12-01T06:01:00Z'},{'lat':12,'lng':77,'observed_at':'2026-12-01T08:01:00Z'}]}
 row.raw_payload=raw;db_session.commit();before=copy.deepcopy(raw)
 result=dataset_view(db_session,User(id='u',role='fleet_operator',fleet_id='mine'),date(2026,12,1),date(2026,12,1))
 stops=result['vehicles'][0]['days'][0]['stop_samples']
 assert [s['state'] for s in stops]==['waiting','parked','stationary']
 assert [s['duration_minutes'] for s in stops]==[6,10,10]
 assert stops[0]['lat']==0 and stops[0]['lng']==0 and stops[1]['lat'] is None and stops[1]['lng'] is None
 assert stops[0]['start']=='2026-12-01T06:00:00Z' and stops[0]['observed_at']=='2026-12-01T06:01:00Z'
 assert db_session.get(FinanceRideEarnings,row.id).raw_payload==before and result['totals']['payout']=='190.00'

def test_new_stop_projection_does_not_reuse_cached_locations_without_times(monkeypatch):
 import gzip,json,hashlib
 from datetime import datetime
 from test_finance_receipt_cache import setup,Query
 from app.services.finance_receipt_cache import receipt_rows
 db,row,store,calls=setup(monkeypatch)
 identity=[row['partner_id'],row['asset_id'],row['id'],row['payload_hash'],'fleet']
 old='finance:receipt-read:v1:'+hashlib.sha256(json.dumps(identity).encode()).hexdigest()
 store.values[old]=gzip.compress(json.dumps({'breakdown':{'activity':{'_stop_samples':[{'state':'waiting'}]}}}).encode())
 receipt_rows(db,Query([row]),fleet=True,window_start=datetime(2026,12,1))
 assert len(calls)==1 and store.requested[-1]!=old

def test_missing_and_known_zero_stop_durations_are_distinct():
 from app.services.fleet_dataset import stop_details
 missing=stop_details({'_stop_samples':[{'state':'waiting'}]})
 zero=stop_details({'_stop_samples':[{'state':'parked','start':'2026-12-01T00:00:00Z','end':'2026-12-01T00:00:00Z'}]})
 assert missing[0]['duration_minutes'] is None and zero[0]['duration_minutes']==0
