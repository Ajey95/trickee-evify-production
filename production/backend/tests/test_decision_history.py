from datetime import date,datetime,timezone
from types import SimpleNamespace
import copy
import pytest
from fastapi import HTTPException,Response
from app.models import NudgeEvent,OrderAssignmentDecision,ChargingDecisionRecord,WaitEvent
from app.models.finance import FinanceRideEarnings
from app.services.decision_history import decision_history,message_states
from app.services.fleet_dataset import dataset_view
from app.models import User
from test_fleet_dataset import fixture


def history_fixture(db):
    fixture(db)
    row=db.query(FinanceRideEarnings).filter_by(asset_id='a0',revision=2).one()
    payload=copy.deepcopy(row.raw_payload)
    payload['breakdown'].update(version='dataset-activity-v2',activity={'states':[
        {'start':'2026-11-30T18:30:00Z','end':'2026-11-30T18:40:00Z','state':'stationary'},
        {'start':'2026-11-30T18:40:00Z','end':'2026-11-30T18:50:00Z','state':'unobserved'},
        {'start':'2026-11-30T18:50:00Z','end':'2026-11-30T19:00:00Z','state':'waiting'}]})
    payload['breakdown']['trips'][0].update(reference='trip',time='09:00',turnaround_minutes=0)
    row.raw_payload=payload;db.commit()
    return User(id='u',role='fleet_operator',fleet_id='mine')


def groups(result):return {g['id']:g for g in result['groups']}


def test_evidence_separation_missingness_zero_turnaround_and_no_financial_mutation(db_session):
    user=history_fixture(db_session);begin=end=date(2026,12,1)
    before=dataset_view(db_session,user,begin,end)
    data=dataset_view(db_session,user,begin,end,include_history=True,include_charging=True)
    result=decision_history(db_session,data['vehicles'],begin,end);g=groups(result)
    assert g['turnarounds']['rows'][0]['label']=='Estimated turnaround'
    assert g['turnarounds']['rows'][0]['duration_minutes']==0
    assert g['allocations']['rows'][0]['evidence_type']=='estimated'
    assert g['stationary']['total']==2 and g['gaps']['total']==1
    assert all(r['evidence_type']=='inferred' and not r['session_boundaries_confirmed'] for r in g['stationary']['rows'])
    assert g['gaps']['rows'][0]['evidence_type']=='unknown'
    assert g['examples']['rows'][0]['label']=='Example recommendation'
    assert all(value is None for value in g['examples']['rows'][0]['lifecycle'].values())
    assert g['charging_recorded']['total'] is None and not g['charging_recorded']['available']
    assert g['nudge_actions']['total']==0 and g['order_actions']['total']==0
    assert dataset_view(db_session,user,begin,end)==before
    assert 'history_intervals' not in before['vehicles'][0]['days'][0]


