"""Run manually from production/backend: python -m scripts.smoke_release_runtime."""
from contextlib import chdir
import json
import os
import secrets
import socket
import tempfile
import threading
import time
from pathlib import Path
from urllib.parse import urlencode

import httpx
import uvicorn
from websockets.sync.client import connect


def check(directory):
    # Initialize app settings only after isolating storage and authentication.
    from app.config import Settings

    for field in Settings.model_fields:
        os.environ.pop(field.upper(), None)
    os.environ.update(
        DATABASE_URL=f"sqlite:///{(directory / 'smoke.db').as_posix()}",
        SECRET_KEY=secrets.token_hex(32), ENVIRONMENT="development",
        AUTH_REQUIRED_PROVIDER="legacy", LEGACY_AUTH_ENABLED="true",
        REDIS_URL="", LIVE_STATE_REDIS_ENABLED="false",
        MODEL_DIR=str(Path(__file__).resolve().parents[1] / "models_ml"),
    )
    from app.database import Base, SessionLocal, engine
    from app.main import app
    from app.models import User
    from app.services.auth import hash_password

    Base.metadata.create_all(engine)
    email = "release-smoke@example.com"
    password = secrets.token_urlsafe(32)
    with SessionLocal.begin() as db:
        db.add(User(email=email, full_name="Release smoke", role="trickee_admin",
                    password_hash=hash_password(password)))
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        server = uvicorn.Server(uvicorn.Config(app, log_level="warning", access_log=False))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        thread.start()
        try:
            deadline = time.monotonic() + 30
            while not server.started:
                if not thread.is_alive() or time.monotonic() > deadline:
                    raise RuntimeError("Uvicorn startup failed")
                time.sleep(0.05)
            with httpx.Client(base_url=f"http://127.0.0.1:{port}", trust_env=False) as client:
                assert client.get("/health").raise_for_status().json()["model_ready"]
                login = client.post("/api/v1/auth/login", json={"email": email, "password": password})
                auth = {"Authorization": "Bearer " + login.raise_for_status().json()["data"]["access_token"]}
                me = client.get("/api/v1/auth/me", headers=auth).raise_for_status()
                assert me.json()["data"]["email"] == email
                for expected_snapshots in (2, 1):
                    response = client.get("/api/v1/auth/ws-ticket", headers=auth).raise_for_status()
                    ticket = response.json()["data"]["ticket"]
                    query = urlencode({"ticket": ticket})
                    with connect(f"ws://127.0.0.1:{port}/ws/live-map?{query}", proxy=None, close_timeout=2) as ws:
                        for _ in range(expected_snapshots):
                            ws.send("heartbeat")
                            envelope = json.loads(ws.recv(timeout=10))
                            assert envelope["type"] == "live_map"
                            assert envelope["data"]["vehicle_points"] == []
                    assert ws.close_code == 1000, "Peer did not acknowledge a normal close"
        finally:
            server.should_exit = True
            thread.join(timeout=15)
            engine.dispose()
            if thread.is_alive():
                raise RuntimeError("Uvicorn shutdown timed out")
    print("Uvicorn startup, ready model, password login, authenticated /me, "
          "two WebSocket ticket handshakes, snapshots and shutdown passed.")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="voice-pilot-smoke-") as scratch:
        with chdir(scratch):
            check(Path(scratch))
