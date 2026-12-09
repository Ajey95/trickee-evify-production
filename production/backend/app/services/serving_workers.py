"""Separate bounded finance worker pools; never fall back to the API DSN."""
import os
from contextlib import contextmanager
from functools import lru_cache

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session
from app.services.serving_access import ServingScope, bind_scope


@lru_cache(maxsize=2)
def worker_engine(kind):
    if kind not in {"charging", "earnings"}:
        raise ValueError("Named worker kind required")
    url = os.environ.get(kind.upper()+"_WORKER_DATABASE_URL")
    if not url:
        raise ValueError("Dedicated worker database is not provisioned")
    return create_engine(url, pool_pre_ping=True, hide_parameters=True, pool_size=2, max_overflow=0)


@contextmanager
def worker_session(kind, target=""):
    with Session(worker_engine(kind)) as db:
        bind_scope(db, ServingScope(intent="worker:"+kind, receipt=target if kind == "charging" else "", job=target if kind == "earnings" else ""))
        if not db.scalar(text(f"SELECT serving_{kind}_capability()")):
            raise ValueError("Worker runtime identity is unavailable")
        state = db.scalar(text("SELECT serving_worker_state()"))
        expected = {key: os.environ.get("WORKER_EXPECTED_"+key.upper()) for key in ("database", "schema", "login")}
        if not all(expected.values()) or any(state.get(k) != v for k, v in expected.items()) or state.get("head") not in {"0018_finance_charging_costs", "0026_programme_statement_clock", "0027_road_authority", "0028_finance_reports"} or not db.scalar(text("SELECT current_user=session_user")):
            raise ValueError("Worker database/schema/login manifest does not match")
        yield db


def candidates(kind, limit):
    if not 1 <= limit <= 1000:
        raise ValueError("Worker batch must be between 1 and 1000")
    with worker_session(kind) as db:
        return db.execute(text("SELECT id FROM serving_worker_candidates(:kind,:limit)"), {"kind": kind, "limit": limit}).scalars().all()