def test_saved_events_require_canonical_vehicle_and_do_not_invent_outcomes(db_session):
    user=history_fixture(db_session)
    db_session.add_all([
        NudgeEvent(id='created',vehicle_id='v0',nudge_type='charging_opportunity',channel='dashboard',message='Actual stored prompt',status='created',created_at=datetime(2026,11,30,18,30)),
        NudgeEvent(id='foreign',vehicle_id='v1',nudge_type='SECRET',message='OTHER FLEET SECRET',created_at=datetime(2026,12,1,1)),
        NudgeEvent(id='unbound',vehicle_id=None,nudge_type='unknown',message='UNBOUND SECRET',created_at=datetime(2026,12,1,1)),
        NudgeEvent(id='after-midnight',vehicle_id='v0',nudge_type='next_day',message='NEXT DAY SECRET',created_at=datetime(2026,12,1,18,30)),
        NudgeEvent(id='ack',vehicle_id='v0',nudge_type='mobile_alert_ack',message='Acknowledgement for earlier message',status='acknowledged',created_at=datetime(2026,11,28),acknowledged_at=datetime(2026,12,1,1)),
        OrderAssignmentDecision(id='order',fleet_id='mine',assigned_driver_id='driver',created_at=datetime(2026,12,1),request_payload={'available_drivers':[{'id':'driver','vehicle_id':'v0'},{'id':'other','vehicle_id':'v1','private':'SECRET'}]}),
        OrderAssignmentDecision(id='no-binding',fleet_id='mine',assigned_driver_id='driver',created_at=datetime(2026,12,1),request_payload={}),
        ChargingDecisionRecord(id='charge',vehicle_id='v0',chosen_option='charge_now',message='Evaluation only',created_at=datetime(2026,12,1)),
    ]);db_session.commit()
    data=dataset_view(db_session,user,date(2026,12,1),date(2026,12,1),include_history=True)
    g=groups(decision_history(db_session,data['vehicles'],date(2026,12,1),date(2026,12,1)))
    assert g['nudge_actions']['total']==2
    acknowledged=next(r for r in g['nudge_actions']['rows'] if r['id']=='nudge:ack')
    assert acknowledged['timestamp']=='2026-12-01T01:00:00+00:00' and acknowledged['lifecycle']['acknowledged']
    record=next(r for r in g['nudge_actions']['rows'] if r['id']=='nudge:created')
    assert record['timestamp']=='2026-11-30T18:30:00+00:00'
    assert record['trigger']=='charging_opportunity' and record['message']=='Actual stored prompt'
    assert record['lifecycle']['generated'] and record['lifecycle']['sent'] is None
    assert 'SECRET' not in str(g)
    assert g['order_actions']['total']==1 and 'dispatch' in g['order_actions']['rows'][0]['note']
    assert g['charging_actions']['total']==1 and g['charging_estimated']['total']==0


def test_lifecycle_requires_specific_stored_events_not_booleans_or_status_guesses():
    record=SimpleNamespace(id='one',status='sent',channel='fcm',payload={'sent':1},created_at=datetime(2026,12,1),acknowledged_at=None)
    result=message_states(record);assert result['sent'] and all(result[k] is None for k in ('generated','delivered','acknowledged','acted_on'))
    record.payload={'acknowledged':False,'sent':0};assert message_states(record)['sent'] is None
    record.status='followed';assert message_states(record)['acted_on'] is None
    record.status='delivered';assert message_states(record)['delivered'] is None
    record.acknowledged_at=datetime(2026,12,1,1);assert message_states(record)['acknowledged']['at']=='2026-12-01T01:00:00+00:00'
    record.payload={'demo_only':True};assert not any(message_states(record).values())


def test_paging_ordering_history_endpoint_and_fleet_filters(db_session):
    from app.routers.fleet import fleet_decision_history
    user=history_fixture(db_session)
    response=Response();args=dict(start=date(2026,12,1),end=date(2026,12,1),response=response,vehicle_id='v0',fleet_id='mine',group='stationary',offset=1,limit=1,db=db_session,current_user=user)
    result=fleet_decision_history(**args)['data'];g=groups(result)
    assert response.headers['cache-control']=='no-store' and result['vehicle_ids']==['v0']
    assert g['stationary']['total']==2 and len(g['stationary']['rows'])==1 and g['stationary']['offset']==1
    assert g['stationary']['rows'][0]['timestamp']=='2026-11-30T18:30:00+00:00'
    for patch,code in [({'vehicle_id':'v1'},404),({'fleet_id':'other'},403),({'group':'invalid'},422)]:
        with pytest.raises(HTTPException) as e:fleet_decision_history(**{**args,**patch})
        assert e.value.status_code==code


def test_history_reuses_identical_charging_periods_and_estimates(db_session):
    from app.services.charging_activity import catalogue,charging_projection
    user=history_fixture(db_session);data=dataset_view(db_session,user,date(2026,12,1),date(2026,12,1))
    vehicle=data['vehicles'][0];source=copy.deepcopy(catalogue()['vehicles']['ckiv000001493']);vehicle['recorded_charging']=source
    result=decision_history(db_session,[vehicle],date(2026,12,1),date(2026,12,1),limit=50);g=groups(result)
    chart=charging_projection([vehicle],date(2026,12,1),date(2026,12,1))
    assert g['charging_recorded']['total']==len(chart['recorded_periods'])
    assert {r['id'] for r in g['charging_recorded']['rows']}=={r['id'] for r in chart['recorded_periods']}
    assert result['charging_counts']==chart['totals']
