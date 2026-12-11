"""Finite native job runner. Dedicated DB capability; no API/owner DSN fallback."""

import argparse
from contextlib import contextmanager
import json
import multiprocessing
import os
from pathlib import Path
from uuid import uuid4

# The CLI may alias DATABASE_URL only to this same dedicated worker DSN.
# This runs before importing shared mappings/settings, which otherwise create
# an unused ordinary-engine object. No API/private credential is read/fallback.
if __name__ == "__main__":
    try:
        import importlib

        _worker_url = os.environ.get("ROAD_WORKER_DATABASE_URL")
        if not _worker_url or os.environ.get("DATABASE_URL") not in (
            None,
            "",
            _worker_url,
        ):
            raise ValueError("dedicated_worker_environment_required")
        os.environ["DATABASE_URL"] = _worker_url
        importlib.import_module("app.workers.road").main()
    except BaseException:
        print('{"state":"road_worker_unavailable"}')
        raise SystemExit(1) from None
    raise SystemExit(0)

from sqlalchemy import create_engine, text
from app.services.road_queue import claim, complete
from app.services import road_codec
from app.road_engine.prepare import Unavailable


def _native_child(pipe, folder):
    try:
        # Native libraries can log request content to OS descriptors. IPC is the
        # only result channel; retain closed reason codes, never native bodies.
        with open(os.devnull, "w") as sink:
            os.dup2(sink.fileno(), 1)
            os.dup2(sink.fileno(), 2)
        import resource
        import signal

        signal.signal(signal.SIGALRM, signal.SIG_DFL)
        signal.setitimer(signal.ITIMER_REAL, 20)

        resource.setrlimit(resource.RLIMIT_AS, (2 * 1024**3, 2 * 1024**3))
        import psycopg2
        from psycopg2.extensions import libpq_version
        import importlib.metadata
        import platform, ssl, sys

        if importlib.metadata.version("psycopg2-binary") != "2.9.13":
            raise ValueError("native_driver_pin_unavailable")
        from app.services.road_release import load_release
        from app.road_engine.native import NativeEngine, PolygonContext
        from app.road_engine.contract import Point
        from datetime import datetime, timezone

        runtime = load_release(folder, native=True)
        context = PolygonContext(
            runtime.folder / "admins.sqlite",
            runtime.folder / "timezones.sqlite",
            runtime.network.dataset,
        )
        engine = NativeEngine(runtime.network, runtime.config, context)
        signal.setitimer(signal.ITIMER_REAL, 0)
        mapped = sorted(
            {
                line.split()[-1]
                for line in Path("/proc/self/maps").read_text().splitlines()
                if line.split()[-1].startswith("/")
                and any(
                    name in line.split()[-1]
                    for name in ("libpq", "libssl", "libcrypto")
                )
            }
        )
        pipe.send(
            {
                "ready": True,
                "runtime": {
                    "python": sys.version.split()[0],
                    "machine": platform.machine(),
                    "driver": psycopg2.__version__,
                    "libpq": libpq_version(),
                    "python_openssl": ssl.OPENSSL_VERSION,
                    "mapped_libraries": mapped,
                },
            }
        )
        while True:
            job = pipe.recv()
            if job is None:
                break
            signal.setitimer(signal.ITIMER_REAL, 2)
            r = engine.solve(
                Point(**job["origin"]),
                Point(**job["destination"]),
                job["profile"],
                datetime.now(timezone.utc),
            )
            signal.setitimer(signal.ITIMER_REAL, 0)
            pipe.send(
                {"reason": r.reason}
                if isinstance(r, Unavailable)
                else {"route": road_codec.encode(r)}
            )
        context.close()
    except BaseException:
        try:
            pipe.send({"reason": "native_runtime_unavailable"})
        except (BrokenPipeError, EOFError, OSError):
            pass
    finally:
        pipe.close()


