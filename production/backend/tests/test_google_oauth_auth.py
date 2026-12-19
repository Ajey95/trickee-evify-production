from __future__ import annotations

from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import get_settings
from app.database import Base, get_db
from app.main import app
from app.models import RefreshSession, User
from app.services.auth import create_access_token, get_current_user


def _client(monkeypatch, database_url="sqlite://"):
    monkeypatch.setenv("SECRET_KEY", "google-oauth-test-secret")
    monkeypatch.setenv("AUTH_REQUIRED_PROVIDER", "google")
    monkeypatch.setenv("LEGACY_AUTH_ENABLED", "false")
    monkeypatch.setenv("GOOGLE_OAUTH_CLIENT_IDS", "test-google-client")
    get_settings.cache_clear()

    engine = create_engine(
        database_url,
        connect_args={"check_same_thread": False},
        **({"poolclass": StaticPool} if database_url == "sqlite://" else {}),
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    with TestingSessionLocal() as db:
        db.add(
            User(
                email="driver@example.com",
                full_name="Driver Example",
                role="driver",
                auth_provider="password",
                is_active=True,
            )
        )
        db.commit()

    def override_db():
        session = TestingSessionLocal()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_db
    return TestClient(app), TestingSessionLocal


def test_google_login_maps_existing_user_and_returns_refresh_token(monkeypatch):
    client, TestingSessionLocal = _client(monkeypatch)
    monkeypatch.setattr(
        "app.routers.auth.verify_google_id_token",
        lambda token: {
            "sub": "google-sub-1",
            "email": "driver@example.com",
            "email_verified": True,
            "name": "Driver Example",
        },
    )

    try:
        response = client.post("/api/v1/auth/google-login", json={"id_token": "valid-google-token"})

        assert response.status_code == 200
        data = response.json()["data"]
        assert data["token_type"] == "bearer"
        assert data["access_token"]
        assert data["refresh_token"]
        assert data["expires_in_seconds"] > 0
        assert data["user"]["google_sub"] == "google-sub-1"
        assert data["user"]["auth_provider"] == "google"

        with TestingSessionLocal() as db:
            user = db.query(User).filter(User.email == "driver@example.com").one()
            assert user.google_sub == "google-sub-1"
            assert user.auth_provider == "google"
            assert db.query(RefreshSession).filter(RefreshSession.user_id == user.id).count() == 1
    finally:
        app.dependency_overrides.clear()
        get_settings.cache_clear()


def test_google_login_auto_provisions_fixed_trickee_admin(monkeypatch):
    client, TestingSessionLocal = _client(monkeypatch)
    monkeypatch.setattr(
        "app.routers.auth.verify_google_id_token",
        lambda token: {
            "sub": "google-admin-sub-1",
            "email": "ajaybhargavajaswanthreddy@trickee.co.in",
            "email_verified": True,
            "name": "Ajay Bhargava Jaswanth Reddy",
        },
    )

    try:
        response = client.post("/api/v1/auth/google-login", json={"id_token": "valid-google-token"})

        assert response.status_code == 200
        data = response.json()["data"]
        assert data["access_token"]
        assert data["refresh_token"]
        assert data["user"]["email"] == "ajaybhargavajaswanthreddy@trickee.co.in"
        assert data["user"]["role"] == "trickee_admin"
        assert data["user"]["is_active"] is True
        assert data["user"]["google_sub"] == "google-admin-sub-1"
        assert data["user"]["auth_provider"] == "google"

        with TestingSessionLocal() as db:
            user = db.query(User).filter(
                User.email == "ajaybhargavajaswanthreddy@trickee.co.in"
            ).one()
            assert user.role == "trickee_admin"
            assert user.is_active is True
            assert user.deleted_at is None
    finally:
        app.dependency_overrides.clear()
        get_settings.cache_clear()


def test_google_login_restores_fixed_admin_role_for_active_user(monkeypatch):
    client, TestingSessionLocal = _client(monkeypatch)
    with TestingSessionLocal() as db:
        db.add(
            User(
                email="ajaybhargavajaswanthreddy@trickee.co.in",
                full_name="Ajay Bhargava Jaswanth Reddy",
                role="fleet_operator",
                auth_provider="google",
                is_active=True,
            )
        )
        db.commit()
    monkeypatch.setattr(
        "app.routers.auth.verify_google_id_token",
        lambda token: {
            "sub": "google-admin-sub-2",
            "email": "ajaybhargavajaswanthreddy@trickee.co.in",
            "email_verified": True,
            "name": "Ajay Bhargava Jaswanth Reddy",
        },
    )

    try:
        response = client.post("/api/v1/auth/google-login", json={"id_token": "valid-google-token"})

        assert response.status_code == 200
        assert response.json()["data"]["user"]["role"] == "trickee_admin"
        with TestingSessionLocal() as db:
            user = db.query(User).filter(
                User.email == "ajaybhargavajaswanthreddy@trickee.co.in"
            ).one()
            assert user.role == "trickee_admin"
    finally:
        app.dependency_overrides.clear()
        get_settings.cache_clear()


def test_google_login_auto_provisions_read_only_sos_admin(monkeypatch):
    client, TestingSessionLocal = _client(monkeypatch)
    monkeypatch.setattr(
        "app.routers.auth.verify_google_id_token",
        lambda token: {
            "sub": "google-jshah-sub-1",
            "email": "jshah862@gmail.com",
            "email_verified": True,
            "name": "J Shah",
        },
    )

    try:
        response = client.post("/api/v1/auth/google-login", json={"id_token": "valid-google-token"})

        assert response.status_code == 200
        data = response.json()["data"]
        assert data["user"]["email"] == "jshah862@gmail.com"
        assert data["user"]["role"] == "trickee_admin"
        assert data["user"]["access_mode"] == "read_only"
        assert data["user"]["capabilities"] == ["mock_sos"]

        with TestingSessionLocal() as db:
            user = db.query(User).filter(User.email == "jshah862@gmail.com").one()
            assert user.role == "trickee_admin"
            assert user.access_mode == "read_only"
            assert user.capabilities == ["mock_sos"]
            assert user.is_active is True
    finally:
        app.dependency_overrides.clear()
        get_settings.cache_clear()


def test_refresh_rotates_refresh_session(monkeypatch):
    client, TestingSessionLocal = _client(monkeypatch)
    monkeypatch.setattr(
        "app.routers.auth.verify_google_id_token",
        lambda token: {
            "sub": "google-sub-2",
            "email": "driver@example.com",
            "email_verified": True,
            "name": "Driver Example",
        },
    )

    try:
        login = client.post("/api/v1/auth/google-login", json={"id_token": "valid-google-token"})
        old_refresh = login.json()["data"]["refresh_token"]

        refreshed = client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh})

        assert refreshed.status_code == 200
        data = refreshed.json()["data"]
        assert data["access_token"]
        assert data["refresh_token"]
        assert data["refresh_token"] != old_refresh

        reused = client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh})
        assert reused.status_code == 401

        with TestingSessionLocal() as db:
            sessions = db.query(RefreshSession).order_by(RefreshSession.created_at).all()
            assert len(sessions) == 2
            assert sessions[0].rotated_at is not None
            assert sessions[0].replaced_by_session_id == sessions[1].id
    finally:
        app.dependency_overrides.clear()
        get_settings.cache_clear()


