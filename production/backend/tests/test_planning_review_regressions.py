from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from threading import Event
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import Session

from app.models import PlanningRevision
from app.models.finance import FinanceRideEarnings
from app.models.planning import PlanningRideLink
from app.schemas.planning import GoalCommand, SharingCommand, WorkdayCommand
from app.services.financial_planner import forecast
from app.services.planning_access import authorize, planner_session
from app.services.planning_budget import budget
from app.services.planning_commands import save
from app.services.planning_sources import Day, apply_jobs, read_days
from test_finance_economics import env as env
from test_financial_planning import JUNE, goal


def utc_now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


@pytest.mark.parametrize(
    "selected_days", [1, 2], ids=["final-midnight", "multiple-dates"]
)
def test_final_midnight_crossing_marks_every_overlapping_selected_date(
    env, selected_days
):
    e = env
    # Start at 23:50 and end at 00:10 on the first excluded partner-local date.
    e.trip.started_at = datetime(2026, 12, 4, 18, 20)
    e.trip.ended_at = e.job.completed_at = datetime(2026, 12, 4, 18, 40) + timedelta(
        days=selected_days - 1
    )
    e.db.commit()
    sc = authorize(e.db, e.user.id, asset=e.asset.id)
    first = date(2026, 12, 4)
    last = first + timedelta(days=selected_days - 1)
    for index in range(selected_days):
        day = first + timedelta(days=index)
        save(
            e.db,
            sc,
            WorkdayCommand(
                asset_id=e.asset.id,
                action_id="no-work-" + str(day),
                expected_revision=0,
                day=day,
                currency="INR",
                classification="no_work",
                all_work_km=0,
                all_distance_complete=True,
                earnings_complete=True,
                expenses_complete=True,
                evidence_reference="shift log",
            ),
            "workday",
        )
    days, refs = read_days(e.db, sc, first, last, "INR", utc_now())
    assert all(
        "cross_midnight_trip_unallocated" in day.reasons for day in days.values()
    )
    assert e.job.id in {r["id"] for r in refs}


