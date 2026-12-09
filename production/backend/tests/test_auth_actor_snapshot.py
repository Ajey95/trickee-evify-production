"""A verified local subject needs one fresh actor read, not a bootstrap round trip."""
import pytest
from fastapi import HTTPException
from sqlalchemy import event
from sqlalchemy.orm import Session
from starlette.requests import Request

from app.config import get_settings
from app.models import User
from app.services import auth


def actor(db, monkeypatch):
    monkeypatch.setattr(get_settings(), "auth_required_provider", "legacy")
    monkeypatch.setattr(get_settings(), "legacy_auth_enabled", True)
    user = User(email="actor@example.test", full_name="Actor", role="trickee_admin", is_active=True)
    db.add(user); db.commit(); db.refresh(user)
    token = auth.create_access_token({"sub": user.id, "role": "trickee_admin"})
    return user, token


def test_local_subject_uses_one_fresh_user_read_without_bootstrap(db_session, monkeypatch):
    user, token = actor(db_session, monkeypatch)
    queries = []
    def count(conn, cursor, statement, *args):
        if "FROM users" in statement:
            queries.append(statement)
    def bootstrap_forbidden(*args, **kwargs):
        pytest.fail("A cryptographically verified local subject must bind actor scope directly")
    monkeypatch.setattr(auth, "bind_bootstrap", bootstrap_forbidden)
    event.listen(db_session.get_bind(), "before_cursor_execute", count)
    try:
        assert auth.get_current_user(token, db_session).id == user.id
        assert len(queries) == 1
    finally:
        event.remove(db_session.get_bind(), "before_cursor_execute", count)


@pytest.mark.parametrize("withdrawal", ["disabled", "read_only"])
def test_actor_read_cannot_reuse_a_cached_permission_snapshot(db_session, monkeypatch, withdrawal):
    user, token = actor(db_session, monkeypatch)
    with Session(db_session.get_bind()) as admin:
        current = admin.get(User, user.id)
        if withdrawal == "disabled":
            current.is_active = False
        else:
            current.access_mode = "read_only"
        admin.commit()
    request = Request({"type": "http", "method": "POST", "path": "/api/v1/routes/score", "query_string": b"", "headers": []})
    with pytest.raises(HTTPException) as denied:
        auth.get_current_user(token, db_session, request)
    assert denied.value.status_code == (401 if withdrawal == "disabled" else 403)


@pytest.mark.parametrize("subject", ["missing-actor", "x" * 129])
def test_unknown_or_oversize_verified_subject_is_unauthorized(db_session, monkeypatch, subject):
    monkeypatch.setattr(get_settings(), "auth_required_provider", "legacy")
    monkeypatch.setattr(get_settings(), "legacy_auth_enabled", True)
    token = auth.create_access_token({"sub": subject})
    with pytest.raises(HTTPException) as denied:
        auth.get_current_user(token, db_session)
    assert denied.value.status_code == 401
