"""Database engine, session factory and the get_db dependency (SQL Server via pyodbc)."""
from collections.abc import Generator
from functools import lru_cache

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings


class Base(DeclarativeBase):
    """Parent class for every SQLAlchemy model."""


@lru_cache
def get_engine() -> Engine:
    """Create the engine (and its connection pool) on first use, then reuse it.

    It is created lazily so that importing the app, or running the tests with SQLite,
    does not need the SQL Server driver or a running database.
    """
    settings = get_settings()
    kwargs: dict = {"pool_pre_ping": True}
    if not settings.database_url.startswith("sqlite"):  # SQLite has no pool options
        kwargs.update(pool_size=settings.db_pool_size, max_overflow=settings.db_max_overflow)
    return create_engine(settings.database_url, **kwargs)


@lru_cache
def _session_factory() -> sessionmaker:
    return sessionmaker(bind=get_engine(), autoflush=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency: one session per request, always closed afterwards."""
    db = _session_factory()()
    try:
        yield db
    finally:
        db.close()
