"""Real restricted LOGIN tests; empty SELECT success is not a positive proof."""
from secrets import token_urlsafe
from uuid import uuid4
import json
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from test_voice_pilot_postgres_migration import migration_db as migration_db, _seed_operational, _seed_finance_corrections


@pytest.fixture
def serving(migration_db):
    from scripts.provision_serving import provision

    owner = migration_db
    command.upgrade(Config("alembic.ini"), "0018_finance_charging_costs")
    name = "serving_" + uuid4().hex
    password = token_urlsafe(32)
    runtime = create_engine(owner.url.set(username=name, password=password), pool_size=1, max_overflow=0)
    try:
        with owner.begin() as c:
            _seed_operational(c, nullable=False)
            _seed_finance_corrections(c)
            # The deployed business owner key is the Driver ID, not User ID.
            c.exec_driver_sql("UPDATE finance_expenses SET owner_key='d'")
            assert c.scalar(text("SELECT count(*) FROM pg_class WHERE relnamespace=current_schema()::regnamespace AND relkind='r'")) == 47
            # Local migrations naturally enable 17 tables. Reproduce the exact
            # observed production catalogue (including RLS on alembic_version),
            # not a guessed 41-table subset or the weaker stage shape.
            observed = json.loads(Path(__file__).with_name('fixtures').joinpath('production_0018_rls_catalogue.json').read_text())
            assert c.scalar(text("SELECT count(*) FROM pg_class WHERE relnamespace=current_schema()::regnamespace AND relkind='r' AND relrowsecurity")) == 17
            actual = set(c.execute(text("SELECT relname FROM pg_class WHERE relnamespace=current_schema()::regnamespace AND relkind='r'")).scalars())
            assert actual == {row['table_name'] for row in observed['tables']}
            for row in observed['tables']:
                c.exec_driver_sql(f'ALTER TABLE "{row["table_name"]}" {"ENABLE" if row["rls"] else "DISABLE"} ROW LEVEL SECURITY')
            assert c.scalar(text("SELECT count(*) FROM pg_class WHERE relnamespace=current_schema()::regnamespace AND relkind='r' AND relrowsecurity")) == 41
            assert c.scalar(text("SELECT count(*) FROM pg_policy p JOIN pg_class c ON c.oid=p.polrelid WHERE c.relnamespace=current_schema()::regnamespace")) == 0
            c.exec_driver_sql("INSERT INTO users(id,email,full_name,role,auth_provider,is_active,created_at,updated_at) VALUES ('other','other@pg.invalid','Other','driver','password',true,now(),now())")
            c.exec_driver_sql(f"CREATE ROLE {name} LOGIN NOINHERIT PASSWORD '{password}'")
            provision(c, name, expected_database=owner.url.database, expected_schema=c.scalar(text("SELECT current_schema()")), expected_head="0018_finance_charging_costs", apply=True)
        yield owner, runtime, name
    finally:
        runtime.dispose()
        with owner.begin() as c:
            if c.scalar(text("SELECT EXISTS(SELECT FROM pg_roles WHERE rolname=:name)"), {"name": name}):
                c.exec_driver_sql(f"DROP OWNED BY {name}")
                c.exec_driver_sql(f"DROP ROLE {name}")


def test_real_login_scope_survives_commit_but_not_pool_reuse(serving):
    from app.services.serving_access import bind_actor

    _, runtime, _ = serving
    with Session(runtime) as db:
        assert db.scalar(text("SELECT count(*) FROM users")) == 0
        bind_actor(db, "u", "GET:/api/v1/mobile/me")
        assert db.scalar(text("SELECT email FROM users")) == "migration@example.test"
        assert db.scalar(text("SELECT count(*) FROM finance_charging_costs")) == 2
        db.commit()
        assert db.scalar(text("SELECT count(*) FROM finance_expenses")) == 2
        db.rollback()
        assert db.scalar(text("SELECT count(*) FROM users")) == 1
    with Session(runtime) as db:
        assert db.scalar(text("SELECT count(*) FROM users")) == 0
        bind_actor(db, "other", "GET:/api/v1/mobile/me")
        assert db.scalar(text("SELECT email FROM users")) == "other@pg.invalid"
        assert db.scalar(text("SELECT count(*) FROM finance_charging_costs")) == 0
        with pytest.raises(ValueError, match="immutable"):
            bind_actor(db, "u", "GET:/api/v1/mobile/me")


