"""Actual Uvicorn handshake logs must not retain ticket/query/opaque paths."""
import asyncio
import os
from pathlib import Path
import socket
import subprocess
import time


async def probe(scope, receive, send):
    if scope["type"] == "lifespan":
        while True:
            message = await receive()
            await send({"type": "lifespan.startup.complete" if message["type"] == "lifespan.startup" else "lifespan.shutdown.complete"})
            if message["type"] == "lifespan.shutdown":
                return
    elif scope["type"] == "websocket":
        await receive()
        if b"reject=1" in scope.get("query_string",b""):
            await send({"type":"websocket.close","code":4001})
            return
        await send({"type": "websocket.accept"})
        await send({"type": "websocket.close", "code": 1000})
    else:
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"ok"})


def test_real_uvicorn_handshake_and_http_logs_redact_opaque_data():
    import httpx
    import websockets

    backend = Path(__file__).resolve().parents[1]
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    env = dict(os.environ, PYTHONPATH=str(backend / "tests") + os.pathsep + str(backend))
    child = subprocess.Popen([os.sys.executable, "-m", "scripts.serve", "--app", "test_serving_logging:probe", "--host", "127.0.0.1", "--port", str(port)], cwd=backend, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    try:
        ready = False
        for _ in range(100):
            if child.poll() is not None:
                break
            try:
                httpx.get(f"http://127.0.0.1:{port}/finance/planning/OPAQUE_TEST_HANDLE", timeout=.2)
                ready = True
                break
            except httpx.TransportError:
                time.sleep(.05)
        assert ready, "Private serving launcher did not start"
        async def handshake():
            async with websockets.connect(f"ws://127.0.0.1:{port}/ws/live-map?ticket=NONSECRET_TEST_TICKET", proxy=None):
                pass
            try:
                async with websockets.connect(f"ws://127.0.0.1:{port}/ws/live-map?ticket=NONSECRET_REJECTED_TICKET&reject=1",proxy=None):
                    raise AssertionError("Rejected handshake was accepted")
            except websockets.WebSocketException:
                pass
        asyncio.run(handshake())
    finally:
        child.terminate()
        out, err = child.communicate(timeout=10)
    assert "NONSECRET_TEST_TICKET" not in out+err
    assert "NONSECRET_REJECTED_TICKET" not in out+err
    assert "403" in out+err
    assert "OPAQUE_TEST_HANDLE" not in out+err
    assert "WebSocket" in out+err
