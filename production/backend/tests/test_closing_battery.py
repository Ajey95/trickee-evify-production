from datetime import date,datetime
import copy
import asyncio
import pytest
from fastapi import HTTPException,Response
from starlette.requests import Request
from app.models import Fleet,Vehicle,Driver,Telemetry,User
from app.services.closing_battery import dataset_records,projection,application_records,details

DAY='2026-12-06'

def vehicle(identity,stock,capacity=10,**extra):
    return dict(vehicle_id=identity,source_vehicle=identity,oem='montra',days=[dict(date=DAY,battery_ledger=dict(closing_kwh=stock,opening_kwh=0,usable_kwh=capacity),**extra)])

def test_categories_include_known_zero_boundaries_and_missing_without_changing_ledger():
    vehicles=[vehicle('zero',0),vehicle('low',2.499),vehicle('medium',2.5),vehicle('high',6),vehicle('full',10),vehicle('missing',None),vehicle('invalid',11)]
    before=copy.deepcopy(vehicles);rows=list(dataset_records(vehicles,DAY,DAY));r=projection(rows,DAY,DAY,7)
    assert [x['band'] for x in rows]==['low','low','medium','high','high','unknown','unknown']
    assert {k:r['closing'][k] for k in ('low','medium','high','unknown')}==dict(low=2,medium=1,high=2,unknown=2)
    assert r['closing']['closing_kwh']==20.999 and r['closing']['known_inventory_vehicles']==5
    assert r['closing']['opening_kwh']==0 and vehicles==before
    rounded=list(dataset_records([vehicle('near',2.49999)],DAY,DAY))[0]
    assert rounded['closing_soc']==25 and rounded['band']=='medium'

def test_qualified_source_soc_is_distinct_from_estimated_inventory_and_unverified_driver():
    v=vehicle('v',8,closing_soc_evidence=dict(value=0,at=DAY+'T10:00:00+05:30',classification='provider_recorded',source_field='battery_soc',source_clock='provider_clock'),driver_reference='assumed-person',driver_verified=False)
    r=list(dataset_records([v],DAY,DAY))[0]
    assert r['closing_soc']==0 and r['closing_kwh']==8 and r['classification']=='provider_recorded'
    assert r['inventory_classification']=='estimated' and r['driver_reference'] is None
    assert r['as_of'].endswith('10:00:00+05:30') and 'not necessarily day-end' in r['reason']

def test_missing_dates_and_conflicting_daily_inventory_do_not_become_zero():
    v=vehicle('v',2);v['days'].append({**v['days'][0],'battery_ledger':dict(closing_kwh=3,usable_kwh=10)})
    rows=list(dataset_records([v],DAY,'2026-12-07'))
    assert all(r['band']=='unknown' for r in rows)
    assert all(r['closing_kwh'] is None and r['opening_kwh'] is None for r in rows)
    assert projection(rows,DAY,'2026-12-07',1)['closing']['closing_kwh'] is None
    v=vehicle('v',2);v['days'].append({**v['days'][0],'battery_ledger':dict(closing_kwh=2,usable_kwh=20)})
    assert list(dataset_records([v],DAY,DAY))[0]['closing_soc'] is None
    v=vehicle('v',2);v['days'].append({**v['days'][0],'battery_ledger':dict(closing_kwh=2,opening_kwh=1,usable_kwh=10)})
    row=list(dataset_records([v],DAY,DAY))[0]
    assert row['opening_kwh'] is None and row['closing_kwh']==2

def app_fixture(db):
    db.add_all([Fleet(id='f',name='f',city='x'),Fleet(id='other',name='other',city='x')]);db.flush()
    db.add_all([Vehicle(id='v',fleet_id='f',vehicle_code='v',battery_capacity_kwh=10),Vehicle(id='missing',fleet_id='f',vehicle_code='missing'),Vehicle(id='secret',fleet_id='other',vehicle_code='secret'),Driver(id='d',driver_code='d',full_name='Source driver',fleet_id='f'),Driver(id='cross',driver_code='cross',full_name='Private driver',fleet_id='other')]);db.flush()
    def add(identity,at,soc,driver='d',veh='v'):
        db.add(Telemetry(id=identity,vehicle_id=veh,driver_id=driver,recorded_at=datetime.fromisoformat(at),soc=soc,current=0,battery_voltage=72,speed=0,temp_max=30,soh=95))
    # Out of order; UTC 18:30 starts the next IST day. Duplicate identical close is counted once.
    add('next',DAY+'T18:30:00',60);add('close',DAY+'T18:29:59',0);add('duplicate',DAY+'T18:29:59',0);add('earlier',DAY+'T08:00:00',80)
    add('private',DAY+'T18:29:59',99,driver='cross',veh='secret');db.commit()
    return add

def test_sql_closing_ist_midnight_duplicates_ordering_and_driver_attribution(db_session):
    app_fixture(db_session)
    rows=application_records(db_session,['v','missing'],DAY,'2026-12-07')
    r=projection(rows,DAY,'2026-12-07',2)
    assert r['daily'][0]['low']==1 and r['daily'][0]['unknown']==1 and r['closing']['high']==1
    found=details(db_session,[r for r in rows if r['date']==DAY])
    assert found['rows'][0]['closing_soc']==0 and found['rows'][0]['driver_name']=='Source driver'
    assert found['rows'][0]['closing_kwh']==0 and found['rows'][1]['driver_id'] is None
    assert 'secret' not in str(found)

def test_conflicting_latest_fix_does_not_select_an_earlier_pleasant_value(db_session):
    add=app_fixture(db_session);add('conflict',DAY+'T18:29:59',65);db_session.commit()
    row=application_records(db_session,['v'],DAY,DAY)[0]
    assert row['closing_soc'] is None and row['band']=='unknown'
    assert row['closing_kwh'] is None

def test_driver_reference_cannot_cross_fleets(db_session):
    app_fixture(db_session)
    rows=list(dataset_records([vehicle('v',5,driver_reference='cross',driver_verified=True)],DAY,DAY))
    assert details(db_session,rows)['rows'][0]['driver_id'] is None

def test_owned_vehicle_can_have_recorded_soc_without_attributable_driver(db_session):
    add=app_fixture(db_session);add('unassigned',DAY+'T18:29:59',0,driver=None);db_session.commit()
    rows=application_records(db_session,['v'],DAY,DAY,['d'])
    assert rows[0]['closing_soc']==0 and rows[0]['classification']=='recorded'
    assert details(db_session,rows)['rows'][0]['driver_id'] is None

def test_dataset_and_application_details_reject_other_fleets(db_session,monkeypatch):
    from test_fleet_dataset import fixture
    from app.routers.fleet import closing_battery_details
    from app.routers import intelligence
    fixture(db_session);user=User(id='actor',role='fleet_operator',fleet_id='mine')
    read=lambda vid:closing_battery_details(date(2026,12,1),Response(),'all',0,100,vid,None,db_session,user)
    assert read('v0')['data']['total']==1
    with pytest.raises(HTTPException):read('v1')
    async def unlimited(*args):pass
    monkeypatch.setattr(intelligence,'_limit_intelligence',unlimited)
    with pytest.raises(HTTPException):asyncio.run(intelligence.application_closing_battery(Request({'type':'http','headers':[]}),date(2026,12,1),'all',0,100,'v1',db_session,user))
