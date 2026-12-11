"""Actual restricted LOGIN proof for 0028 opt-in and the separate mail worker."""
from datetime import datetime,timedelta
from secrets import token_urlsafe
from uuid import uuid4
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine,text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session
from test_serving_access import serving as serving
from test_voice_pilot_postgres_migration import migration_db as migration_db


def test_current_member_optin_and_tenant_only_mail_worker(serving,monkeypatch):
    from app.config import get_settings
    monkeypatch.setenv("FINANCE_ENABLED","true");get_settings.cache_clear()
    from scripts.provision_serving import provision
    from scripts.provision_finance_reports import provision as install_reports
    from app.models import User
    from app.models.finance import FinancePartner,FinanceMembership,FinanceAsset
    from app.services.serving_access import bind_actor
    from app.services.finance_reports import configure_subscription,deliver_due
    owner,runtime,api_login=serving
    command.upgrade(Config("alembic.ini"),"0028_finance_reports")
    with Session(owner) as db:
        db.add_all([FinancePartner(id="mail-own",name="Own company"),FinancePartner(id="mail-other",name="Other company"),User(id="mail-member",email="member@mail.invalid",full_name="Member",role="finance_partner")]);db.flush()
        db.add_all([FinanceMembership(partner_id="mail-own",user_id="mail-member"),FinanceAsset(partner_id="mail-own",source="test",external_asset_id="own-asset"),FinanceAsset(partner_id="mail-other",source="test",external_asset_id="foreign-asset")]);db.commit()
    schema=owner.url.query["options"].split("=",1)[1]
    with owner.begin() as c:
        provision(c,api_login,expected_database=owner.url.database,expected_schema=schema,expected_head="0028_finance_reports",apply=True)
    with Session(runtime) as db:
        bind_actor(db,"mail-member","PUT:/api/v1/finance/reports/subscription")
        user=db.get(User,"mail-member")
        configure_subscription(db,user,"mail-own",True,"daily");db.commit()
        assert db.scalar(text("SELECT count(*) FROM finance_report_subscriptions"))==1
        with pytest.raises(DBAPIError):
            db.execute(text("UPDATE finance_report_subscriptions SET partner_id='mail-other'"));db.commit()
        db.rollback()
        with pytest.raises(DBAPIError):
            db.execute(text("SELECT * FROM finance_report_deliveries"))
        db.rollback()
    worker="report_"+uuid4().hex
    password=token_urlsafe(32)
    mail=create_engine(owner.url.set(username=worker,password=password),hide_parameters=True)
    try:
        with owner.begin() as c:
            c.exec_driver_sql(f"CREATE ROLE {worker} LOGIN NOINHERIT PASSWORD '{password}'")
            preview=install_reports(c,worker,"mail-own",expected_database=owner.url.database,expected_schema=schema)
            assert preview['inserts']==['finance_ingest_batches','finance_report_deliveries']
            install_reports(c,worker,"mail-own",expected_database=owner.url.database,expected_schema=schema,apply=True)
        sent=[]
        def sender(payload,key):
            sent.append((payload,key));return {"email_status":"sent"}
        now=datetime(2026,12,9,6)
        with Session(mail) as db:
            assert set(db.scalars(text("SELECT external_asset_id FROM finance_assets")))=={"own-asset"}
            for sql in ("SELECT password_hash FROM users","UPDATE finance_report_subscriptions SET enabled=true","UPDATE vehicles SET safety_hold_reason=NULL"):
                with pytest.raises(DBAPIError):db.execute(text(sql))
                db.rollback()
            assert deliver_due(db,now=now,sender=sender,partner_id="mail-own")==[{"status":"sent"}]
            assert sent[0][0]["to"]==["member@mail.invalid"]
            assert deliver_due(db,now=now,sender=sender,partner_id="mail-own")==[]
            with pytest.raises(DBAPIError):
                db.execute(text("INSERT INTO finance_ingest_batches(id,partner_id,source,mapping_version,payload_hash,imported_by,summary,created_at) VALUES ('bad-mail-source','mail-own','finance-emi-statement','x','x','mail-member','{}',CURRENT_TIMESTAMP)"))
            db.rollback()
        with Session(runtime) as db:
            from app.services.finance_reports import delivery_history
            bind_actor(db,'mail-member','GET:/api/v1/finance/reports/deliveries')
            assert db.scalar(text("SELECT count(*) FROM finance_ingest_batches WHERE source='finance-report-payload'"))==0
            assert len(delivery_history(db,db.get(User,'mail-member'),'mail-own'))==1
            assert db.scalar(text("SELECT serving_report_deliveries('mail-other')"))==[]
        with owner.begin() as c:c.execute(text("UPDATE finance_partner_memberships SET is_active=false WHERE partner_id='mail-own'"))
        with Session(mail) as db:
            assert db.scalar(text("SELECT count(*) FROM users"))==0
            assert deliver_due(db,now=now+timedelta(days=1),sender=sender,partner_id="mail-own")==[]
        assert len(sent)==1
    finally:
        mail.dispose()
        with owner.begin() as c:
            c.exec_driver_sql(f"DROP OWNED BY {worker}");c.exec_driver_sql(f"DROP ROLE {worker}")