def test_protected_identity_and_destructive_rights_denied(serving):
    from app.services.serving_access import bind_actor

    owner, runtime, _ = serving
    for sql in ["UPDATE users SET role='trickee_admin' WHERE id='u'", "UPDATE finance_expenses SET created_by='other' WHERE id='expense-2'", "TRUNCATE finance_expenses", "CREATE TABLE escape(id int)", "SELECT * FROM alembic_version", "SET ROLE postgres", "ALTER TABLE users OWNER TO CURRENT_USER", "GRANT postgres TO CURRENT_USER"]:
        with Session(runtime) as db:
            bind_actor(db, "u", "POST:/api/v1/mobile/finance/expenses")
            with pytest.raises(DBAPIError):
                db.execute(text(sql))
                db.commit()
    with owner.connect() as c:
        assert c.scalar(text("SELECT role FROM users WHERE id='u'")) == "driver"
        assert c.scalar(text("SELECT count(*) FROM finance_expenses")) == 2


def test_positive_durable_mobile_write_and_subject_mutation_denial(serving):
    from app.services.serving_access import bind_actor

    owner, runtime, _ = serving
    with Session(runtime) as db:
        bind_actor(db, "u", "POST:/api/v1/mobile/issues")
        db.execute(text("INSERT INTO mobile_issue_events(id,user_id,driver_id,vehicle_id,issue_type,message,status,created_at,updated_at) VALUES('issue','u','d','v','other','fixture','open',now(),now())"))
        db.commit()
    with owner.connect() as c:
        assert c.scalar(text("SELECT user_id FROM mobile_issue_events WHERE id='issue'")) == "u"
    with Session(runtime) as db:
        bind_actor(db, "u", "POST:/api/v1/mobile/issues")
        with pytest.raises(DBAPIError):
            db.execute(text("UPDATE mobile_issue_events SET user_id='other' WHERE id='issue'"))
            db.commit()


