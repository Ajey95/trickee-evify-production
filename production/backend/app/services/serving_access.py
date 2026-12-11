"""Trusted-backend scope, reapplied at every real transaction boundary.

The LOGIN can set PostgreSQL GUCs itself. This contains application query errors;
it is not authentication for untrusted SQL clients or stolen DB credentials.
"""
from contextlib import contextmanager
from dataclasses import asdict, dataclass, replace
import os

from sqlalchemy import event, text
from sqlalchemy.orm import Session


@dataclass(frozen=True)
class ServingScope:
    actor: str = ""
    intent: str = ""
    target: str = ""
    lookup: str = ""
    value: str = ""
    provider: str = ""
    subject: str = ""
    receipt: str = ""
    job: str = ""
    partner: str = ""
    asset: str = ""


@event.listens_for(Session, "after_begin")
def _transaction_scope(db, transaction, connection):
    if connection.dialect.name != "postgresql":
        return
    scope = db.info.get("serving_scope")
    # Explicitly empty every key, including on unbound sessions, so a connection
    # cannot inherit a session-level value installed by another code path.
    params = {}
    expressions = []
    for i, (key, value) in enumerate(asdict(scope or ServingScope()).items()):
        params[f"key{i}"], params[f"value{i}"] = "serving."+key, value
        expressions.append(f"set_config(:key{i},:value{i},true)")
    connection.execute(text("SELECT "+",".join(expressions)), params)


def bind_scope(db, scope, *, bootstrap_transition=False):
    if db.get_bind().dialect.name != "postgresql":
        return scope
    old = db.info.get("serving_scope")
    if old == scope:
        return scope
    if old and not (bootstrap_transition and not old.actor):
        raise ValueError("Serving scope is immutable for this session")
    if db.new or db.dirty or db.deleted:
        raise ValueError("Cannot change scope with pending writes")
    # Authentication can already have begun a transaction. End its snapshot
    # before binding actor authority; no in-flight operation changes identity.
    if db.in_transaction():
        db.rollback()
    db.info["serving_scope"] = scope
    return scope


def bind_actor(db, actor, intent, target="", *, bootstrap_transition=False, receipt="", job="", partner="", asset=""):
    if not isinstance(actor, str) or not actor or len(actor) > 128:
        raise ValueError("Verified actor required")
    return bind_scope(db, ServingScope(actor=actor, intent=intent, target=target, receipt=receipt, job=job, partner=partner, asset=asset), bootstrap_transition=bootstrap_transition)


def narrow_scope(db, *, partner="", asset=""):
    """Only narrow the same actor/intent after the domain guard verifies a target.

    A portfolio may iterate assets in one verified partner. No operation can
    switch to another partner/asset using the same transaction or after commit.
    """
    old = db.info.get("serving_scope")
    if db.get_bind().dialect.name != "postgresql" or old is None:
        return
    values = {"partner": partner, "asset": asset}
    for key, value in values.items():
        if value and getattr(old, key) not in {"", value}:
            raise ValueError("Serving target is immutable once verified")
    new = replace(old, **{k: v for k, v in values.items() if v})
    if old == new:
        return
    db.info["serving_scope"] = new
    if db.in_transaction():
        db.execute(text("SELECT set_config('serving.partner',:partner,true),set_config('serving.asset',:asset,true)"), {"partner": new.partner, "asset": new.asset})


def bind_bootstrap(db, lookup, value, *, provider="", subject="", intent="auth"):
    if lookup not in {"id", "email", "google_sub", "firebase_uid", "supabase_user_id", "refresh", "public_options", "access_request"}:
        raise ValueError("Named authentication lookup required")
    return bind_scope(db, ServingScope(intent=intent, lookup=lookup, value=str(value), provider=provider, subject=str(subject)))


def request_intent(request, fallback="GET:internal"):
    return f"{request.method.upper()}:{request.url.path}" if request is not None else fallback


@contextmanager
def scoped_session(bind, scope):
    with Session(bind) as db:
        if scope is not None:
            bind_scope(db, scope)
        yield db


def copy_scope(db):
    return db.info.get("serving_scope")


def verify_runtime(allowed_heads=None, *, require_fault_ready=True):
    from app.database import engine
    if engine.dialect.name != "postgresql":
        return
    expected = {key: os.environ.get("SERVING_EXPECTED_"+key.upper()) for key in ("database", "schema", "login")}
    if not all(expected.values()):
        raise ValueError("Pinned runtime database/schema/login manifest is required")
    with engine.connect() as c:
        row = c.scalar(text("SELECT serving_runtime_state()"))
        if not row or any(row.get(k) != v for k, v in expected.items()) or row.get("restricted") is not True or row.get("head") not in (allowed_heads or {"0027_road_authority", "0028_finance_reports"}):
            raise ValueError("Serving runtime identity/schema is unavailable")
        if require_fault_ready and (row.get("acl_head")!=row.get("head") or row.get("bridge_faults_ready") is not True):
            raise ValueError("Bridge fault reconciliation/current capability is unavailable")
