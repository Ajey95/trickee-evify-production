"""Durable fault continuity on0018 and continuous current-head fallback writes."""
from types import SimpleNamespace
from concurrent.futures import ThreadPoolExecutor
from queue import Queue
import time

import pytest
from alembic import command
from alembic.config import Config
from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session
from test_serving_access import serving as serving
from test_voice_pilot_postgres_migration import migration_db as migration_db


def actor(serving):
    owner,_,_=serving
    with owner.begin() as c:
        c.exec_driver_sql("INSERT INTO users(id,email,full_name,role,auth_provider,is_active,created_at,updated_at) VALUES('admin','fault-admin@local.invalid','Admin','trickee_admin','google',true,now(),now())")


def record(serving,payloads,who='admin',intent='POST:/api/v1/telemetry/evify'):
    from app.services.bridge_faults import record_bridge_faults
    from app.services.serving_access import bind_actor
    with Session(serving[1]) as db:
        bind_actor(db,who,intent)
        record_bridge_faults(db,payloads)
        db.rollback()


def test_old_head_records_bms_and_heat_before_rejected_packet_rollback(serving):
    actor(serving)
    bms={'RegNo':'EV','eventTime':'2026-12-08T03:00:00Z','bms_fault_active':True}
    heat={'RegNo':'EV','eventTime':'2026-12-08T03:00:01Z','Max Temperature':65}
    record(serving,[bms,heat],intent='POST:/api/v1/telemetry/evify/bulk')
    record(serving,[bms,heat],intent='POST:/api/v1/telemetry/evify/bulk')
    with serving[0].connect() as c:
        rows=c.execute(text("SELECT user_id,metadata FROM security_events WHERE event_type='bridge_vehicle_fault_v1' ORDER BY created_at,id")).all()
        assert len(rows)==2 and all(row.user_id=='admin' for row in rows)
        assert {r.metadata['reason'] for r in rows}=={'reported_battery_fault','hot_battery'}
        assert all(r.metadata['vehicle_id']=='v' and len(r.metadata['observation_key'])==64 for r in rows)
        assert c.scalar(text('SELECT count(*) FROM telemetry'))==1
    with pytest.raises(HTTPException): record(serving,[bms],who='other')
    with pytest.raises(HTTPException): record(serving,[bms],intent='GET:/api/v1/auth/me')
    with serving[0].connect() as c:
        assert c.scalar(text("SELECT count(*) FROM security_events WHERE event_type='bridge_vehicle_fault_v1'"))==2


