"""Restricted-role realtime query diagnostics; timings are evidence, not hosted qualification."""
from datetime import datetime,timedelta
import json,time
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import event,text
from sqlalchemy.orm import Session
from test_serving_access import serving
from test_voice_pilot_postgres_migration import migration_db


def test_no_callable_arbitrary_actor_definer(serving):
    _,runtime,_=serving
    with runtime.connect() as c:
        assert c.scalar(text("SELECT to_regprocedure('serving_row(text,jsonb,boolean,jsonb)')")) is None


@pytest.fixture
def snapshot_boundary(serving):
    from scripts.provision_serving import provision
    from app.models import Trip,Driver,Fleet
    from app.models.road import RoadJourney
    owner,runtime,login=serving
    command.upgrade(Config('alembic.ini'),'0028_finance_reports')
    now=datetime.utcnow()
    with Session(owner) as db:
        db.execute(text("UPDATE vehicles SET routing_profile='motor_scooter'"))
        foreign=Fleet(id='private-fleet',name='Private fleet',city='Fixture')
        db.add(Driver(id='private-driver',fleet=foreign,driver_code='PRIVATE',full_name='Private driver'))
        db.add(Trip(id='scope-trip',vehicle_id='v',driver_id='d',started_at=now,dest_lat=21.2,dest_lng=72.8))
        db.add(RoadJourney(id='scope-journey',actor_id='u',vehicle_id='v',driver_id='d',fleet_id='f',binding={'context':'scope','trip_id':'scope-trip','trip_destination':[21.2,72.8]},binding_hash='0'*64,state='ready',created_at=now,expires_at=now+timedelta(minutes=5),routes=['x'*1048576]))
        db.commit()
    schema=owner.url.query['options'].split('=',1)[1]
    with owner.begin() as c:provision(c,login,expected_database=owner.url.database,expected_schema=schema,expected_head='0028_finance_reports',apply=True)
    return owner,runtime


def test_snapshot_reassigned_trip_reveals_only_validity(snapshot_boundary):
    from app.services.serving_access import bind_actor
    owner,runtime=snapshot_boundary
    with Session(runtime) as db:
        bind_actor(db,'u','GET:/api/v1/routes/journeys/scope-journey')
        before=db.scalar(text("SELECT road_current_snapshot('scope-journey')"))
        # The old journey must not reveal a newly assigned driver's destination.
        with owner.begin() as c:c.exec_driver_sql("UPDATE trips SET dest_lat=33.123456,dest_lng=44.654321,driver_id='private-driver' WHERE id='scope-trip'")
        after=db.scalar(text("SELECT road_current_snapshot('scope-journey')"))
        assert 'trip' not in after,'Current projection must not expose trip identifiers or coordinates'
        assert before['trip_valid'] and not after['trip_valid']


def test_snapshot_authority_argument_excludes_route_geometry(snapshot_boundary):
    from app.services.serving_access import bind_actor
    owner,runtime=snapshot_boundary
    with owner.begin() as c:
        definition=c.scalar(text("SELECT pg_get_functiondef('road_current(jsonb)'::regprocedure)"))
        c.exec_driver_sql("CREATE OR REPLACE FUNCTION road_current(j jsonb) RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$ SELECT pg_column_size(j)<4096 $$")
    try:
        with Session(runtime) as db:
            bind_actor(db,'u','GET:/api/v1/routes/journeys/scope-journey')
            assert db.scalar(text("SELECT road_current_snapshot('scope-journey')"))['binding_current'],'Authority checks must not receive megabytes of route geometry'
    finally:
        with owner.begin() as c:c.exec_driver_sql(definition)


