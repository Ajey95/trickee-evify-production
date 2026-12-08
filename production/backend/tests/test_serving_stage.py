from secrets import token_urlsafe
from uuid import uuid4

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine,text
from sqlalchemy.orm import Session
from sqlalchemy.exc import DBAPIError
import pytest
from test_voice_pilot_postgres_migration import migration_db as migration_db, _seed_operational,_seed_finance_corrections


def test_populated_0014_stage_nonowner_writes_and_forward_role_reprovision(migration_db):
    from scripts.provision_serving import provision
    from app.services.serving_access import bind_actor
    owner=migration_db
    cfg=Config('alembic.ini')
    command.upgrade(cfg,'0014_prediction_supervisor')
    name,password='stage_'+uuid4().hex,token_urlsafe(32)
    runtime=create_engine(owner.url.set(username=name,password=password))
    schema=owner.url.query['options'].split('=',1)[1]
    try:
        with owner.begin() as c:
            _seed_operational(c,nullable=True)
            assert c.scalar(text("SELECT count(*) FROM pg_class WHERE relnamespace=current_schema()::regnamespace AND relkind='r'"))==29
            assert c.scalar(text("SELECT count(*) FROM pg_class WHERE relnamespace=current_schema()::regnamespace AND relkind='r' AND relrowsecurity"))==0
            c.exec_driver_sql(f"CREATE ROLE {name} LOGIN NOINHERIT PASSWORD '{password}'")
            plan=provision(c,name,expected_database=owner.url.database,expected_schema=schema,expected_head='0014_prediction_supervisor')
            assert plan['apply'] is False
            assert not c.scalar(text("SELECT has_table_privilege(:r,'users','SELECT')"),{'r':name})
            provision(c,name,expected_database=owner.url.database,expected_schema=schema,expected_head='0014_prediction_supervisor',apply=True)
        with Session(runtime) as db:
            bind_actor(db,'u','POST:/api/v1/mobile/issues')
            assert db.scalar(text('SELECT count(*) FROM users'))==1
            db.execute(text("INSERT INTO mobile_issue_events(id,user_id,driver_id,vehicle_id,issue_type,message,status,created_at,updated_at) VALUES('stage-issue','u','d','v','other','stage fixture','open',now(),now())"))
            db.commit()
        command.upgrade(cfg,'head')
        with owner.begin() as c:
            _seed_finance_corrections(c)
            c.exec_driver_sql("UPDATE finance_expenses SET owner_key='d'")
            provision(c,name,expected_database=owner.url.database,expected_schema=schema,expected_head='0026_programme_statement_clock',apply=True)
            c.exec_driver_sql("INSERT INTO users(id,email,full_name,role,auth_provider,is_active,created_at,updated_at) VALUES('admin','safety@local.invalid','Admin','trickee_admin','google',true,now(),now())")
        with Session(runtime) as db:
            bind_actor(db,'u','GET:/api/v1/mobile/finance/economics')
            assert db.scalar(text("SELECT count(*) FROM mobile_issue_events WHERE id='stage-issue'"))==1
            assert db.scalar(text('SELECT count(*) FROM finance_charging_costs'))==2
            assert db.scalar(text('SELECT count(*) FROM finance_expenses'))==2
            assert not db.scalar(text("SELECT has_table_privilege(current_user,'finance_planning_revisions','SELECT')"))
        with Session(runtime) as db:
            bind_actor(db,'admin','PATCH:/api/v1/vehicles/v')
            with pytest.raises(DBAPIError):
                db.execute(text("UPDATE vehicles SET safety_hold_reason=NULL WHERE id='v'"));db.commit()
        with Session(runtime) as db:
            bind_actor(db,'admin','POST:/api/v1/predictions/v/safety-hold/clear')
            db.execute(text("UPDATE vehicles SET safety_hold_reason=NULL,safety_hold_at=NULL,safety_reviewed_at=now(),safety_revision=5 WHERE id='v'"));db.commit()
        with owner.connect() as c:
            assert c.execute(text("SELECT safety_hold_reason,safety_revision FROM vehicles WHERE id='v'")).one()==(None,5)
    finally:
        runtime.dispose()
        with owner.begin() as c:
            if c.scalar(text('SELECT EXISTS(SELECT FROM pg_roles WHERE rolname=:r)'),{'r':name}):
                c.exec_driver_sql(f'DROP OWNED BY {name}')
                c.exec_driver_sql(f'DROP ROLE {name}')