def test_reconcile_then_new_fallback_fault_blocks_fresh_delivery_without_reopening_replay(serving,monkeypatch):
    from scripts.provision_serving import provision
    from scripts.reconcile_bridge_faults import reconcile
    from app.services.serving_access import bind_actor
    from app.services.decision_latency import register_decision_delivery
    from app.services.serving_access import verify_runtime
    from sqlalchemy.exc import DBAPIError
    actor(serving)
    owner,runtime,login=serving
    schema=owner.url.query['options'].split('=',1)[1]
    bms={'RegNo':'EV','eventTime':'2026-12-08T03:00:00Z','bms_fault_active':True}
    record(serving,[bms])
    command.upgrade(Config('alembic.ini'),'head')
    monkeypatch.setattr('app.database.engine',runtime)
    for key,value in [('DATABASE',owner.url.database),('SCHEMA',schema),('LOGIN',login)]:monkeypatch.setenv('SERVING_EXPECTED_'+key,value)
    with pytest.raises(ValueError,match='reconciliation'):verify_runtime()
    verify_runtime({'0026_programme_statement_clock'},require_fault_ready=False)
    with owner.begin() as c:
        provision(c,login,expected_database=owner.url.database,expected_schema=schema,expected_head='0026_programme_statement_clock',apply=True)
        assert c.scalar(text("SELECT serving_runtime_state()->>'bridge_faults_ready'"))=='false'
    with pytest.raises(ValueError,match='reconciliation'):verify_runtime()
    with owner.begin() as c:
        assert reconcile(c,database=owner.url.database,schema=schema,batch=100)=={'processed':1,'remaining':0}
        initial=c.execute(text("SELECT safety_hold_reason,safety_revision,safety_hold_at FROM vehicles WHERE id='v'")).one()
        assert initial.safety_hold_reason=='reported_battery_fault'
        assert c.scalar(text('SELECT count(*) FROM vehicle_safety_fault_events'))==1
        c.exec_driver_sql("UPDATE vehicles SET safety_hold_reason=NULL,safety_reviewed_at=timezone('UTC',clock_timestamp()),safety_revision=safety_revision+1 WHERE id='v'")
        assert c.scalar(text("SELECT serving_runtime_state()->>'bridge_faults_ready'"))=='true'
    verify_runtime()
    record(serving,[bms])
    with owner.connect() as c:
        assert c.execute(text("SELECT safety_hold_reason,safety_revision,safety_hold_at FROM vehicles WHERE id='v'")).one()==(None,initial.safety_revision+1,initial.safety_hold_at)
    request=SimpleNamespace(state=SimpleNamespace())
    with Session(runtime) as db:
        bind_actor(db,'u','POST:/api/v1/routes/score')
        revision=db.scalar(text("SELECT safety_revision FROM vehicles WHERE id='v'"))
        def verify(fresh):
            return fresh.scalar(text("SELECT safety_hold_reason IS NULL AND safety_revision=:r FROM vehicles WHERE id='v'"),{'r':revision})
        register_decision_delivery(request,db,lambda *args:None,verify=verify)
        db.commit()
        assert request.state.decision_verify() is True
        record(serving,[dict(bms,eventTime='2026-12-08T03:00:02Z')])
        assert request.state.decision_verify() is False
    with owner.connect() as c:
        assert c.scalar(text("SELECT safety_hold_reason FROM vehicles WHERE id='v'"))=='reported_battery_fault'
        assert c.scalar(text('SELECT count(*) FROM vehicle_safety_fault_events'))==2
    with Session(runtime) as db:
        bind_actor(db,'admin','POST:/api/v1/telemetry/evify')
        assert not db.scalar(text("SELECT has_function_privilege(current_user,'serving_bridge_apply_fault(text)','EXECUTE')"))
        with pytest.raises(DBAPIError):db.execute(text("SELECT serving_bridge_apply_fault('x')"))
        db.rollback()
        with pytest.raises(DBAPIError):db.execute(text("UPDATE vehicles SET safety_hold_reason=NULL WHERE id='v'"))


def test_fault_capture_commits_own_bulk_fact_but_refuses_foreign_or_reassigned_vehicle(serving):
    actor(serving)
    owner,_,_=serving
    with owner.begin() as c:
        c.exec_driver_sql("INSERT INTO fleets(id,name,city,created_at) VALUES('other-fleet','Other','Fixture',now())")
        c.exec_driver_sql("INSERT INTO vehicles(id,fleet_id,vehicle_code,make,model,battery_capacity_kwh,max_range_km,battery_chemistry,manufacture_year,is_active,created_at) VALUES('foreign','other-fleet','OTHER-EV','Fixture','Fixture',2,85,'LFP',2026,true,now())")
        c.exec_driver_sql("INSERT INTO users(id,email,full_name,role,auth_provider,fleet_id,is_active,created_at,updated_at) VALUES('operator','op@local.invalid','Operator','fleet_operator','google','f',true,now(),now())")
    own={'RegNo':'EV','eventTime':'2026-12-08T03:00:00Z','bms_fault_active':True}
    with pytest.raises(HTTPException):record(serving,[own,dict(own,RegNo='OTHER-EV')],who='operator',intent='POST:/api/v1/telemetry/evify/bulk')
    with owner.begin() as c:
        assert c.scalar(text("SELECT count(*) FROM security_events WHERE event_type='bridge_vehicle_fault_v1'"))==1
        assert c.scalar(text("SELECT metadata->>'vehicle_id' FROM security_events WHERE event_type='bridge_vehicle_fault_v1'"))=='v'
        c.exec_driver_sql("UPDATE vehicles SET fleet_id='other-fleet' WHERE id='v'")
    with pytest.raises(HTTPException):record(serving,[dict(own,eventTime='2026-12-08T03:00:01Z')],who='operator')
    with owner.connect() as c:
        assert c.scalar(text("SELECT count(*) FROM security_events WHERE event_type='bridge_vehicle_fault_v1'"))==1