def test_realtime_snapshot_with_recorded_history_uses_current_restricted_scope(serving):
    from scripts.provision_serving import provision
    from app.models import Telemetry,User
    from app.services.serving_access import bind_actor
    from app.services.live_intelligence import live_map_context
    from app.services.prediction_supervisor import supervise_vehicle
    from app.services.access import assert_vehicle_access
    owner,runtime,login=serving
    command.upgrade(Config('alembic.ini'),'0028_finance_reports')
    now=datetime.utcnow()
    with Session(owner) as db:
        db.add_all([Telemetry(vehicle_id='v',driver_id='d',recorded_at=now-timedelta(seconds=i*5),lat=21.18,lng=72.83,soc=60,current=5,battery_voltage=52,speed=20,temp_max=30,soh=95) for i in range(2000)])
        db.commit()
    schema=owner.url.query['options'].split('=',1)[1]
    with owner.begin() as c:provision(c,login,expected_database=owner.url.database,expected_schema=schema,expected_head='0028_finance_reports',apply=True)
    timings=[]
    def before(c,cursor,sql,params,context,many):context._load_started=time.perf_counter()
    def after(c,cursor,sql,params,context,many):timings.append({'ms':round((time.perf_counter()-context._load_started)*1000,3),'sql':sql[:130]})
    event.listen(runtime,'before_cursor_execute',before);event.listen(runtime,'after_cursor_execute',after)
    try:
        with Session(runtime) as db:
            bind_actor(db,'u','GET:ws-snapshot');user=db.get(User,'u')
            begin=time.perf_counter();data=live_map_context(db,user)
            print('SNAPSHOT_MS',round((time.perf_counter()-begin)*1000,3))
            assert len(data['vehicle_points'])==1
        with Session(runtime) as db:
            bind_actor(db,'u','GET:/api/v1/predictions/v/status');user=db.get(User,'u')
            begin=time.perf_counter();state=supervise_vehicle(db,assert_vehicle_access(db,user,'v'))
            print('STATUS_MS',round((time.perf_counter()-begin)*1000,3));assert not state['can_authorize']
        print('QUERY_TIMINGS',json.dumps(timings))
        with owner.begin() as c:
            c.exec_driver_sql(f'CREATE SEQUENCE {schema}.actor_reads')
            definition=c.scalar(text("SELECT pg_get_functiondef('serving_actor()'::regprocedure)"))
            assert 'SELECT to_jsonb(u)' in definition
            c.exec_driver_sql(definition.replace('SELECT to_jsonb(u)',f"SELECT to_jsonb(u) || jsonb_build_object('_actor_read_probe',nextval('{schema}.actor_reads'))"))
        with Session(runtime) as db:
            bind_actor(db,'u','GET:ws-snapshot')
            assert db.scalar(text("SELECT count(*) FROM telemetry WHERE driver_id='d'"))==2001
            with owner.connect() as c:reads=c.exec_driver_sql(f'SELECT CASE WHEN is_called THEN last_value ELSE 0 END FROM {schema}.actor_reads').scalar()
            print('ACTOR_READS_PER_STATEMENT',reads)
            assert reads==1,'Current authority should be read once per SQL statement, not per telemetry row'
            with owner.begin() as c:
                c.exec_driver_sql("UPDATE users SET role='fleet_operator',driver_id=NULL WHERE id='u'")
                c.exec_driver_sql(f"SELECT setval('{schema}.actor_reads',1,false)")
            assert db.scalar(text("SELECT count(*) FROM telemetry WHERE driver_id='d'"))==2001
            with owner.connect() as c:fleet_reads=c.exec_driver_sql(f'SELECT CASE WHEN is_called THEN last_value ELSE 0 END FROM {schema}.actor_reads').scalar()
            print('FLEET_ACTOR_READS_PER_STATEMENT',fleet_reads)
            assert fleet_reads<=4,'Fleet visibility must be derived per query, not per telemetry row'
            with owner.begin() as c:
                c.exec_driver_sql("INSERT INTO fleets(id,name,city,created_at) VALUES('moved-fleet','Moved','Fixture',now())")
                c.exec_driver_sql("UPDATE vehicles SET fleet_id='moved-fleet' WHERE id='v'")
            assert db.scalar(text("SELECT count(*) FROM telemetry WHERE driver_id='d'"))==0
            with owner.begin() as c:c.exec_driver_sql("UPDATE vehicles SET fleet_id='f' WHERE id='v'")
            with owner.begin() as c:c.exec_driver_sql("UPDATE users SET is_active=false WHERE id='u'")
            assert db.scalar(text("SELECT count(*) FROM telemetry WHERE driver_id='d'"))==0
    finally:
        event.remove(runtime,'before_cursor_execute',before);event.remove(runtime,'after_cursor_execute',after)