def test_http_auth_refresh_and_public_request_under_actual_restricted_login(serving, monkeypatch):
    from fastapi.testclient import TestClient
    from app.database import get_db
    from app.config import get_settings
    from app.services.auth import hash_password
    monkeypatch.setenv('SUPABASE_URL', '')
    get_settings.cache_clear()
    from app.main import app

    owner, runtime, _ = serving
    monkeypatch.setenv("AUTH_REQUIRED_PROVIDER", "any")
    monkeypatch.setenv("LEGACY_AUTH_ENABLED", "true")
    get_settings.cache_clear()
    with owner.begin() as c:
        c.execute(text("UPDATE users SET email='migration@example.com',password_hash=:p WHERE id='u'"), {"p": hash_password("test-password")})
    def database():
        with Session(runtime) as db:
            yield db
    app.dependency_overrides[get_db] = database
    monkeypatch.setattr("app.routers.auth.verify_google_id_token", lambda _: {"sub": "google-u", "email": "migration@example.com", "email_verified": True})
    try:
        with TestClient(app) as client:
            bad = client.post("/api/v1/auth/login", json={"email": "migration@example.com", "password": "wrong"})
            assert bad.status_code == 401, bad.text
            login = client.post("/api/v1/auth/login", json={"email": "migration@example.com", "password": "test-password"})
            assert login.status_code == 200, login.text
            access = login.json()["data"]["access_token"]
            me = client.get("/api/v1/auth/me", headers={"Authorization": "Bearer " + access})
            assert me.status_code == 200 and me.json()["data"]["id"] == "u"
            options = client.get("/api/v1/auth/signup-options")
            assert options.status_code == 200 and options.json()["data"]["vehicles"][0]["vehicle_code"] == "EV"
            request = client.post("/api/v1/auth/access-request", json={"email": "new@example.com", "full_name": "Pending", "requested_role": "trickee_admin", "supabase_user_id": "forged"})
            assert request.status_code == 200, request.text
            google = client.post("/api/v1/auth/google-login", json={"id_token": "verified-by-provider"})
            assert google.status_code == 200, google.text
            refresh = google.json()["data"]["refresh_token"]
            rotated = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh})
            assert rotated.status_code == 200, rotated.text
            assert client.post("/api/v1/auth/refresh", json={"refresh_token": refresh}).status_code == 401
            new = rotated.json()["data"]["refresh_token"]
            assert client.post("/api/v1/auth/logout", json={"refresh_token": new}).json()["data"]["refresh_token_revoked"] is True
            assert client.post("/api/v1/auth/refresh", json={"refresh_token": new}).status_code == 401
            # SDK certificate/revocation refresh belongs only to explicit sign-in
            # exchanges. Every bearer path through the real HTTP dependency must
            # remain independent of Google/Firebase SDK network verification.
            def forbidden(*args, **kwargs):
                pytest.fail('Provider SDK called from bearer verification')
            monkeypatch.setattr('app.routers.auth.verify_google_id_token', forbidden)
            monkeypatch.setattr('app.routers.auth.verify_firebase_id_token', forbidden)
            monkeypatch.setattr('app.services.google_oauth.verify_google_id_token', forbidden)
            monkeypatch.setattr('app.services.firebase_service.verify_firebase_id_token', forbidden)
            from app.services import auth as auth_service
            for provider in ('google','firebase'):
                app_token=auth_service.create_access_token({'sub':'u','auth_provider':provider})
                assert client.get('/api/v1/auth/me',headers={'Authorization':'Bearer '+app_token}).status_code == 200
            from test_auth_supabase import _supabase_es256_token
            import time
            monkeypatch.setenv('SUPABASE_URL','https://prepared.invalid')
            get_settings.cache_clear()
            remote_token, key = _supabase_es256_token('supabase-u','migration@example.com','https://prepared.invalid/auth/v1','prepared')
            auth_service._JWKS_CACHE['https://prepared.invalid/auth/v1/.well-known/jwks.json']=(time.time()+60,{'keys':[key]})
            remote=client.get('/api/v1/auth/me',headers={'Authorization':'Bearer '+remote_token})
            assert remote.status_code == 200 and remote.json()['data']['id']=='u', remote.text
        with owner.connect() as c:
            assert c.scalar(text("SELECT supabase_user_id FROM access_requests WHERE email='new@example.com'")) is None
            assert c.scalar(text("SELECT count(*) FROM users WHERE email='new@example.com'")) == 0
            assert c.scalar(text("SELECT google_sub FROM users WHERE id='u'")) == "google-u"
    finally:
        app.dependency_overrides.clear()
        from app.services import auth as auth_service
        auth_service._JWKS_CACHE.clear()
        get_settings.cache_clear()


def test_decision_delivery_fresh_sessions_keep_scope(serving):
    from types import SimpleNamespace
    from app.services.serving_access import bind_actor
    from app.services.decision_latency import register_decision_delivery

    _, runtime, _ = serving
    request = SimpleNamespace(state=SimpleNamespace())
    with Session(runtime) as db:
        bind_actor(db, "u", "POST:/api/v1/routes/score")
        register_decision_delivery(request, db, lambda audit, issued, expires: audit.execute(text("INSERT INTO security_events(id,user_id,event_type,created_at) VALUES('delivery','u','delivery',now())")), verify=lambda audit: {"visible": audit.scalar(text("SELECT count(*) FROM users"))})
    assert request.state.decision_verify() == {"visible": 1}
    request.state.decision_delivered(None, None)
    with Session(runtime) as db:
        bind_actor(db, "u", "GET:/api/v1/auth/me")
        assert db.scalar(text("SELECT count(*) FROM security_events WHERE id='delivery'")) == 1


