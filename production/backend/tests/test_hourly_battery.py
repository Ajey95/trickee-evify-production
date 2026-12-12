from decimal import Decimal as D
import copy
import pytest
from app.services.hourly_battery import hourly_battery

def day():
 return {'date':'2026-12-01','battery_ledger':{'usable_kwh':'10','opening_kwh':'5','closing_kwh':'6'},'trips':[{'started_at':'2026-12-01T06:30:00+05:30','ended_at':'2026-12-01T07:30:00+05:30','starting_battery_kwh':'5','ending_battery_kwh':'3'}],'charges':[{'time':'08:30','duration_minutes':120,'starting_battery_kwh':'3','ending_battery_kwh':'6'}]}

def test_hourly_work_and_charging_follow_actual_ledger_times_without_extra_losses():
 source=day();before=copy.deepcopy(source);r=hourly_battery(source,[])
 assert source==before and r['status']=='estimated' and len(r['hours'])==25
 assert r['hours'][7]['estimated_soc']==40 and r['hours'][8]['estimated_soc']==30
 assert r['hours'][9]['estimated_soc']==37.5 and r['hours'][10]['estimated_soc']==52.5
 assert r['hours'][24]['estimated_soc']==60
 assert sum(D(str(h['used_kwh'] or 0)) for h in r['hours'])==D('2')
 assert sum(D(str(h['added_kwh'] or 0)) for h in r['hours'])==D('3')
 assert r['closing_difference_kwh']==0

def test_known_zero_work_is_flat_and_missing_inventory_remains_unknown():
 source=day();source.update(trips=[],charges=[]);source['battery_ledger']['closing_kwh']='5'
 r=hourly_battery(source,[]);assert all(h['estimated_soc']==50 for h in r['hours'])
 assert all(h['change_pp']==0 for h in r['hours'][1:])
 source['battery_ledger']['opening_kwh']=None
 assert all(h['estimated_soc'] is None for h in hourly_battery(source,[])['hours'])

def test_provider_samples_keep_original_clock_and_conflicts_and_gaps_are_not_filled():
 points=[{'time':'2026-12-01T01:00:00Z','value':70},{'time':'2026-12-01T01:00:00Z','value':70},{'time':'2026-12-01T02:00:00Z','value':60},{'time':'2026-12-01T02:00:00Z','value':65},{'time':'2026-12-01T04:00:00Z','value':0},{'time':'2026-12-01T05:00:00Z','value':None},{'time':'2026-12-02T01:00:00Z','value':99}]
 r=hourly_battery(day(),points)
 assert len(r['recorded'])==2 and [p['recorded_soc'] for p in r['recorded']]==[70,0]
 assert r['recorded'][0]['observed_at']=='2026-12-01T01:00:00+00:00'
 assert r['conflicting_sample_times']==1
 assert r['hours'][7]['recorded_samples']==1 and r['hours'][8]['recorded_samples']==0

@pytest.mark.parametrize('bad',['missing-time','bad-balance','outside-day'])
def test_inconsistent_work_times_or_inventory_are_visible_not_forced_to_reconcile(bad):
 source=day()
 if bad=='missing-time':source['trips'][0]['ended_at']=None
 elif bad=='bad-balance':source['battery_ledger']['closing_kwh']='8'
 else:source['charges'][0]['time']='23:30'
 r=hourly_battery(source,[])
 assert r['issues'] and r['status']=='needs_verification'
 assert all(h['estimated_soc'] is None for h in r['hours'])

def test_provider_battery_trace_is_scoped_and_read_only(db_session):
 from datetime import date
 from test_fleet_dataset import fixture
 from app.models import User
 from app.models.finance import FinanceDailyMetric
 from app.services.hourly_battery import vehicle_provider_soc
 from fastapi import HTTPException
 fixture(db_session)
 metric=db_session.query(FinanceDailyMetric).filter_by(asset_id='a0').one()
 metric.payload={**metric.payload,'series':{'soc':[{'time':'2026-12-01T01:00:00Z','value':0}]}}
 db_session.commit()
 user=User(id='u',role='fleet_operator',fleet_id='mine')
 assert vehicle_provider_soc(db_session,user,'v0',date(2026,12,1))[0]['value']==0
 assert not db_session.dirty and not db_session.new
 with pytest.raises(HTTPException):vehicle_provider_soc(db_session,user,'v1',date(2026,12,1))
 with pytest.raises(HTTPException):vehicle_provider_soc(db_session,User(role='driver'),'v0',date(2026,12,1))

def test_detail_read_loads_full_traces_only_inside_selected_day(db_session,monkeypatch):
 from datetime import date
 from test_fleet_dataset import fixture
 from app.models import User
 from app.services.fleet_dataset import dataset_view
 from app.services import finance_receipt_cache
 fixture(db_session);calls=[];original=finance_receipt_cache.receipt_rows
 def capture(db,query,**options):
  calls.append((str(query.statement.compile(compile_kwargs={'literal_binds':True})),options))
  return original(db,query,**options)
 monkeypatch.setattr(finance_receipt_cache,'receipt_rows',capture)
 result=dataset_view(db_session,User(id='u',role='fleet_operator',fleet_id='mine'),date(2026,12,1),date(2026,12,1),include_activity=True)
 assert result['vehicles'][0]['days'][0]['payout']=='190.00'
 full=[sql for sql,options in calls if options.get('include_activity')]
 assert len(full)==1 and "completed_at >= '2026-11-30 18:30:00'" in full[0]
 assert any(not options.get('include_activity') for _,options in calls)
