"""Rehearse forward upgrades in private schemas in a disposable local database."""
from datetime import datetime, timezone
from decimal import Decimal
import os
from uuid import uuid4

from alembic import command
from alembic.config import Config
import pytest
from sqlalchemy import MetaData, Table, create_engine, inspect, text
from sqlalchemy.engine import make_url
from sqlalchemy.schema import CreateSchema, DropSchema

from app.config import get_settings
from app.database import Base


FINANCE_HEAD = "0018_finance_charging_costs"
SUPERVISOR_HEAD = "0014_prediction_supervisor"
MERGED_HEAD = "0019_voice_pilot_merge"
TASK_ONE_TABLES = {
    "access_requests",
    "ai_interaction_logs",
    "alerts",
    "assistant_messages",
    "charging_decision_records",
    "device_push_tokens",
    "driver_behavior_snapshots",
    "driver_coaching_events",
    "driver_profile_snapshots",
    "drivers",
    "finance_assessments",
    "finance_assets",
    "finance_charging_costs",
    "finance_charging_tariffs",
    "finance_daily_metrics",
    "finance_day_coverage",
    "finance_earnings_outbox",
    "finance_expenses",
    "finance_ingest_batches",
    "finance_insurance_decisions",
    "finance_insurance_plans",
    "finance_partner_memberships",
    "finance_partners",
    "finance_rate_cards",
    "finance_ride_earnings",
    "finance_telemetry_events",
    "finance_trip_statements",
    "fleet_summary_logs",
    "fleets",
    "mobile_charging_sessions",
    "mobile_issue_events",
    "mobile_location_points",
    "mobile_trip_sessions",
    "mobile_wait_events",
    "notification_personalization_logs",
    "nudge_events",
    "order_assignment_decisions",
    "predictions",
    "refresh_sessions",
    "security_events",
    "telemetry",
    "tool_call_logs",
    "trips",
    "users",
    "vehicles",
    "wait_events",
}
STAMPED_AT = datetime(2026, 12, 8, tzinfo=timezone.utc).replace(tzinfo=None)


@pytest.fixture
def migration_db(monkeypatch):
    raw_url = os.getenv("VOICE_PILOT_QA_DATABASE_URL")
    if not raw_url:
        pytest.skip("VOICE_PILOT_QA_DATABASE_URL is available only for isolated PostgreSQL rehearsal")
    url = make_url(raw_url)
    if (
        url.host not in {"127.0.0.1", "localhost", "::1"}
        or not (url.database or "").startswith("voice_pilot_qa")
        or url.get_backend_name() != "postgresql"
    ):
        pytest.fail("Use a disposable local PostgreSQL database named voice_pilot_qa*")
    schema = f"merge_qa_{uuid4().hex}"
    admin_engine = create_engine(url)
    with admin_engine.begin() as conn:
        conn.execute(CreateSchema(schema))
        conn.execute(text(f"REVOKE ALL ON SCHEMA {schema} FROM PUBLIC"))
    isolated_url = url.update_query_dict({"options": f"-csearch_path={schema}"})
    monkeypatch.setenv("DATABASE_URL", isolated_url.render_as_string(hide_password=False))
    monkeypatch.setenv("SECRET_KEY", uuid4().hex)
    monkeypatch.setenv("ENVIRONMENT", "development")
    get_settings.cache_clear()
    engine = create_engine(isolated_url)
    try:
        yield engine
    finally:
        engine.dispose()
        get_settings.cache_clear()
        with admin_engine.begin() as conn:
            conn.execute(DropSchema(schema, cascade=True))
        admin_engine.dispose()


def _insert(conn, table_name, **values):
    table = Table(table_name, MetaData(), autoload_with=conn)
    conn.execute(table.insert().values(**values))


def _seed_operational(conn, *, nullable):
    _insert(conn, "fleets", id="f", name="Migration-only Fleet", city="Fixture", created_at=STAMPED_AT)
    _insert(conn, "drivers", id="d", fleet_id="f", driver_code="D", full_name="Fixture Driver",
            style_label="Moderate", personal_factor=1.1, avg_regen_ratio=0.3,
            avg_throttle_variance=0.2, avg_current_30m=5, avg_speed_30m=28, created_at=STAMPED_AT)
    _insert(conn, "users", id="u", email="migration@example.test", full_name="Fixture User",
            role="driver", auth_provider="password", fleet_id="f", driver_id="d",
            is_active=True, created_at=STAMPED_AT, updated_at=STAMPED_AT)
    hold = {"safety_hold_reason": "reported_battery_fault", "safety_revision": 4} if nullable else {}
    _insert(conn, "vehicles", id="v", fleet_id="f", vehicle_code="EV", make="Fixture", model="Fixture",
            battery_capacity_kwh=2, max_range_km=85, battery_chemistry="LFP", manufacture_year=2026,
            is_active=True, created_at=STAMPED_AT, **hold)
    _insert(conn, "telemetry", id="t", vehicle_id="v", driver_id="d", recorded_at=STAMPED_AT,
            soc=50, current=4, battery_voltage=52, speed=20, temp_max=30, soh=95,
            charge_plug=False, ignition_on=True, regen_status=None if nullable else False,
            throttle_status=False, cycle_count=2, cell_imbalance_mv=1, wh_throughput=25,
            power=208, power_density=0.104, temp_rise_rate=0, voltage_sag_v=1, r_internal_mohm=40,
            minute_of_day=0, day_of_week=1, created_at=STAMPED_AT)