@pytest.mark.parametrize('prior',['stored_frame','timestamp_claim'])
def test_legacy_reviewed_fault_replay_preserves_chronology_but_new_signal_latches(serving,prior):
    from scripts.provision_serving import provision
    actor(serving)
    owner,_,login=serving
    command.upgrade(Config('alembic.ini'),'head')
    with owner.begin() as c:
        provision(c,login,expected_database=owner.url.database,expected_schema=owner.url.query['options'].split('=',1)[1],expected_head='0026_programme_statement_clock',apply=True)
        c.exec_driver_sql("UPDATE telemetry SET temp_max=65,input_quality='{\"bms_fault_active\":false,\"bms_observed_at\":\"2026-12-08T00:00:00Z\"}'::jsonb WHERE id='t'")
        c.exec_driver_sql("UPDATE vehicles SET safety_hold_reason=NULL,safety_hold_at='2026-12-08 00:00:05',safety_reviewed_at='2026-12-08 00:00:20',safety_revision=9 WHERE id='v'")
        if prior=='timestamp_claim':
            c.exec_driver_sql("INSERT INTO vehicle_safety_fault_events(vehicle_id,observation_key,observed_at,latched_at,reason) VALUES('v','timestamp:2026-12-08T00:00:00.000000','2026-12-08 00:00:00','2026-12-08 00:00:05','hot_battery')")
        before=c.execute(text("SELECT safety_hold_reason,safety_hold_at,safety_reviewed_at,safety_revision FROM vehicles WHERE id='v'")).one()
    frame={'RegNo':'EV','eventTime':'2026-12-08T00:00:00Z','Max Temperature':65}
    record(serving,[frame])
    record(serving,[frame])
    with owner.connect() as c:
        assert c.execute(text("SELECT safety_hold_reason,safety_hold_at,safety_reviewed_at,safety_revision FROM vehicles WHERE id='v'")).one()==before
    record(serving,[dict(frame,**{'Max Temperature':66})])
    with owner.connect() as c:
        assert c.execute(text("SELECT safety_hold_reason,safety_revision FROM vehicles WHERE id='v'")).one()==('hot_battery',10)


def test_untimed_fault_dedup_keeps_only_bounded_provenance_and_preserves_clearance(serving):
    from scripts.provision_serving import provision
    from scripts.reconcile_bridge_faults import reconcile
    actor(serving)
    owner,_,login=serving
    payload={'RegNo':'EV','eventTime':'invalid-time','bms_fault_active':True,'Latitude':21,'opaque_user_field':'not-retained'}
    record(serving,[payload]);record(serving,[payload])
    with owner.connect() as c:
        meta=c.scalar(text("SELECT metadata FROM security_events WHERE event_type='bridge_vehicle_fault_v1'"))
        assert meta['observed_at'] is None and meta['frame_at'] is None
        assert 'Latitude' not in str(meta) and 'not-retained' not in str(meta)
    command.upgrade(Config('alembic.ini'),'head')
    with owner.begin() as c:
        provision(c,login,expected_database=owner.url.database,expected_schema=owner.url.query['options'].split('=',1)[1],expected_head='0026_programme_statement_clock',apply=True)
        reconcile(c,database=owner.url.database,schema=owner.url.query['options'].split('=',1)[1])
        c.exec_driver_sql("UPDATE vehicles SET safety_hold_reason=NULL,safety_reviewed_at=timezone('UTC',clock_timestamp()),safety_revision=safety_revision+1 WHERE id='v'")
        revision=c.scalar(text("SELECT safety_revision FROM vehicles WHERE id='v'"))
    record(serving,[payload])
    with owner.connect() as c:
        assert c.execute(text("SELECT safety_hold_reason,safety_revision FROM vehicles WHERE id='v'")).one()==(None,revision)
        assert c.scalar(text('SELECT count(*) FROM vehicle_safety_fault_events'))==1


