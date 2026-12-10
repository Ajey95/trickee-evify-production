"""Shared purpose-specific authorization for owner writes, private history and consent handles."""

from contextlib import contextmanager
from dataclasses import dataclass
from functools import lru_cache
import os
import sqlite3
from sqlalchemy.exc import OperationalError

from fastapi import HTTPException
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

# SECURITY DEFINER bootstrap returns just one verified mapping. Identical query runs
# directly on SQLite. No unrestricted users, memberships or enrollment grants are needed.
SCOPE_QUERY = """
WITH target AS (
    SELECT a.id asset_id, a.partner_id, a.operational_driver_id current_driver,
           a.operational_vehicle_id vehicle_id, a.enrollment_active, coalesce((SELECT e.epoch FROM finance_planner_assignment_epochs e WHERE e.subject_kind='finance_assets' AND e.subject_id=a.id),0) asset_epoch,
           p.timezone, u.id actor_id, u.role, u.driver_id actor_driver, coalesce((SELECT e.epoch FROM finance_planner_assignment_epochs e WHERE e.subject_kind='users' AND e.subject_id=u.id),0) actor_epoch
    FROM finance_assets a JOIN finance_partners p ON p.id=a.partner_id
    JOIN users u ON u.id=:actor AND u.is_active AND u.deleted_at IS NULL
    WHERE a.data_tag='finance' AND p.is_active AND
       ((:handle='' AND a.id=:asset AND u.role='driver') OR
        (:handle<>'' AND a.partner_id=:partner AND
         (u.role='trickee_admin' OR (u.role='finance_partner' AND EXISTS
          (SELECT 1 FROM finance_partner_memberships m WHERE m.partner_id=p.id AND m.user_id=u.id AND m.is_active)))
          AND EXISTS (SELECT 1 FROM finance_planning_revisions r WHERE r.partner_id=p.id AND r.asset_id=a.id
                      AND r.handle=:handle AND r.kind='sharing' AND r.record_key=:purpose)))
), private_owners AS (
    SELECT asset_id,partner_id,beneficiary_id,driver_id,id,kind,record_key,revision,created_at FROM finance_planning_revisions
    UNION ALL
    SELECT asset_id,partner_id,beneficiary_id,driver_id,job_id,'programme','programme_summary',0,started_at
    FROM programme_trips WHERE :purpose='programme_summary' AND :handle='' AND :intent='read' AND asset_id=:asset AND beneficiary_id=:actor
), prior AS (
    SELECT r.driver_id,r.id
    FROM private_owners r JOIN target t ON t.asset_id=r.asset_id AND t.partner_id=r.partner_id
    WHERE :handle='' AND r.beneficiary_id=t.actor_id AND (:intent='revoke' OR NOT t.enrollment_active OR t.actor_driver IS NULL OR t.current_driver IS NULL OR t.actor_driver<>t.current_driver)
      AND (:intent<>'revoke' OR (r.kind='sharing' AND r.record_key=:purpose))
    ORDER BY r.created_at DESC,r.revision DESC,r.id DESC LIMIT 1
)
SELECT t.partner_id,t.asset_id,t.actor_id beneficiary_id,
    CASE WHEN :intent='revoke' AND prior.id IS NOT NULL THEN prior.driver_id WHEN t.enrollment_active AND t.actor_driver=t.current_driver THEN t.actor_driver ELSE prior.driver_id END driver_id,
    t.vehicle_id,t.timezone,t.asset_epoch,t.actor_epoch user_epoch,
    coalesce(t.enrollment_active AND t.actor_driver=t.current_driver,false) active_assignment
FROM target t LEFT JOIN prior ON 1=1
WHERE :handle='' AND ((t.enrollment_active AND t.actor_driver=t.current_driver)
   OR (:intent IN ('read','revoke') AND prior.id IS NOT NULL))
UNION ALL
SELECT t.partner_id,t.asset_id,b.id beneficiary_id,g.driver_id,t.vehicle_id,t.timezone,t.asset_epoch,g.user_epoch user_epoch,true active_assignment
FROM target t JOIN finance_planning_revisions g ON g.asset_id=t.asset_id AND g.partner_id=t.partner_id
JOIN users b ON b.id=g.beneficiary_id AND b.role='driver' AND b.is_active AND b.deleted_at IS NULL
WHERE :handle<>'' AND :intent='read' AND g.handle=:handle AND g.kind='sharing' AND g.record_key=:purpose
 AND t.enrollment_active AND t.current_driver=g.driver_id AND b.driver_id=g.driver_id
 AND g.asset_epoch=t.asset_epoch AND g.user_epoch=coalesce((SELECT e.epoch FROM finance_planner_assignment_epochs e WHERE e.subject_kind='users' AND e.subject_id=b.id),0)
 AND NOT EXISTS (SELECT 1 FROM finance_planning_revisions later WHERE later.asset_id=g.asset_id
   AND later.beneficiary_id=g.beneficiary_id AND later.driver_id=g.driver_id AND later.kind=g.kind
   AND later.record_key=g.record_key AND later.revision>g.revision)
"""


