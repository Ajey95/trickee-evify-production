from datetime import datetime, timedelta

import pytest

from app.models import User
from app.models.entities import WorkspaceSession, WorkspaceVisit
from app.services import workspace_sessions as tracking


@pytest.fixture
def activity_clock(monkeypatch, db_session):
    class Clock(datetime):
        now = datetime(2026, 12, 19, 10, 0)

        @classmethod
        def utcnow(cls):
            return cls.now

    monkeypatch.setattr(tracking, "datetime", Clock)
    user = User(email="activity@example.com", full_name="Activity", role="fleet_operator", is_active=True)
    db_session.add(user)
    db_session.flush()
    session = WorkspaceSession(user_id=user.id, device="Browser", started_at=Clock.now,
                               expires_at=Clock.now + timedelta(days=1))
    db_session.add(session)
    db_session.commit()
    return Clock, user, session


def test_page_switch_marks_only_the_latest_visit_current(db_session, activity_clock):
    clock, user, session = activity_clock
    tracking.record_activity(db_session, session.id, user.id, "fleet", False)
    clock.now += timedelta(seconds=12)
    tracking.record_activity(db_session, session.id, user.id, "reports", False)
    data = tracking.activity_summary(db_session, user.id)
    assert [v["page"] for v in data["visits"] if v["current"]] == ["reports"]
    assert data["dashboards"]["fleet"]["seconds"] == 12
    assert data["visits"][1]["seconds"] == 12


def test_upgrade_existing_session_starts_visit_now_without_inventing_old_history(db_session, activity_clock):
    clock, user, session = activity_clock
    session.dashboard = "fleet"
    session.last_seen = clock.now - timedelta(seconds=20)
    session.usage = {"fleet": {"visits": 4, "seconds": 120}}
    db_session.commit()
    tracking.record_activity(db_session, session.id, user.id, "fleet", False)
    visits = db_session.query(WorkspaceVisit).all()
    assert len(visits) == 1
    assert visits[0].started_at == clock.now
    assert session.usage["fleet"] == {"visits": 4, "seconds": 140}


def test_idle_gap_is_not_added_to_visit_or_totals_and_final_interval_is_retained(db_session, activity_clock):
    clock, user, session = activity_clock
    tracking.record_activity(db_session, session.id, user.id, "fleet", False)
    clock.now += timedelta(seconds=10, milliseconds=250)
    tracking.record_activity(db_session, session.id, user.id, "fleet", False)
    clock.now += timedelta(minutes=5)
    tracking.record_activity(db_session, session.id, user.id, "fleet", False)
    clock.now += timedelta(seconds=2, milliseconds=750)
    tracking.close_session(db_session, session, clock.now, "logout")
    db_session.commit()
    data = tracking.activity_summary(db_session, user.id)
    assert data["active_seconds"] == 13
    assert len(data["visits"]) == 2
    assert [v["seconds"] for v in data["visits"]] == [2, 10]
    assert not any(v["current"] for v in data["visits"])
    assert data["sessions"][0]["state"] == "logout"
