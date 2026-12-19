import os
from datetime import datetime, timedelta
from pathlib import Path
import runpy

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, inspect, text, MetaData, Table


def test_workspace_session_upgrade_preserves_existing_logins_and_downgrades():
    engine = create_engine(os.environ.get("WORKSPACE_DISPOSABLE_TEST_URL", "sqlite://"))
    migration = runpy.run_path(str(Path(__file__).parents[1] / "alembic/versions/0020_workspace_sessions.py"))
    visits = runpy.run_path(str(Path(__file__).parents[1] / "alembic/versions/0021_workspace_visits.py"))
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE users (id VARCHAR(36) PRIMARY KEY)"))
        conn.execute(text("CREATE TABLE refresh_sessions (id VARCHAR(36) PRIMARY KEY)"))
        conn.execute(text("INSERT INTO users VALUES ('prior-user')"))
        conn.execute(text("INSERT INTO refresh_sessions VALUES ('existing')"))
        with Operations.context(MigrationContext.configure(conn)):
            migration["upgrade"]()
            assert conn.execute(text("SELECT workspace_id FROM refresh_sessions WHERE id='existing'")).scalar_one() is None
            assert inspect(conn).get_foreign_keys("refresh_sessions")[0]["referred_table"] == "workspace_sessions"
            sessions = Table("workspace_sessions", MetaData(), autoload_with=conn)
            now = datetime.utcnow()
            conn.execute(sessions.insert().values(id="prior-session", user_id="prior-user", device="Browser",
                                                 started_at=now, expires_at=now + timedelta(days=1),
                                                 usage={"fleet": {"visits": 3, "seconds": 12.5}}))
            conn.execute(text("UPDATE refresh_sessions SET workspace_id='prior-session' WHERE id='existing'"))
            prior = conn.execute(sessions.select()).mappings().all()
            visits["upgrade"]()
            assert inspect(conn).get_foreign_keys("workspace_visits")[0]["referred_table"] == "workspace_sessions"
            assert conn.execute(sessions.select()).mappings().all() == prior
            assert conn.execute(text("SELECT count(*) FROM workspace_visits")).scalar_one() == 0
            visits["downgrade"]()
            assert not inspect(conn).has_table("workspace_visits")
            assert conn.execute(sessions.select()).mappings().all() == prior
            migration["downgrade"]()
            assert not inspect(conn).has_table("workspace_sessions")
            assert conn.execute(text("SELECT id FROM refresh_sessions")).scalar_one() == "existing"
        conn.rollback()
    engine.dispose()
