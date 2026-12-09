from __future__ import annotations

from collections.abc import Generator
from sqlalchemy import BigInteger, Integer, create_engine, event
from sqlalchemy.dialects.mysql import BIGINT as MYSQL_BIGINT
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings

# Use BIGINT UNSIGNED on MySQL 8.0 and INTEGER on SQLite (for seamless unit tests)
PK_TYPE = MYSQL_BIGINT(unsigned=True).with_variant(Integer(), "sqlite")
FK_TYPE = MYSQL_BIGINT(unsigned=True).with_variant(BigInteger(), "sqlite")


class Base(DeclarativeBase):
    pass


def build_engine(database_url: str | None = None):
    url = database_url or get_settings().effective_database_url
    connect_args = {}
    kwargs = {"pool_pre_ping": True, "future": True}
    if url.startswith("sqlite"):
        connect_args = {"check_same_thread": False}
    else:
        kwargs["pool_recycle"] = 1800
    engine = create_engine(url, connect_args=connect_args, **kwargs)

    # Enforce foreign key constraints in SQLite during local unit tests
    if url.startswith("sqlite"):
        @event.listens_for(engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return engine


_engine = None
_SessionLocal = None


def get_engine():
    global _engine
    if _engine is None:
        _engine = build_engine()
    return _engine


def get_session_factory():
    global _SessionLocal
    if _SessionLocal is None:
        _SessionLocal = sessionmaker(bind=get_engine(), autoflush=False, autocommit=False, expire_on_commit=False)
    return _SessionLocal


def get_db() -> Generator[Session, None, None]:
    db = get_session_factory()()
    try:
        yield db
    finally:
        db.close()