def test_new_fault_cannot_be_discarded_by_ahead_review_clock(serving):
    from scripts.provision_serving import provision
    actor(serving)
    owner,_,login=serving
    command.upgrade(Config('alembic.ini'),'head')
    with owner.begin() as c:
        provision(c,login,expected_database=owner.url.database,expected_schema=owner.url.query['options'].split('=',1)[1],expected_head='0026_programme_statement_clock',apply=True)
        c.exec_driver_sql("UPDATE vehicles SET safety_hold_reason=NULL,safety_reviewed_at=timezone('UTC',clock_timestamp())+interval '2 seconds',safety_revision=7 WHERE id='v'")
    record(serving,[{'RegNo':'EV','eventTime':'2026-12-08T03:00:00Z','bms_fault_active':True}])
    with owner.connect() as c:
        assert c.execute(text("SELECT safety_hold_reason,safety_revision FROM vehicles WHERE id='v'")).one()==('reported_battery_fault',8)


def test_overrange_temperature_preserves_explicit_bms_without_fabricating_heat(serving):
    actor(serving)
    record(serving,[{'RegNo':'EV','eventTime':'2026-12-08T03:00:00Z','bms_fault_active':True,'Max Temperature':500},
                    {'RegNo':'EV','eventTime':'2026-12-08T03:00:01Z','Max Temperature':1000}],intent='POST:/api/v1/telemetry/evify/bulk')
    with serving[0].connect() as c:
        assert c.scalar(text("SELECT count(*) FROM security_events WHERE event_type='bridge_vehicle_fault_v1'"))==1
        meta=c.scalar(text("SELECT metadata FROM security_events WHERE event_type='bridge_vehicle_fault_v1'"))
        assert meta['reason']=='reported_battery_fault' and meta['hot_temperature_c'] is None
        assert c.scalar(text('SELECT count(*) FROM telemetry'))==1


def test_fault_capture_releases_authenticated_read_before_single_connection_pool(serving):
    from sqlalchemy import create_engine
    from app.services.bridge_faults import record_bridge_faults
    from app.services.serving_access import bind_actor
    actor(serving)
    tight=create_engine(serving[1].url,pool_size=1,max_overflow=0,pool_timeout=.05)
    try:
        with Session(tight) as db:
            bind_actor(db,'admin','POST:/api/v1/telemetry/evify')
            assert db.scalar(text("SELECT id FROM users WHERE id='admin'"))=='admin'
            record_bridge_faults(db,[{'RegNo':'EV','eventTime':'2026-12-08T03:00:00Z','bms_fault_active':True}])
            assert db.scalar(text("SELECT count(*) FROM security_events WHERE event_type='bridge_vehicle_fault_v1'"))==1
            assert db.scalar(text("SELECT id FROM users WHERE id='admin'"))=='admin'
    finally:
        tight.dispose()


