import copy,json,os
from datetime import date,datetime,timedelta,timezone
from decimal import Decimal
import pytest
from app.services.waiting_time import waiting_day,waiting_summary


def block(minutes,state='waiting',offset=0):
    start=datetime(2026,12,1,tzinfo=timezone.utc)+timedelta(minutes=offset)
    return dict(state=state,start=start.isoformat(),end=(start+timedelta(minutes=minutes)).isoformat())


def test_duration_bands_counts_and_minutes_reconcile_without_parking_or_gap_inflation():
    states=[block(n,offset=i*100) for i,n in enumerate([0,4,5,14,15,29,30,59,60,90])]+[block(400,'parked'),block(500,'unobserved'),block(10,'stationary')]
    original=copy.deepcopy(states);day=dict(date='2026-12-01',trips=[{}]*2032,activity=dict(states=states,minutes={'unobserved':500}))
    result=waiting_summary([day]);assert states==original
    assert [b['count'] for b in result['bins']]==[2,2,2,2,2]
    assert result['count']==10 and result['known_count']==10 and result['assumed_turnaround_count']==2032
    assert Decimal(result['total_minutes'])==sum([0,4,5,14,15,29,30,59,60,90])==sum(Decimal(b['minutes']) for b in result['bins'])
    assert result['average_minutes']=='30.60' and result['unobserved_minutes']=='500.00'


def test_zero_unknown_reversed_and_missing_source_are_distinct():
    unknown=[dict(state='waiting',start=None,end=None),block(-1),block(1441)]
    result=waiting_day({'states':unknown});assert result['count']==3 and result['unknown_duration_count']==3 and result['total_minutes'] is None
    zero=waiting_day({'states':[block(0)]});assert zero['count']==1 and zero['total_minutes']=='0.00'
    empty=waiting_day({'states':[]});assert empty['count']==0 and empty['total_minutes']=='0.00'
    missing=waiting_summary([dict(activity={},trips=[])]);assert missing['count'] is None and missing['total_minutes'] is None and missing['missing_source_days']==1


def test_compact_projection_retains_all_waits_instead_of_the_24_map_samples():
    states=[block(6,offset=i*10) for i in range(40)]
    full=waiting_day({'states':states});compact=waiting_day({'_waiting_intervals':states,'_stop_samples':states[:24]})
    assert full==compact and compact['count']==40 and compact['total_minutes']=='240.00'


def test_chart_period_and_scope_match_underlying_day_rows():
    from app.services.activity_ledger_views import chart_projection
    def day(key,minutes):return dict(date=key,trips=[],charges=[],aligned_km='0',payout='0',operating_net='0',charging_cash='0',battery_ledger={'usable_kwh':'8','closing_kwh':'4','net_consumed_kwh':'0'},calculated={'travel_minutes':0},waiting_time=waiting_day({'states':[block(minutes)]}))
    source=[dict(vehicle_id='v',source_vehicle='fixture',oem='montra',days=[day('2026-12-01',10),day('2026-12-02',20),day('2026-12-03',30)])]
    result=chart_projection(source,date(2026,12,1),date(2026,12,3),days=2)
    assert result['period']=={'start':'2026-12-02','end':'2026-12-03'}
    assert result['waiting_time']['count']==2 and result['waiting_time']['total_minutes']=='50.00'
    assert result['summary']['payout']==0 and result['waiting_time']['assumed_turnaround_count']==0
    assert [row['name'] for row in result['wait_type_counts']]==[row['band'] for row in result['waiting_time']['bins']]
    assert sum(row['value'] for row in result['wait_type_counts'])==2
    assert result['assumed_turnaround_counts']==[{'name':'Assumed turnaround','value':0}]


def test_postgres_projection_preserves_all_wait_intervals_without_loading_all_coordinates():
    url=os.environ.get('VOICE_PILOT_QA_DATABASE_URL')
    if not url:pytest.skip('Disposable PostgreSQL URL required')
    from sqlalchemy import create_engine,text
    from app.services.finance_receipt_reads import FLEET_ACTIVITY
    states=[block(6,offset=i*10) for i in range(40)]+[block(20,'parked')]
    raw={'breakdown':{'activity':{'states':states,'coordinate_samples':[],'movements':[]}}}
    engine=create_engine(url)
    try:
        with engine.connect() as conn:result=conn.execute(text('SELECT '+FLEET_ACTIVITY+' FROM (SELECT CAST(:payload AS jsonb) doc) receipt'),{'payload':json.dumps(raw)}).scalar_one()
        assert len(result['_stop_samples'])==24 and len(result['_waiting_intervals'])==40
        assert waiting_day(result)==waiting_day(raw['breakdown']['activity'])
    finally:engine.dispose()
