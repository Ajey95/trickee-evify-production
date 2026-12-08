"""Disposable database reproduces managed pg_database_owner/actual-datdba ACLs."""
import os
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from scripts.provision_serving import normalize_owner_create, _strict_schema


@pytest.fixture
def managed():
    raw = os.getenv("VOICE_PILOT_QA_DATABASE_URL")
    if not raw:
        pytest.skip("Local PostgreSQL QA URL required")
    url = make_url(raw)
    if url.host not in {"127.0.0.1", "localhost", "::1"} or not url.database.startswith("voice_pilot_qa"):
        pytest.fail("Disposable loopback QA database required")
    suffix = uuid4().hex
    database, owner, outsider = "voice_pilot_qa_acl_"+suffix, "managed_"+suffix, "outsider_"+suffix
    admin = create_engine(url, isolation_level="AUTOCOMMIT")
    engine = create_engine(url.set(database=database))
    try:
        with admin.connect() as c:
            c.exec_driver_sql(f"CREATE ROLE {owner} NOLOGIN")
            c.exec_driver_sql(f"CREATE ROLE {outsider} NOLOGIN")
            c.exec_driver_sql(f"CREATE DATABASE {database} OWNER {owner}")
        with engine.begin() as c:
            c.exec_driver_sql(f"GRANT CREATE ON SCHEMA public TO {owner}")
            assert c.scalar(text("SELECT nspowner='pg_database_owner'::regrole FROM pg_namespace WHERE nspname='public'"))
        yield engine, database, owner, outsider
    finally:
        engine.dispose()
        with admin.connect() as c:
            c.exec_driver_sql(f"DROP DATABASE IF EXISTS {database}")
            c.exec_driver_sql(f"DROP ROLE IF EXISTS {owner}")
            c.exec_driver_sql(f"DROP ROLE IF EXISTS {outsider}")
        admin.dispose()


def test_exact_owner_create_normalization_dry_run_apply_and_idempotency(managed):
    engine, database, owner, _ = managed
    with engine.begin() as c:
        before = c.scalar(text("SELECT nspacl::text FROM pg_namespace WHERE nspname='public'"))
        proof = normalize_owner_create(c, expected_database=database, expected_schema="public")
        assert proof["normalization"] == "revoke_redundant_owner_create"
        assert c.scalar(text("SELECT nspacl::text FROM pg_namespace WHERE nspname='public'")) == before
        with pytest.raises(ValueError, match="unexpected CREATE"):
            _strict_schema(c, "public")
        changed = normalize_owner_create(c, expected_database=database, expected_schema="public", apply=True, expected_proof=proof["proof_sha256"])
        assert changed["writer_oids"] == proof["writer_oids"]
        _strict_schema(c, "public")
        assert c.scalar(text("SELECT has_schema_privilege(:owner,'public','CREATE')"), {"owner": owner})
        assert c.scalar(text("SELECT has_schema_privilege('public','public','USAGE')"))
    with engine.begin() as c:
        assert normalize_owner_create(c, expected_database=database, expected_schema="public", apply=True)["normalization"] == "unchanged"


@pytest.mark.parametrize("intrusion", ["public", "group", "owner", "membership_drift", "default_drift"])
def test_normalization_refuses_unreviewed_authority_without_acl_change(managed, intrusion):
    engine, database, owner, outsider = managed
    with engine.begin() as c:
        proof = normalize_owner_create(c, expected_database=database, expected_schema="public")
        if intrusion == "public":
            c.exec_driver_sql("GRANT CREATE ON SCHEMA public TO PUBLIC")
        elif intrusion == "group":
            c.exec_driver_sql(f"GRANT CREATE ON SCHEMA public TO {outsider}")
        elif intrusion == "owner":
            c.exec_driver_sql(f"ALTER SCHEMA public OWNER TO {owner}")
        elif intrusion == "membership_drift":
            c.exec_driver_sql(f"GRANT {owner} TO {outsider}")
        else:
            c.exec_driver_sql(f"ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO {outsider}")
        before = c.scalar(text("SELECT nspacl::text FROM pg_namespace WHERE nspname='public'"))
        with pytest.raises(ValueError):
            normalize_owner_create(c, expected_database=database, expected_schema="public", apply=True, expected_proof=proof["proof_sha256"])
        assert c.scalar(text("SELECT nspacl::text FROM pg_namespace WHERE nspname='public'")) == before
