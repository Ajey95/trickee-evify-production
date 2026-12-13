from datetime import datetime
from app.models import Fleet,Vehicle,Driver,NudgeEvent
from app.services.recommendation_evidence import recommendation_counts

def test_message_counts_separate_state_dates_scenarios_scope_and_unknown_outcomes(db_session):
    db=db_session;db.add_all([Fleet(id='f',name='f',city='x'),Fleet(id='other',name='other',city='x')]);db.flush()
    db.add_all([Vehicle(id='v',vehicle_code='v',fleet_id='f'),Vehicle(id='secret',vehicle_code='secret',fleet_id='other'),Driver(id='d',driver_code='d',full_name='d',fleet_id='f'),Driver(id='cross',driver_code='cross',full_name='cross',fleet_id='other')]);db.flush()
    def add(identity,**kw):
        args=dict(id=identity,vehicle_id='v',driver_id='d',nudge_type='charge',message='Review charge',created_at=datetime(2026,12,6,8),status='created');args.update(kw);db.add(NudgeEvent(**args))
    add('created');add('sent',status='sent',channel='fcm',payload={'sent':1});add('failed',status='sent',channel='fcm',payload={'sent':0})
    add('earlier',created_at=datetime(2026,12,5,8),status='acknowledged',acknowledged_at=datetime(2026,12,6,9))
    add('next-day',acknowledged_at=datetime(2026,12,6,18,30))
    add('example',payload={'demo_only':True},acknowledged_at=datetime(2026,12,6,9))
    add('PRIVATE',vehicle_id='secret',driver_id='cross');add('CROSS',driver_id='cross');db.commit()
    r=recommendation_counts(db,['v'],'2026-12-06','2026-12-06')
    assert r['summary']==dict(generated=2,sent=1,acknowledged=1,example_records=1,delivered=None,acted_on=None)
    assert r['vehicles']['v']==r['summary'] and r['drivers']['d']==r['summary']
    assert 'cross' not in r['drivers'] and db.query(NudgeEvent).count()==8
    assert recommendation_counts(None,['v'],'2026-12-06','2026-12-06')['summary']['sent'] is None
    assert recommendation_counts(db,[],'2026-12-06','2026-12-06')['summary']['sent']==0
