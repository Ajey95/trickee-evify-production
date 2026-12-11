from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings
from fastapi import Request


class Base(DeclarativeBase):
    pass


settings = get_settings()
database_url = settings.sqlalchemy_database_url
connect_args = {"check_same_thread": False} if database_url.startswith("sqlite") else {}
pool_options = {} if database_url.startswith('sqlite') else {
    # The managed connector permits100 connections per instance. Reserve two
    # private-planning slots per process and four slots for connection turnover.
    'pool_size':min(15,96//settings.serving_worker_count-2),'max_overflow':0,
    'pool_timeout':settings.database_request_wait_ms/1000,
}
engine = create_engine(database_url, connect_args=connect_args, pool_pre_ping=True,hide_parameters=True,**pool_options)
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)


def warm_database_pool():
    borrowed=[]
    try:
        for _ in range(engine.pool.size()):
            connection=engine.connect();borrowed.append(connection)
            connection.exec_driver_sql('SELECT 1')
    finally:
        for connection in borrowed:connection.close()


def get_db(request: Request = None) -> Generator[Session, None, None]:
    db = SessionLocal()
    if request is not None: db.info['http_request']=request
    try:
        yield db
    finally:
        db.close()