def test_google_required_mode_rejects_password_style_jwt(db_session, monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "google-oauth-test-secret")
    monkeypatch.setenv("AUTH_REQUIRED_PROVIDER", "google")
    monkeypatch.setenv("LEGACY_AUTH_ENABLED", "true")
    get_settings.cache_clear()
    user = User(
        email="admin@example.com",
        full_name="Admin User",
        role="trickee_admin",
        auth_provider="password",
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()

    token = create_access_token({"sub": user.id, "auth_provider": "password"})

    try:
        try:
            get_current_user(token=token, db=db_session)
        except HTTPException as exc:
            assert exc.status_code == 401
        else:
            raise AssertionError("password-style JWT was accepted in google-required mode")
    finally:
        get_settings.cache_clear()


def test_browser_replacement_and_activity_permissions(monkeypatch):
    from app.models.entities import WorkspaceSession

    client, sessions = _client(monkeypatch)
    monkeypatch.setattr("app.routers.auth.verify_google_id_token", lambda token: {
        "sub": token, "email": token + "@example.com", "email_verified": True, "name": token,
    })

    def login(browser, name):
        result = browser.post("/api/v1/auth/google-login", json={"id_token": name})
        assert result.status_code == 200, result.text
        data = result.json()["data"]
        return {"Authorization": "Bearer " + data["access_token"]}, {"refresh_token": data["refresh_token"]}

    try:
        with sessions() as db:
            db.add(User(email="admin@example.com", full_name="Admin", role="trickee_admin", is_active=True))
            db.commit()
            uid = db.query(User).filter_by(role="driver").one().id
        url = f"/api/v1/admin/users/{uid}/activity"
        ping = "/api/v1/auth/activity"
        other, _ = login(TestClient(app), "driver")
        driver, token = login(client, "driver")
        roster = "/api/v1/admin/activity"
        assert client.get(roster, headers=driver).status_code == 403
        assert client.get(url, headers=driver).status_code == 403
        assert client.post(ping, headers=driver, json={"dashboard": "finance?email=raw"}).status_code == 422
        assert client.post(ping, headers=driver, json={"dashboard": "fleet"}).json()["data"]["tracked"]
        rotated = client.post("/api/v1/auth/refresh", json=token).json()["data"]
        assert client.post(ping, headers=driver, json={"dashboard": "map"}).status_code == 200
        admin, logout = login(client, "admin")
        assert client.get("/api/v1/auth/me", headers=driver).status_code == 401
        assert client.get("/api/v1/auth/me", headers=other).status_code == 200
        assert client.post("/api/v1/auth/refresh", json={"refresh_token": rotated["refresh_token"]}).status_code == 401
        result = client.get(url, headers=admin)
        assert result.status_code == 200
        data = result.json()["data"]
        assert [v["page"] for v in data["visits"]] == ["map", "fleet"]
        assert not any(v["current"] for v in data["visits"])
        assert client.post(ping, headers=other, json={"dashboard": "finance/reports"}).status_code == 200
        result = client.get(roster, headers=admin)
        assert result.headers["cache-control"] == "private, no-store"
        assert len(result.json()["data"]) == 2
        admin_info = next(u for u in result.json()["data"] if u["id"] != uid)
        assert admin_info["sessions"][0]["state"] == "online"
        driver_info = next(u for u in result.json()["data"] if u["id"] == uid)
        assert any(s["dashboard"] == "finance/reports" for s in driver_info["sessions"])
        assert client.get(url, headers=admin).json()["data"]["visits"][0]["current"]
        assert len(data["sessions"]) == 2
        assert data["sessions"][0]["state"] == "replaced"
        assert set(data["dashboards"]) == {"fleet", "map"}
        assert "device_key" not in result.text and "token" not in result.text
        with sessions() as db:
            assert db.query(WorkspaceSession).filter_by(ended_at=None).count() == 2
            db.query(User).filter_by(role="trickee_admin").update({"access_mode": "read_only"})
            db.commit()
        assert client.get(roster, headers=admin).status_code == 403
        assert client.get(url, headers=admin).status_code == 403
        assert client.post("/api/v1/auth/logout", headers=other).status_code == 200
        assert client.get("/api/v1/auth/me", headers=other).status_code == 401
        assert client.post(ping, headers=admin, json={"dashboard": "admin"}).status_code == 200
        assert client.post("/api/v1/auth/logout", json=logout).status_code == 200
        assert client.get("/api/v1/auth/me", headers=admin).status_code == 401
    finally:
        app.dependency_overrides.clear()
        get_settings.cache_clear()


def test_usage_excludes_idle_gaps_and_counts_visits(db_session):
    from datetime import datetime, timedelta
    from app.models.entities import WorkspaceSession
    from app.services.workspace_sessions import record_activity, activity_summary

    now = datetime.utcnow()
    row = WorkspaceSession(user_id="demo", device="Browser", started_at=now - timedelta(hours=1),
                           expires_at=now + timedelta(hours=1))
    db_session.add(row)
    db_session.commit()
    for page, elapsed, leaving in [("fleet", 0, False), ("fleet", 20, False),
                                   ("map", 10, False), ("map", 600, False), ("map", 8, True)]:
        if elapsed:
            row.last_seen = datetime.utcnow() - timedelta(seconds=elapsed)
            db_session.commit()
        record_activity(db_session, row.id, "demo", page, leaving)
    data = activity_summary(db_session, "demo")
    assert data["dashboards"]["fleet"] == {"visits": 1, "seconds": 30}
    assert data["dashboards"]["map"] == {"visits": 2, "seconds": 8}
    assert not data["online"] and data["active_seconds"] == 38


def test_existing_refresh_upgrades_once_without_displacing_new_login(monkeypatch):
    from app.services.auth import create_refresh_session
    from app.models.entities import WorkspaceSession

    client, sessions = _client(monkeypatch)
    try:
        with sessions() as db:
            user = db.query(User).one()
            old = create_refresh_session(db, user)
            stale = create_refresh_session(db, user)
        result = client.post("/api/v1/auth/refresh", json={"refresh_token": old})
        assert result.status_code == 200
        headers = {"Authorization": "Bearer " + result.json()["data"]["access_token"]}
        assert client.post("/api/v1/auth/refresh", json={"refresh_token": stale}).status_code == 401
        assert client.get("/api/v1/auth/me", headers=headers).status_code == 200
        with sessions() as db:
            assert db.query(WorkspaceSession).count() == 1
    finally:
        app.dependency_overrides.clear()
        get_settings.cache_clear()


def test_browser_cookie_and_expired_workspace_reject_access_and_refresh(monkeypatch):
    from datetime import datetime, timedelta
    from app.models.entities import WorkspaceSession

    client, sessions = _client(monkeypatch)
    monkeypatch.setattr("app.routers.auth.verify_google_id_token", lambda token: {
        "sub": "driver", "email": "driver@example.com", "email_verified": True,
    })
    try:
        client.base_url = "https://testserver"
        login = client.post("/api/v1/auth/google-login", json={"id_token": "driver"})
        assert login.status_code == 200
        cookie = login.headers["set-cookie"]
        assert "HttpOnly" in cookie and "Secure" in cookie and "SameSite=lax" in cookie
        data = login.json()["data"]
        with sessions() as db:
            db.query(WorkspaceSession).update({"expires_at": datetime.utcnow() - timedelta(seconds=1)})
            db.commit()
        assert client.get("/api/v1/auth/me", headers={"Authorization": "Bearer " + data["access_token"]}).status_code == 401
        assert client.post("/api/v1/auth/refresh", json={"refresh_token": data["refresh_token"]}).status_code == 401
    finally:
        app.dependency_overrides.clear()
        get_settings.cache_clear()


def test_read_only_user_can_close_own_session_with_bearer_only_logout(monkeypatch):
    client, sessions = _client(monkeypatch)
    monkeypatch.setattr("app.routers.auth.verify_google_id_token", lambda token: {
        "sub": "driver", "email": "driver@example.com", "email_verified": True,
    })
    try:
        login = client.post("/api/v1/auth/google-login", json={"id_token": "driver"}).json()["data"]
        with sessions() as db:
            db.query(User).update({"access_mode": "read_only"})
            db.commit()
        headers = {"Authorization": "Bearer " + login["access_token"]}
        assert client.post("/api/v1/auth/logout", headers=headers).status_code == 200
        assert client.get("/api/v1/auth/me", headers=headers).status_code == 401
        assert client.post("/api/v1/auth/refresh", json={"refresh_token": login["refresh_token"]}).status_code == 401
    finally:
        app.dependency_overrides.clear()
        get_settings.cache_clear()


def test_replaced_browser_closes_existing_live_map_socket(monkeypatch, tmp_path):
    from starlette.websockets import WebSocketDisconnect
    from app.routers import ws

    # Concurrent HTTP and socket transactions need independent connections.
    client, sessions = _client(monkeypatch, "sqlite:///" + (tmp_path / "socket.db").as_posix())
    monkeypatch.setattr("app.routers.auth.verify_google_id_token", lambda token: {
        "sub": token, "email": token + "@example.com", "email_verified": True,
    })
    monkeypatch.setattr(ws, "SessionLocal", sessions)
    monkeypatch.setattr(ws, "live_map_context", lambda *a, **kw: {"vehicles": []})
    monkeypatch.setattr(ws, "_PUSH_INTERVAL_SECONDS", 0.01)
    try:
        login = client.post("/api/v1/auth/google-login", json={"id_token": "driver"}).json()["data"]
        ticket = client.get("/api/v1/auth/ws-ticket", headers={"Authorization": "Bearer " + login["access_token"]}).json()["data"]["ticket"]
        with client.websocket_connect("/ws/live-map?ticket=" + ticket) as socket:
            assert socket.receive_json()["type"] == "live_map"
            assert client.post("/api/v1/auth/google-login", json={"id_token": "driver"}).status_code == 200
            try:
                # A frame already in flight is permitted; the next push must recheck revocation.
                for _ in range(5):
                    socket.receive_json()
            except WebSocketDisconnect as exc:
                assert exc.code == 4001
            else:
                raise AssertionError("Replaced session retained its live map socket")
        assert ws._get_user_from_ticket(ticket) is None
    finally:
        app.dependency_overrides.clear()
        get_settings.cache_clear()