def test_ws_ticket_and_push_fresh_sessions_revalidate_actual_actor(serving, monkeypatch):
    from app.routers import ws
    from app.services.ws_manager import ConnectionScope, manager
    from app.services.auth import create_access_token
    from sqlalchemy.orm import sessionmaker

    owner, runtime, _ = serving
    monkeypatch.setattr(ws, "SessionLocal", sessionmaker(bind=runtime))
    monkeypatch.setattr("app.services.ws_manager.SessionLocal", sessionmaker(bind=runtime))
    ticket = create_access_token({"sub": "u", "purpose": "ws_live_map"})
    assert ws._get_user_from_ticket(ticket).id == "u"
    scope = ConnectionScope("u", "driver", "f", "d")
    point = {"driver_id": "d", "fleet_id": "f", "vehicle_id": "v"}
    assert manager._current_point_scopes([(None, scope)], point) == {"u": ("driver", "f", "d")}
    with owner.begin() as c:
        c.exec_driver_sql("UPDATE users SET is_active=false WHERE id='u'")
    assert ws._get_user_from_ticket(ticket) is None
    assert manager._current_point_scopes([(None, scope)], point) == {}


def test_monotone_partner_target_does_not_expand_after_commit(serving):
    from app.services.serving_access import bind_actor, narrow_scope
    owner, runtime, _ = serving
    with owner.begin() as c:
        c.exec_driver_sql("INSERT INTO users(id,email,full_name,role,auth_provider,is_active,created_at,updated_at) VALUES('member','member@local.invalid','Member','finance_partner','google',true,now(),now())")
        c.exec_driver_sql("INSERT INTO finance_partners(id,name,timezone,is_active,created_at) VALUES('p2','Other','Asia/Kolkata',true,now())")
        c.exec_driver_sql("INSERT INTO finance_partner_memberships(id,partner_id,user_id,is_active,created_at) VALUES('m1','p','member',true,now()),('m2','p2','member',true,now())")
    with Session(runtime) as db:
        bind_actor(db, 'member', 'GET:/api/v1/finance/partners')
        assert db.execute(text('SELECT id FROM finance_partners ORDER BY id')).scalars().all() == ['p','p2']
        narrow_scope(db, partner='p')
        assert db.execute(text('SELECT id FROM finance_partners')).scalars().all() == ['p']
        db.commit()
        assert db.execute(text('SELECT id FROM finance_partners')).scalars().all() == ['p']
        with pytest.raises(ValueError, match='immutable'):
            narrow_scope(db, partner='p2')
        with pytest.raises(DBAPIError):
            db.execute(text("UPDATE finance_partner_memberships SET is_active=false WHERE id='m1'"))