@dataclass(frozen=True)
class PlannerScope:
    partner_id: str
    asset_id: str
    beneficiary_id: str
    driver_id: str
    vehicle_id: str | None
    timezone: str
    asset_epoch: int
    user_epoch: int
    active_assignment: bool


@lru_cache(maxsize=2)
def planner_engine(url):
    from app.config import get_settings
    options={} if url.startswith('sqlite') else {'pool_size':2,'max_overflow':0,'pool_timeout':get_settings().database_request_wait_ms/1000}
    return create_engine(url, pool_pre_ping=True, hide_parameters=True,**options)


def sqlite_busy(exc):
    code = getattr(exc.orig, "sqlite_errorcode", 0) or 0
    return code & 0xFF in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED)


def begin_sqlite_write(db):
    conn = db.connection()
    if conn.connection.driver_connection.in_transaction:
        # An existing request transaction can already hold a read snapshot.
        # Acquire its writer lock before authorization and revision lookup.
        try:
            conn.exec_driver_sql(
                "UPDATE finance_planning_revisions SET revision=revision WHERE 0"
            )
            return
        except OperationalError as exc:
            if not sqlite_busy(exc):
                raise
            # SQLite cannot promote a stale WAL snapshot. Restart before reading
            # any planner state; the request has not acquired a write lock.
            db.rollback()
            conn = db.connection()
    conn.exec_driver_sql("BEGIN IMMEDIATE")


@contextmanager
def planner_session(app_db, *, write=False):
    if app_db.get_bind().dialect.name != "postgresql":
        # SQLite's legacy driver does not start a snapshot for SELECT.
        try:
            if write:
                begin_sqlite_write(app_db)
            else:
                conn = app_db.connection()
                if not conn.connection.driver_connection.in_transaction:
                    conn.exec_driver_sql("BEGIN")
            yield app_db
            app_db.commit()
        except OperationalError as exc:
            app_db.rollback()
            if write and sqlite_busy(exc):
                raise HTTPException(
                    409, "Planning write is busy. Retry the same submission."
                ) from exc
            raise
        except Exception:
            app_db.rollback()
            raise
        return
    url = os.environ.get("PLANNING_DATABASE_URL")
    if not url:
        raise HTTPException(503, "Private planning database is not provisioned")
    with Session(planner_engine(url), expire_on_commit=False) as db, db.begin():
        db.connection(
            execution_options={
                "isolation_level": "READ COMMITTED" if write else "REPEATABLE READ"
            }
        )
        if not db.scalar(text("SELECT planner_runtime_ready()")):
            raise HTTPException(503, "Private planning runtime identity is unavailable")
        yield db


def authorize(
    db,
    actor_id,
    *,
    asset="",
    partner="",
    handle="",
    purpose="budget_summary",
    intent="read",
):
    params = dict(
        actor=actor_id,
        asset=asset,
        partner=partner,
        handle=handle,
        purpose=purpose,
        intent=intent,
    )
    sql = SCOPE_QUERY
    if db.get_bind().dialect.name == "postgresql":
        for key, value in params.items():
            db.execute(
                text("SELECT set_config(:key,:value,true)"),
                {"key": "planner." + key, "value": value},
            )
        if intent != "read":
            db.execute(text("SELECT planner_lock_owner()"))
        sql = "SELECT * FROM planner_scope()"
    row = db.execute(text(sql), params).mappings().first()
    if not row:
        raise HTTPException(404, "Financial planning record unavailable")
    return PlannerScope(**row)
