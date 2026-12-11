import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app import models  # noqa: F401


@pytest.fixture(autouse=True)
def isolated_memory_rate_windows():
    # Cases create independent databases but reuse actor IDs and client peers.
    # A fast runner must not spend the next fixture's request quota.
    from app.services.rate_limit import _memory_windows
    _memory_windows.clear()
    yield
    _memory_windows.clear()


@pytest.fixture
def db_session():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()