@pytest.mark.parametrize('write',['orm_flush','sql','dbapi'])
def test_capture_refuses_flushed_or_executed_writes_without_altering_caller_transaction(serving,write):
    from app.models import MobileIssueEvent
    from app.services.bridge_faults import record_bridge_faults
    from app.services.serving_access import bind_actor
    actor(serving)
    sql="INSERT INTO mobile_issue_events(id,user_id,driver_id,vehicle_id,issue_type,message,status,created_at,updated_at) VALUES('uncommitted','admin','d','v','other','fixture','open',now(),now())"
    with Session(serving[1]) as db:
        bind_actor(db,'admin','POST:/api/v1/telemetry/evify')
        if write=='orm_flush':
            db.add(MobileIssueEvent(id='uncommitted',user_id='admin',driver_id='d',vehicle_id='v',issue_type='other',message='fixture',status='open'))
            db.flush()
        elif write=='sql':db.execute(text(sql))
        else:
            cursor=db.connection().connection.driver_connection.cursor()
            cursor.execute(sql);cursor.close()
        assert not db.new and not db.dirty and not db.deleted
        with pytest.raises(HTTPException) as denied:
            record_bridge_faults(db,[{'RegNo':'EV','eventTime':'2026-12-08T03:00:00Z','bms_fault_active':True}])
        assert denied.value.status_code==503
        assert db.scalar(text("SELECT count(*) FROM mobile_issue_events WHERE id='uncommitted'"))==1
        db.rollback()
    with serving[0].connect() as c:
        assert c.scalar(text("SELECT count(*) FROM mobile_issue_events WHERE id='uncommitted'"))==0
        assert c.scalar(text("SELECT count(*) FROM security_events WHERE event_type='bridge_vehicle_fault_v1'"))==0


@pytest.mark.parametrize('head',['0018_finance_charging_costs','0026_programme_statement_clock'])
@pytest.mark.parametrize('change',['activity','role','actor_fleet','vehicle_fleet'])
def test_fault_scope_is_stable_across_privileged_append_and_latch(serving,head,change):
    """A real LOGIN pauses after authorization; another connection changes scope."""
    from scripts.provision_serving import provision
    from app.services.serving_access import bind_actor
    from sqlalchemy.exc import DBAPIError
    owner,runtime,login=serving
    if head.startswith('0026'):
        command.upgrade(Config('alembic.ini'),'head')
    with owner.begin() as c:
        provision(c,login,expected_database=owner.url.database,expected_schema=owner.url.query['options'].split('=',1)[1],expected_head=head,apply=True)
        c.exec_driver_sql("INSERT INTO fleets(id,name,city,created_at) VALUES('other-fleet','Other','Fixture',now())")
        c.exec_driver_sql("INSERT INTO users(id,email,full_name,role,auth_provider,fleet_id,is_active,created_at,updated_at) VALUES('operator','op@local.invalid','Operator','fleet_operator','google','f',true,now(),now())")
        c.exec_driver_sql("""CREATE FUNCTION fault_barrier() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN
          IF NEW.event_type='bridge_vehicle_fault_v1' THEN PERFORM pg_advisory_xact_lock(728031); END IF;
          RETURN NEW; END $$""")
        c.exec_driver_sql("CREATE TRIGGER fault_barrier BEFORE INSERT ON security_events FOR EACH ROW EXECUTE FUNCTION fault_barrier()")
    pid=Queue()
    def capture():
        with Session(runtime) as db:
            bind_actor(db,'operator','POST:/api/v1/telemetry/evify')
            pid.put(db.scalar(text('SELECT pg_backend_pid()')))
            result=db.scalar(text("SELECT serving_bridge_fault('EV',:key,NULL,NULL,true,NULL,60,300,2)"),{'key':'a'*64})
            db.commit()
            return result
    update={
        'activity':"UPDATE users SET is_active=false WHERE id='operator'",
        'role':"UPDATE users SET role='driver' WHERE id='operator'",
        'actor_fleet':"UPDATE users SET fleet_id='other-fleet' WHERE id='operator'",
        'vehicle_fleet':"UPDATE vehicles SET fleet_id='other-fleet' WHERE id='v'",
    }[change]
    blocks=change!='vehicle_fleet' or head.startswith('0018')
    with owner.connect() as coordinator, ThreadPoolExecutor(max_workers=1) as pool:
        coordinator.execute(text('SELECT pg_advisory_lock(728031)'));coordinator.commit()
        future=pool.submit(capture)
        try:
            capture_pid=pid.get(timeout=5)
            end=time.monotonic()+5
            while not coordinator.scalar(text("SELECT wait_event='advisory' FROM pg_stat_activity WHERE pid=:pid"),{'pid':capture_pid}):
                coordinator.rollback()
                assert time.monotonic()<end, 'capture did not reach post-authorization barrier'
                time.sleep(.01)
            coordinator.rollback()
            coordinator.exec_driver_sql("SET LOCAL lock_timeout='200ms'")
            if blocks:
                with pytest.raises(DBAPIError) as blocked:
                    coordinator.exec_driver_sql(update)
                assert blocked.value.orig.pgcode=='55P03'
                coordinator.rollback()
            else:
                # Current capture claims the fault key before locking the vehicle.
                # Force reassignment to commit first, then require a guarded denial.
                coordinator.exec_driver_sql(update);coordinator.commit()
        finally:
            coordinator.rollback()
            coordinator.execute(text('SELECT pg_advisory_unlock(728031)'));coordinator.commit()
        assert future.result(timeout=5) is blocks
        if blocks:
            coordinator.exec_driver_sql(update);coordinator.commit()
        assert coordinator.scalar(text("SELECT count(*) FROM security_events WHERE event_type='bridge_vehicle_fault_v1'"))==int(blocks)
        if head.startswith('0026'):
            assert coordinator.scalar(text('SELECT count(*) FROM vehicle_safety_fault_events'))==int(blocks)
            assert coordinator.scalar(text("SELECT safety_hold_reason FROM vehicles WHERE id='v'"))==('reported_battery_fault' if blocks else None)
        coordinator.rollback()
    # A new attempt after revocation/reassignment is always denied, including replay.
    assert capture() is False


