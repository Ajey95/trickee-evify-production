"""Create one dedicated LOGIN and secret version inside the private credential job.

The owner DSN and generated password never enter argv/stdout. This is not a
serving entrypoint and must run only as the reviewed private DDL identity.
"""
import argparse
import base64
import os
import re
import secrets

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from scripts.provision_planner import identifier


def prepare(conn, owner_url, *, login, database, schema, head, store_version):
    role = identifier(login)
    if conn.scalar(text("SELECT current_database()")) != database or conn.scalar(text("SELECT current_schema()")) != schema:
        raise ValueError("Unexpected credential database/schema")
    if conn.exec_driver_sql(f"SELECT version_num FROM {identifier(schema)}.alembic_version").scalars().all() != [head]:
        raise ValueError("Unexpected credential source head")
    if conn.scalar(text("SELECT EXISTS(SELECT FROM pg_roles WHERE rolname=:role)"), {"role": login}):
        raise ValueError("LOGIN already exists; use a separately reviewed rotation instead of overwriting live credentials")
    password = secrets.token_urlsafe(48)
    conn.exec_driver_sql(f"CREATE ROLE {role} LOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS PASSWORD %s", (password,))
    url = make_url(owner_url).set(username=login, password=password)
    # The callback is an authenticated write to the explicitly named secret.
    # No secret read/accessor permission is needed to publish a new version.
    return store_version(url.render_as_string(hide_password=False).encode())


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("login", "database", "schema", "head", "secret"):
        p.add_argument("--"+arg, required=True)
    a = p.parse_args()
    if not re.fullmatch(r"projects/[a-z0-9-]+/secrets/[A-Za-z0-9_-]+", a.secret):
        raise ValueError("Explicit secret resource reference required")
    from google.auth import default
    from google.auth.transport.requests import AuthorizedSession
    credentials, _ = default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
    session = AuthorizedSession(credentials)
    def store(value):
        response = session.post("https://secretmanager.googleapis.com/v1/"+a.secret+":addVersion", json={"payload": {"data": base64.b64encode(value).decode()}}, timeout=10, allow_redirects=False)
        if response.status_code != 200:
            raise ValueError("Credential secret publication failed")
        name = response.json().get("name", "")
        if not re.fullmatch(re.escape(a.secret)+r"/versions/[0-9]+", name):
            raise ValueError("Unexpected secret version reference")
        return name
    owner_url = os.environ["SERVING_DDL_DATABASE_URL"]
    engine = create_engine(owner_url, hide_parameters=True)
    try:
        with engine.begin() as c:
            version = prepare(c, owner_url, login=a.login, database=a.database, schema=a.schema, head=a.head, store_version=store)
        print(version)
    finally:
        session.close()
        engine.dispose()


if __name__ == "__main__":
    main()
