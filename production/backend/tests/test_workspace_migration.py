import os
from pathlib import Path
import runpy

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, inspect, text


def test_workspace_session_upgrade_preserves_existing_logins_and_downgrades():
    engine = create_engine(os.environ.get("WORKSPACE_DISPOSABLE_TEST_URL", "sqlite://"))
    migration = runpy.run_path(str(Path(__file__).parents[1] / "alembic/versions/0020_workspace_sessions.py"))
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE users (id VARCHAR(36) PRIMARY KEY)"))
        conn.execute(text("CREATE TABLE refresh_sessions (id VARCHAR(36) PRIMARY KEY)"))
        conn.execute(text("INSERT INTO refresh_sessions VALUES ('existing')"))
        with Operations.context(MigrationContext.configure(conn)):
            migration["upgrade"]()
            assert conn.execute(text("SELECT workspace_id FROM refresh_sessions WHERE id='existing'")).scalar_one() is None
            assert inspect(conn).get_foreign_keys("refresh_sessions")[0]["referred_table"] == "workspace_sessions"
            migration["downgrade"]()
            assert not inspect(conn).has_table("workspace_sessions")
            assert conn.execute(text("SELECT id FROM refresh_sessions")).scalar_one() == "existing"
        conn.rollback()
    engine.dispose()