def test_private_reconciliation_preserves_old_authorized_fact_after_scope_revocation(serving):
    from scripts.provision_serving import provision
    from scripts.reconcile_bridge_faults import reconcile
    owner,_,login=serving
    with owner.begin() as c:
        c.exec_driver_sql("INSERT INTO users(id,email,full_name,role,auth_provider,fleet_id,is_active,created_at,updated_at) VALUES('operator','op@local.invalid','Operator','fleet_operator','google','f',true,now(),now())")
    payload={'RegNo':'EV','eventTime':'2026-12-08T03:00:00Z','bms_fault_active':True}
    record(serving,[payload],who='operator')
    with owner.begin() as c:
        c.exec_driver_sql("INSERT INTO fleets(id,name,city,created_at) VALUES('other-fleet','Other','Fixture',now())")
        c.exec_driver_sql("UPDATE users SET is_active=false,fleet_id='other-fleet' WHERE id='operator'")
        c.exec_driver_sql("UPDATE vehicles SET fleet_id='other-fleet' WHERE id='v'")
    command.upgrade(Config('alembic.ini'),'head')
    schema=owner.url.query['options'].split('=',1)[1]
    with owner.begin() as c:
        provision(c,login,expected_database=owner.url.database,expected_schema=schema,expected_head='0026_programme_statement_clock',apply=True)
        assert reconcile(c,database=owner.url.database,schema=schema)=={'processed':1,'remaining':0}
        assert c.scalar(text("SELECT safety_hold_reason FROM vehicles WHERE id='v'"))=='reported_battery_fault'
        assert c.scalar(text("SELECT user_id FROM security_events WHERE event_type='bridge_vehicle_fault_v1'"))=='operator'
        assert reconcile(c,database=owner.url.database,schema=schema)=={'processed':0,'remaining':0}
    with pytest.raises(HTTPException):record(serving,[payload],who='operator')
    with owner.connect() as c:
        assert c.scalar(text('SELECT count(*) FROM vehicle_safety_fault_events'))==1