def test_restricted_driver_history_requires_exact_active_simulated_assignment(serving):
    from scripts.provision_serving import provision
    from app.models.finance import FinanceDailyMetric,FinanceAsset
    from app.services.serving_access import bind_actor
    from datetime import date
    owner,runtime,login=serving
    command.upgrade(Config("alembic.ini"),"0028_finance_reports")
    with Session(owner) as db:
        asset=db.get(FinanceAsset,"a")
        from app.services.oem_analytics import VERSION
        asset.mapping={"oem_history":{"simulated_driver_id":"d","projection_version":"oem-v1:test","as_of":"2026-11-02T00:00:00Z"}}
        other=FinanceAsset(id="history-other",partner_id="p",source="test",external_asset_id="other")
        db.add(other);db.flush()
        for asset_id in ("a",other.id):
            db.add(FinanceDailyMetric(partner_id="p",asset_id=asset_id,local_date=date(2026,11,1),version="oem-v1:test",input_hash="x",payload={"distance_km":10,"as_of":"2026-11-02T00:00:00Z","calculation_version":VERSION,"fields":{},"series":{"speed":[{"time":"2026-11-01T00:00:00Z","value":10}]}}))
        db.commit()
    schema=owner.url.query["options"].split("=",1)[1]
    with owner.begin() as c:provision(c,login,expected_database=owner.url.database,expected_schema=schema,expected_head="0028_finance_reports",apply=True)
    with Session(runtime) as db:
        bind_actor(db,"u","GET:/api/v1/mobile/finance/history")
        assert list(db.scalars(text("SELECT asset_id FROM finance_daily_metrics")))==["a"]
        from app.services.oem_analytics import portfolio_history
        from app.services.finance_access import FinanceScope
        data=portfolio_history(db,FinanceScope("u","p"),date(2026,11,1),date(2026,11,1))
        assert data["distance_km"]==10 and data["total_assets"]==1 and data["assets"][0]["series"]=={}
    with owner.begin() as c:c.execute(text("UPDATE finance_assets SET enrollment_active=false WHERE id='a'"))
    with Session(runtime) as db:
        bind_actor(db,"u","GET:/api/v1/mobile/finance/history")
        assert db.scalar(text("SELECT count(*) FROM finance_daily_metrics"))==0


def test_real_serving_login_imports_and_reads_only_own_emi_statement(serving,monkeypatch):
    from app.config import get_settings
    monkeypatch.setenv("FINANCE_ENABLED","true");get_settings.cache_clear()
    from scripts.provision_serving import provision
    from app.models import User
    from app.models.finance import FinanceMembership
    from app.services.serving_access import bind_actor
    from app.services.finance_emi import import_statement,attention
    from test_finance_emi import request,NOW
    from types import SimpleNamespace
    owner,runtime,login=serving
    command.upgrade(Config("alembic.ini"),"0028_finance_reports")
    with Session(owner) as db:
        db.add_all([User(id="emi-admin",email="admin@emi.invalid",role="trickee_admin",full_name="Admin"),User(id="emi-member",email="member@emi.invalid",role="finance_partner",full_name="Member")]);db.flush()
        db.add(FinanceMembership(partner_id="p",user_id="emi-member"));db.commit()
    schema=owner.url.query["options"].split("=",1)[1]
    with owner.begin() as c:provision(c,login,expected_database=owner.url.database,expected_schema=schema,expected_head="0028_finance_reports",apply=True)
    with Session(runtime) as db:
        bind_actor(db,"emi-admin","POST:/api/v1/admin/finance/emi/import")
        payload=request(SimpleNamespace(id="p"),SimpleNamespace(id="a"))
        assert import_statement(db,db.get(User,"emi-admin"),payload,apply=True,now=NOW)["applied"]
    with Session(runtime) as db:
        bind_actor(db,"emi-member","GET:/api/v1/finance/emi/attention")
        assert attention(db,"p",cutoff=NOW+timedelta(seconds=1))["items"][0]["outstanding"]=="800"
        assert db.scalar(text("SELECT count(*) FROM finance_ingest_batches WHERE partner_id<>'p'"))==0
    with owner.begin() as c:c.execute(text("UPDATE finance_partner_memberships SET is_active=false WHERE user_id='emi-member'"))
    with Session(runtime) as db:
        bind_actor(db,"emi-member","GET:/api/v1/finance/emi/attention")
        assert db.scalar(text("SELECT count(*) FROM finance_ingest_batches"))==0