def test_driver_trip_gets_bounded_projection_without_raw_source_history(serving):
    from datetime import datetime, timedelta
    from app.services.serving_access import bind_actor
    from app.services.finance_metrics import accepted_events
    from app.services.finance_access import FinanceScope
    from test_voice_pilot_postgres_migration import _insert

    owner, runtime, _ = serving
    start = datetime(2026, 12, 1, 1)
    end = start+timedelta(minutes=30)
    with owner.begin() as c:
        c.exec_driver_sql("UPDATE finance_assets SET enrolled_at='2026-01-01' WHERE id='a'")
        _insert(c, 'mobile_trip_sessions', id='trip', user_id='u', driver_id='d', vehicle_id='v', started_at=start, ended_at=end, status='completed', confidence=1, source='action_button', created_at=end, updated_at=end)
        _insert(c, 'finance_earnings_outbox', id='job', partner_id='p', asset_id='a', data_tag='finance', source='fixture', origin='mobile_session', origin_id='trip', completed_at=end, status='queued', created_at=end, next_attempt_at=end, attempt_count=0, driver_verified=True)
        _insert(c, 'finance_ingest_batches', id='batch', partner_id='p', data_tag='finance', source='fixture', mapping_version='v1', payload_hash='hash', summary={}, created_at=end)
        for n in range(6):
            _insert(c, 'finance_telemetry_events', id=f'event{n}', partner_id='p', asset_id='a', data_tag='finance', batch_id='batch', event_key=f'key{n}', payload_hash=f'hash{n}', raw_hash=f'hash{n}', mapping_snapshot={}, revision=1, event_at=start+timedelta(minutes=6*n), received_at=end, values={'odometer_km': n, 'current': 4, 'battery_voltage': 52, 'charge_plug': False, 'lat': 21}, issues=[], raw_payload={'private': 'not_projected'}, created_at=end)
    with Session(runtime) as db:
        bind_actor(db, 'u', 'POST:/api/v1/mobile/finance/economics/trips/trip/statement', partner='p', asset='a')
        assert db.scalar(text('SELECT count(*) FROM finance_telemetry_events')) == 0
        rows = accepted_events(db, FinanceScope('u','p'), 'a', trip_id='trip')
        assert len(rows) == 6
        assert rows[0].values == {'odometer_km': 0, 'current': 4, 'battery_voltage': 52, 'charge_plug': False}
        assert all(not hasattr(row, 'raw_payload') for row in rows)
    with Session(runtime) as db:
        bind_actor(db, 'other', 'POST:/api/v1/mobile/finance/economics/trips/trip/statement')
        assert accepted_events(db, FinanceScope('other','p'), 'a', trip_id='trip') == []


def test_legacy_grants_reconcile_only_named_role_and_failed_apply_rolls_back(serving):
    from scripts.provision_serving import provision
    owner, _, login = serving
    schema=owner.url.query['options'].split('=',1)[1]
    other='unrelated_'+uuid4().hex
    try:
        with owner.begin() as c:
            c.exec_driver_sql(f'CREATE ROLE {other} NOLOGIN')
            c.exec_driver_sql(f'GRANT SELECT ON finance_assets TO {other}')
            c.exec_driver_sql(f'GRANT SELECT,INSERT,UPDATE,DELETE ON ALL TABLES IN SCHEMA "{schema}" TO {login}')
            c.exec_driver_sql('GRANT DELETE ON finance_assets TO PUBLIC')
            before=c.scalar(text("SELECT relacl::text FROM pg_class WHERE oid='finance_assets'::regclass"))
            with pytest.raises(ValueError,match='destructive'):
                provision(c,login,expected_database=owner.url.database,expected_schema=schema,expected_head='0018_finance_charging_costs',apply=True,reconcile_legacy=True)
            assert c.scalar(text("SELECT relacl::text FROM pg_class WHERE oid='finance_assets'::regclass")) == before
            c.exec_driver_sql('REVOKE DELETE ON finance_assets FROM PUBLIC')
            provision(c,login,expected_database=owner.url.database,expected_schema=schema,expected_head='0018_finance_charging_costs',apply=True,reconcile_legacy=True)
            assert not c.scalar(text("SELECT has_table_privilege(:r,'finance_assets','DELETE')"),{'r':login})
            assert c.scalar(text("SELECT has_table_privilege(:r,'finance_assets','SELECT')"),{'r':other})
            assert not c.scalar(text("SELECT has_table_privilege(:r,'alembic_version','SELECT')"),{'r':login})
    finally:
        with owner.begin() as c:
            if c.scalar(text('SELECT EXISTS(SELECT FROM pg_roles WHERE rolname=:r)'),{'r':other}):
                c.exec_driver_sql(f'DROP OWNED BY {other}')
                c.exec_driver_sql(f'DROP ROLE {other}')