def _seed_finance_corrections(conn):
    _insert(conn, "finance_partners", id="p", name="Fixture Finance", timezone="Asia/Kolkata",
            is_active=True, created_at=STAMPED_AT)
    _insert(conn, "finance_assets", id="a", partner_id="p", source="fixture", external_asset_id="EV",
            operational_vehicle_id="v", operational_driver_id="d", driver_verified=True,
            enrollment_active=True, mapping={}, created_at=STAMPED_AT)
    _insert(conn, "mobile_charging_sessions", id="c", user_id="u", driver_id="d", vehicle_id="v",
            started_at=STAMPED_AT, ended_at=STAMPED_AT, confidence=1, duration_seconds=0)
    receipt = {
        "partner_id": "p", "asset_id": "a", "session_id": "c", "driver_id": "d",
        "user_id": "u", "local_date": STAMPED_AT.date(), "created_at": STAMPED_AT,
        "basis": {"estimated_amount": "24"}, "inputs": {"charged_kwh": "2"},
    }
    _insert(conn, "finance_charging_costs", id="e", revision=1, status="estimated", **receipt)
    _insert(conn, "finance_charging_costs", id="m", revision=2, status="manual", **receipt,
            created_by="u", action_id="proof", command_hash="digest",
            payment={"amount": "18", "currency": "INR"}, correction_note="Fixture payment")
    for revision, amount in [(1, "20"), (2, "18")]:
        _insert(conn, "finance_expenses", id=f"expense-{revision}", partner_id="p", asset_id="a",
                owner_key="u", entry_id="payment", charging_session_id="c", revision=revision,
                local_date=STAMPED_AT.date(), currency="INR", category="charging", amount=Decimal(amount),
                note="Fixture correction", is_void=False, action_id=f"correction-{revision}", created_by="u",
                command_hash=f"digest-{revision}", created_at=STAMPED_AT)


def _assert_schema(engine):
    inspector = inspect(engine)
    assert TASK_ONE_TABLES.issubset(inspector.get_table_names())
    for name in ("vehicles", "telemetry", "predictions", "finance_expenses", "finance_charging_costs"):
        mapped = set(Base.metadata.tables[name].columns.keys())
        # This function deliberately rehearses historical0019, before the road column.
        if name=="vehicles": mapped-= {"routing_profile"}
        actual = {column["name"] for column in inspector.get_columns(name)}
        assert mapped <= actual, (name, mapped - actual)

    assert {index["name"] for index in inspector.get_indexes("telemetry")} >= {
        "ux_telemetry_vehicle_recorded_at", "ix_telemetry_vehicle_recorded_at_desc",
    }
    assert {index["name"] for index in inspector.get_indexes("predictions")} >= {"ix_prediction_vehicle_time"}
    assert {index["name"] for index in inspector.get_indexes("mobile_location_points")} >= {"ix_mobile_vehicle_captured"}
    assert any(fk["constrained_columns"] == ["charging_session_id"] and fk["referred_table"] == "mobile_charging_sessions"
               for fk in inspector.get_foreign_keys("finance_expenses"))
    with engine.connect() as conn:
        assert conn.execute(text("SELECT version_num FROM alembic_version")).scalars().all() == [MERGED_HEAD]
        flags = conn.execute(text("""
            SELECT relname, relrowsecurity FROM pg_class
            WHERE relnamespace = current_schema()::regnamespace AND relname LIKE 'finance_%' AND relkind = 'r'
        """)).all()
        assert flags and all(enabled for _, enabled in flags)
        forbidden_acl = conn.execute(text("""
            SELECT grantee, table_name FROM information_schema.table_privileges
            WHERE table_schema = current_schema() AND table_name LIKE 'finance_%'
                AND grantee IN ('PUBLIC', 'anon', 'authenticated')
        """)).all()
        assert forbidden_acl == []


@pytest.mark.parametrize("prior", [None, FINANCE_HEAD, SUPERVISOR_HEAD], ids=["fresh", "finance", "supervisor"])
def test_postgres_forward_upgrade_preserves_operational_and_ledger_state(migration_db, prior):
    config = Config("alembic.ini")
    if prior:
        command.upgrade(config, prior)
        with migration_db.begin() as conn:
            _seed_operational(conn, nullable=prior == SUPERVISOR_HEAD)
            if prior == FINANCE_HEAD:
                _seed_finance_corrections(conn)

    command.upgrade(config, MERGED_HEAD)
    command.upgrade(config, MERGED_HEAD)
    _assert_schema(migration_db)
    if prior == FINANCE_HEAD:
        with migration_db.connect() as conn:
            assert conn.execute(text("SELECT soc, regen_status FROM telemetry WHERE id='t'")).one() == (50, False)
            expenses = conn.execute(text("SELECT revision, amount FROM finance_expenses ORDER BY revision")).all()
            assert expenses == [(1, Decimal("20.00")), (2, Decimal("18.00"))]
            receipts = conn.execute(text("SELECT revision, status, basis, payment FROM finance_charging_costs ORDER BY revision")).all()
            assert receipts == [
                (1, "estimated", {"estimated_amount": "24"}, None),
                (2, "manual", {"estimated_amount": "24"}, {"amount": "18", "currency": "INR"}),
            ]
    elif prior == SUPERVISOR_HEAD:
        with migration_db.connect() as conn:
            assert conn.execute(text("SELECT soc, regen_status FROM telemetry WHERE id='t'")).one() == (50, None)
            assert conn.execute(text("SELECT safety_hold_reason, safety_revision FROM vehicles WHERE id='v'")).one() == (
                "reported_battery_fault", 4,
            )