class NativeProcess:
    """Kill native C++ on timeout. Thread cancellation is never treated as a kill."""

    def __init__(self, folder, *, _target=_native_child, startup_seconds=20):
        context = multiprocessing.get_context("spawn")
        self.pipe, child = context.Pipe()
        self.process = context.Process(
            target=_target, args=(child, folder), daemon=True
        )
        self.process.start()
        child.close()
        try:
            reply = self.pipe.recv() if self.pipe.poll(startup_seconds) else {}
            ready = isinstance(reply, dict) and reply.get("ready") is True
            self.runtime_metadata = reply.get("runtime", {}) if ready else {}
        except (EOFError, OSError):
            ready = False
        if not ready:
            self.close()
            raise ValueError("native_startup_unavailable")

    def solve(self, origin, destination, profile, *, timeout_seconds=2):
        self.pipe.send(
            dict(
                origin={"lon": origin["lng"], "lat": origin["lat"]},
                destination={"lon": destination["lng"], "lat": destination["lat"]},
                profile=profile,
            )
        )
        if not self.pipe.poll(timeout_seconds):
            self.close()
            return Unavailable("native_solve_deadline")
        try:
            reply = self.pipe.recv()
        except (EOFError, OSError):
            self.close()
            return Unavailable("native_runtime_unavailable")
        return (
            Unavailable(reply["reason"])
            if "reason" in reply
            else road_codec.route(reply["route"])
        )

    def close(self):
        if self.process.is_alive():
            self.process.terminate()
            self.process.join(1)
            if self.process.is_alive():
                self.process.kill()
                self.process.join(1)
        self.pipe.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


@contextmanager
def worker_db():
    from sqlalchemy.orm import Session

    url = os.environ.get("ROAD_WORKER_DATABASE_URL")
    if not url:
        raise ValueError("Dedicated native worker database required")
    engine = create_engine(
        url, pool_size=1, max_overflow=0, hide_parameters=True, pool_pre_ping=True
    )
    try:
        with Session(engine) as db:
            state = db.scalar(text("SELECT road_worker_state()"))
            expected = {
                k: os.environ.get("ROAD_WORKER_EXPECTED_" + k.upper())
                for k in ("database", "schema", "login")
            }
            if (
                not all(expected.values())
                or any(state.get(k) != v for k, v in expected.items())
                or state.get("head") not in {"0027_road_authority", "0028_finance_reports"}
                or state.get("restricted") is not True
                or not db.scalar(text("SELECT current_user=session_user"))
            ):
                raise ValueError("Native worker identity unavailable")
            yield db
    finally:
        engine.dispose()


def run_once(db, native, initial=None):
    if not native.process.is_alive():
        return False
    token, job = initial if initial else (str(uuid4()), None)
    job = job or claim(db, token)
    if not job:
        return False
    binding = job["binding"]
    origin = binding["origin"]
    routes = []
    reason = None
    for destination in binding["waypoints"]:
        try:
            result = native.solve(origin, destination, binding["scope"]["profile"])
        except (EOFError, OSError):
            # Release the currently claimed lease; the outer startup handler
            # only knows the first job in this finite batch.
            reason = "native_runtime_unavailable"
            routes = []
            native.close()
            break
        if isinstance(result, Unavailable):
            reason = result.reason
            break
        routes.append(result)
        origin = destination
    complete(db, job["id"], token, routes, reason)
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=10)
    args = parser.parse_args()
    if not 1 <= args.limit <= 100:
        raise ValueError("Finite native batch required")
    with worker_db() as db:
        token = str(uuid4())
        job = claim(db, token)
        count = 0
        if job:
            # Acquire one of two fleet slots before heavy initialization. The
            # 20s startup and two2s legs fit inside the30s durable lease.
            try:
                with NativeProcess(os.environ["ROAD_RELEASE_DIRECTORY"]) as native:
                    if run_once(db, native, (token, job)):
                        count += 1
                    while count < args.limit and run_once(db, native):
                        count += 1
            except (ValueError, EOFError, OSError):
                complete(db, job["id"], token, [], "native_startup_unavailable")
    print(json.dumps({"jobs_attempted": count}))


# CLI bootstrap above imports this module by name, including startup failures.