@pytest.mark.parametrize("tick_delta", [0, 1], ids=["same-tick", "next-tick"])
def test_late_commercial_link_cannot_change_historical_hash_or_source_list(
    env, tick_delta
):
    e = env
    scope = authorize(e.db, e.user.id, asset=e.asset.id)
    # The work interval is in December; only the earlier commercial bill is in June.
    e.db.add(
        FinanceRideEarnings(
            partner_id=e.partner.id,
            asset_id=e.asset.id,
            source=e.job.source,
            ride_id="june-receipt",
            completed_at=datetime(2026, 6, 4, 10),
            currency="INR",
            payout=700,
            source_reference="June receipt",
            payload_hash="a" * 64,
        )
    )
    save(e.db, scope, GoalCommand.model_validate(goal(e.asset.id)), "goal")
    e.db.commit()
    now = utc_now()
    tick = now.replace(microsecond=now.microsecond // 1000 * 1000)
    cut = tick + timedelta(microseconds=999)
    before = forecast(e.db, scope, JUNE, "INR", cut)
    # Control only the trigger's clock so even a slow host exercises both orderings.
    recorded = tick + timedelta(milliseconds=tick_delta)
    driver = e.db.connection().connection.driver_connection
    driver.create_function(
        "strftime", 2, lambda *_: recorded.isoformat(" ", timespec="milliseconds")
    )
    e.job.ride_id = "june-receipt"
    e.db.commit()
    assert (
        e.db.scalar(
            select(PlanningRideLink.known_at).where(
                PlanningRideLink.ride_id == "june-receipt"
            )
        )
        == recorded
    )
    after = forecast(e.db, scope, JUNE, "INR", cut)
    assert after["sources"] == before["sources"]
    assert after["input_hash"] == before["input_hash"]
    eligible = recorded + timedelta(milliseconds=1)
    current = forecast(e.db, scope, JUNE, "INR", eligible)
    assert current["input_hash"] != before["input_hash"]
    # A candidate key can have a June revision while its effective bill and
    # work interval now both fall outside June. Neither belongs to this hash.
    e.db.add(
        FinanceRideEarnings(
            partner_id=e.partner.id,
            asset_id=e.asset.id,
            source=e.job.source,
            ride_id="june-receipt",
            completed_at=e.job.completed_at,
            currency="INR",
            payout=700,
            revision=2,
            source_reference="Corrected bill date",
            payload_hash="b" * 64,
        )
    )
    e.db.commit()
    moved = forecast(e.db, scope, JUNE, "INR", max(eligible, utc_now()))
    assert moved["sources"] == before["sources"]
    assert moved["input_hash"] == before["input_hash"]


def test_uncertain_payment_increase_requires_new_close_after_funding_relabel(env):
    e = env
    scope = authorize(e.db, e.user.id, asset=e.asset.id)
    data = goal(e.asset.id)
    data["snapshot"]["cash"] = "2000"

    def record(revision):
        data.update(
            expected_revision=revision, action_id=f"emi-funding-v{revision + 1}"
        )
        cmd = GoalCommand.model_validate(data)
        save(e.db, scope, cmd, "goal")
        row = e.db.scalar(
            select(PlanningRevision).where(PlanningRevision.action_id == cmd.action_id)
        )
        result = budget(
            cmd,
            date(2026, 6, 2),
            Decimal(10),
            Decimal(12),
            Decimal(1),
            refresh_required=row.cash_review_after is not None,
        )
        return result["obligations"][0]["colour"], row.cash_review_after

    assert record(0) == ("green", None)
    data["obligations"][0].update(
        paid="400", observed_on="2026-06-02", payment_funding="unknown"
    )
    unknown = record(1)
    data["obligations"][0]["payment_funding"] = "tracked_cash"
    relabelled = record(2)
    assert (unknown, relabelled) == (
        ("unknown", date(2026, 6, 2)),
        ("unknown", date(2026, 6, 2)),
    )
    data["snapshot"].update(
        close="2026-06-02", cash="1900", paid_at_close={"loan": "400"}
    )
    assert record(3) == ("green", None)


@pytest.mark.parametrize("identical", [False, True], ids=["distinct", "identical"])
def test_sqlite_wal_serializes_entire_planner_commands(env, tmp_path, identical):
    engine = create_engine(
        "sqlite:///" + (tmp_path / "planner.db").as_posix(), connect_args={"timeout": 3}
    )
    dbid, uid = env.asset.id, env.user.id
    env.db.commit()
    with engine.connect() as conn:
        env.db.connection().connection.driver_connection.backup(
            conn.connection.driver_connection
        )
        assert conn.exec_driver_sql("PRAGMA journal_mode=WAL").scalar() == "wal"
    first_read, second_begin, second_read, first_done = (Event() for _ in range(4))

    def writer(first):
        if not first:
            assert first_read.wait(5)
        with Session(engine) as app:
            if not first:

                def began(conn, cursor, sql, *_):
                    if sql.startswith("BEGIN"):
                        second_begin.set()

                event.listen(app.connection(), "before_cursor_execute", began)
            try:
                with planner_session(app, write=True) as db:
                    sc = authorize(db, uid, asset=dbid, intent="write")
                    if first:
                        first_read.set()
                        assert second_begin.wait(5)
                        # A serialized writer cannot enter this read until the first commits.
                        second_read.wait(0.25)
                    else:
                        second_read.set()
                        assert first_done.wait(5)
                    action = "consent-a" if identical or first else "consent-b"
                    cmd = SharingCommand(
                        asset_id=dbid,
                        action_id=action,
                        expected_revision=0,
                        granted=True,
                    )
                    result = save(db, sc, cmd, "sharing")
                return 200, result["share_id"]
            except HTTPException as exc:
                return exc.status_code, None
            finally:
                if first:
                    first_done.set()

    try:
        with ThreadPoolExecutor(max_workers=2) as workers:
            a, b = workers.map(writer, (True, False))
        assert a[0] == 200
        assert b == (a if identical else (409, None))
        with Session(engine) as db:
            assert len(db.scalars(select(PlanningRevision)).all()) == 1
        # Authentication or middleware may already have opened a read transaction.
        # Make that snapshot stale, then replay the command which advanced it.
        with Session(engine) as stale, Session(engine) as next_writer:
            stale.connection().exec_driver_sql("BEGIN")
            assert stale.scalar(select(PlanningRevision.revision)) == 1
            renewal = SharingCommand(
                asset_id=dbid, action_id="renewal", expected_revision=1, granted=True
            )
            with planner_session(next_writer, write=True) as private:
                scoped = authorize(private, uid, asset=dbid, intent="write")
                accepted = save(private, scoped, renewal, "sharing")
            with planner_session(stale, write=True) as private:
                scoped = authorize(private, uid, asset=dbid, intent="write")
                assert save(private, scoped, renewal, "sharing") == accepted
    finally:
        engine.dispose()


@pytest.mark.parametrize(
    ("consumed", "price", "energy", "expected"),
    [
        ("9999", "99999999999.99", "1", "999899999999900.01"),
        ("1", "2.01", "2", "1.01"),
        ("1", "NaN", "1", None),
        ("1", "Infinity", "1", None),
        ("1", "invalid", "1", None),
        ("1", "2", "0", None),
        ("1", "2", "Infinity", None),
    ],
)
def test_planner_receipt_quote_keeps_cents_until_legacy_serialization(
    consumed, price, energy, expected
):
    from app.services.charging_projection import consumption_estimate, consumption_quote

    at = datetime(2026, 6, 4, 10)
    trip = SimpleNamespace(
        id="trip",
        user_id="owner",
        driver_id="driver",
        vehicle_id="ev",
        started_at=at,
        ended_at=at + timedelta(minutes=20),
    )
    receipt = SimpleNamespace(
        user_id="owner",
        driver_id="driver",
        session_id="session",
        id="receipt",
        revision=1,
        created_at=at,
    )
    charge = SimpleNamespace(
        vehicle_id="ev", trip_session_id="trip", started_at=at, ended_at=at
    )
    view = dict(
        currency="INR",
        status="manual",
        amount=price,
        energy_kwh=energy,
        charging_efficiency="1",
        session_id="session",
    )
    priced = [(receipt, charge, view)]
    row = dict(
        id="job",
        created_at=at,
        source="test",
        ride_id=None,
        link_id=None,
        trip_id="trip",
        vehicle_id="ev",
        completed_at=trip.ended_at,
        started_at=at,
        ended_at=trip.ended_at,
        ambiguous=False,
        sid=None,
        bid=None,
        bday=None,
        payout_basis=None,
        result=dict(currency="INR", energy_kwh=consumed, distance_km=4, payout=80),
    )
    days = {at.date(): Day()}
    apply_jobs(
        [row],
        days,
        {},
        "INR",
        ZoneInfo("UTC"),
        priced,
        SimpleNamespace(beneficiary_id="owner", driver_id="driver"),
    )
    cost = days[at.date()].trips[0][3]
    quote = consumption_quote(priced, trip, "INR", consumed)
    if expected is None:
        assert quote is None and cost is None
        assert "charging_receipt_estimate" not in days[at.date()].energy_sources
        return
    assert isinstance(cost, Decimal) and cost == Decimal(expected)
    assert isinstance(quote[0], Decimal) and quote == (Decimal(expected), "session")
    legacy = consumption_estimate(priced, trip, "INR", consumed)
    assert type(legacy[0]) is float and legacy == (float(expected), "session")