def test_actor_without_operation_context_has_no_read_authority(serving):
    from app.services.serving_access import ServingScope, bind_scope
    _,runtime,_=serving
    with Session(runtime) as db:
        bind_scope(db,ServingScope(actor='u'))
        assert db.scalar(text('SELECT count(*) FROM users'))==0
        assert db.scalar(text('SELECT count(*) FROM finance_charging_costs'))==0


def _acl_snapshot(c):
    queries=[
      "SELECT oid,nspacl::text FROM pg_namespace WHERE oid=current_schema()::regnamespace",
      "SELECT oid,datacl::text FROM pg_database WHERE datname=current_database()",
      "SELECT defaclrole,defaclnamespace,defaclobjtype,defaclacl::text FROM pg_default_acl WHERE defaclnamespace IN (0,current_schema()::regnamespace) ORDER BY 1,2,3",
      "SELECT oid,relacl::text,relrowsecurity FROM pg_class WHERE relnamespace=current_schema()::regnamespace ORDER BY oid",
      "SELECT a.attrelid,a.attnum,a.attacl::text FROM pg_attribute a JOIN pg_class c ON c.oid=a.attrelid WHERE c.relnamespace=current_schema()::regnamespace ORDER BY 1,2",
      "SELECT oid,proacl::text,md5(pg_get_functiondef(oid)) FROM pg_proc WHERE pronamespace=current_schema()::regnamespace ORDER BY oid",
      "SELECT p.oid,p.polroles::text,pg_get_expr(p.polqual,p.polrelid),pg_get_expr(p.polwithcheck,p.polrelid) FROM pg_policy p JOIN pg_class c ON c.oid=p.polrelid WHERE c.relnamespace=current_schema()::regnamespace ORDER BY p.oid"]
    return [c.execute(text(q)).all() for q in queries]


@pytest.mark.parametrize('form',['column','routine'])
def test_column_and_routine_grant_options_reject_atomically_then_cannot_propagate(serving,form):
    from scripts.provision_serving import provision
    owner,runtime,login=serving
    schema=owner.url.query['options'].split('=',1)[1]
    recipient='delegate_'+uuid4().hex
    try:
        with owner.begin() as c:
            c.exec_driver_sql(f'CREATE ROLE {recipient} NOLOGIN')
            grant=f'GRANT SELECT(email) ON users TO {login} WITH GRANT OPTION' if form=='column' else f'GRANT EXECUTE ON FUNCTION serving_signup_options() TO {login} WITH GRANT OPTION'
            c.exec_driver_sql(grant)
            before=_acl_snapshot(c)
            with pytest.raises(ValueError,match='grant|propagat'):
                provision(c,login,expected_database=owner.url.database,expected_schema=schema,expected_head='0018_finance_charging_costs',apply=True)
            assert _acl_snapshot(c)==before
            provision(c,login,expected_database=owner.url.database,expected_schema=schema,expected_head='0018_finance_charging_costs',apply=True,reconcile_legacy=True)
            assert not c.scalar(text("SELECT has_column_privilege(:r,'users','email','SELECT WITH GRANT OPTION')"),{'r':login})
            assert not c.scalar(text("SELECT has_function_privilege(:r,'serving_signup_options()','EXECUTE WITH GRANT OPTION')"),{'r':login})
        with Session(runtime) as db:
            # PostgreSQL may emit a no-privileges-granted warning instead of an
            # exception. Check the recipient's effective rights after commit.
            db.execute(text(f'GRANT SELECT(email) ON users TO {recipient}'))
            db.execute(text(f'GRANT EXECUTE ON FUNCTION serving_signup_options() TO {recipient}'))
            db.commit()
        with owner.connect() as c:
            assert not c.scalar(text("SELECT has_column_privilege(:r,'users','email','SELECT')"),{'r':recipient})
            assert not c.scalar(text("SELECT has_function_privilege(:r,'serving_signup_options()','EXECUTE')"),{'r':recipient})
    finally:
        with owner.begin() as c:
            if c.scalar(text('SELECT EXISTS(SELECT FROM pg_roles WHERE rolname=:r)'),{'r':recipient}):
                c.exec_driver_sql(f'DROP OWNED BY {recipient}')
                c.exec_driver_sql(f'DROP ROLE {recipient}')


def test_legacy_reconcile_does_not_strip_unrelated_routine_grant_options(serving):
    from scripts.provision_serving import provision
    owner,_,login=serving
    with owner.begin() as c:
        c.exec_driver_sql('CREATE FUNCTION external_routine() RETURNS integer LANGUAGE sql IMMUTABLE AS $$ SELECT 1 $$')
        c.exec_driver_sql(f'GRANT EXECUTE ON FUNCTION external_routine() TO {login} WITH GRANT OPTION')
        before=_acl_snapshot(c)
        with pytest.raises(ValueError,match='grant|propagat|supported'):
            provision(c,login,expected_database=owner.url.database,expected_schema=owner.url.query['options'].split('=',1)[1],expected_head='0018_finance_charging_costs',apply=True,reconcile_legacy=True)
        assert _acl_snapshot(c)==before


@pytest.mark.parametrize('privilege',['USAGE','SELECT','UPDATE'])
def test_sequence_grant_options_reject_atomically_then_cannot_propagate(serving,privilege):
    from scripts.provision_serving import provision
    owner,runtime,login=serving
    schema=owner.url.query['options'].split('=',1)[1]
    recipient,unrelated='delegate_'+uuid4().hex,'untouched_'+uuid4().hex
    try:
        with owner.begin() as c:
            c.exec_driver_sql(f'CREATE ROLE {recipient} NOLOGIN')
            c.exec_driver_sql(f'CREATE ROLE {unrelated} NOLOGIN')
            # An allowed table's dependent sequence receives ordinary USAGE
            # again on installation; that plain grant cannot remove old WGO.
            c.exec_driver_sql('CREATE SEQUENCE serving_sequence_probe OWNED BY users.id')
            c.exec_driver_sql(f'GRANT {privilege} ON SEQUENCE serving_sequence_probe TO {login} WITH GRANT OPTION')
            c.exec_driver_sql(f'GRANT SELECT ON SEQUENCE serving_sequence_probe TO {unrelated}')
            before=_acl_snapshot(c)
            with pytest.raises(ValueError,match='grant|propagat'):
                provision(c,login,expected_database=owner.url.database,expected_schema=schema,expected_head='0018_finance_charging_costs',apply=True)
            assert _acl_snapshot(c)==before
            provision(c,login,expected_database=owner.url.database,expected_schema=schema,expected_head='0018_finance_charging_costs',apply=True,reconcile_legacy=True)
            assert not c.scalar(text("SELECT has_sequence_privilege(:r,'serving_sequence_probe','USAGE WITH GRANT OPTION,SELECT WITH GRANT OPTION,UPDATE WITH GRANT OPTION')"),{'r':login})
            assert c.scalar(text("SELECT has_sequence_privilege(:r,'serving_sequence_probe','SELECT')"),{'r':unrelated})
        with Session(runtime) as db:
            assert db.scalar(text('SELECT current_user'))==login
            assert db.scalar(text("SELECT nextval('serving_sequence_probe')"))==1
            # PostgreSQL can warn instead of raising for an onward GRANT.
            db.execute(text(f'GRANT ALL ON SEQUENCE serving_sequence_probe TO {recipient}'))
            db.commit()
        with owner.connect() as c:
            assert not c.scalar(text("SELECT has_sequence_privilege(:r,'serving_sequence_probe','USAGE,SELECT,UPDATE')"),{'r':recipient})
    finally:
        with owner.begin() as c:
            for name in (recipient,unrelated):
                if c.scalar(text('SELECT EXISTS(SELECT FROM pg_roles WHERE rolname=:r)'),{'r':name}):
                    c.exec_driver_sql(f'DROP OWNED BY {name}')
                    c.exec_driver_sql(f'DROP ROLE {name}')
