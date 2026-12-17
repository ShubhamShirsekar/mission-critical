"""Database engine and session management."""

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from .config import Settings, get_settings


def _get_database_url(settings: Settings | None = None) -> str:
    """Get the database URL from settings."""
    if settings is None:
        settings = get_settings()
    return settings.database_url


def create_engine_with_pool(settings: Settings | None = None):
    """Create a SQLAlchemy engine with proper settings from §8.1."""
    if settings is None:
        settings = get_settings()

    connect_args = {}
    if settings.app_env == "dev":
        connect_args["timeout"] = 30

    engine = create_engine(
        _get_database_url(settings),
        connect_args=connect_args,
        pool_size=settings.database_pool_size,
        max_overflow=settings.database_max_overflow,
        pool_timeout=settings.database_pool_timeout,
        pool_pre_ping=settings.database_pool_pre_ping,
        # statement_timeout is set via SET command per session
        # future style for SQLAlchemy 2.0
        future=True,
    )

    return engine


# Session factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=create_engine_with_pool())


def get_db():
    """Dependency that yields a database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def session_scope(settings: Settings | None = None) -> Session:
    """Provide a transactional scope around a series of operations.

    A new session is created, and if a commit succeeds, the session is closed.
    If an exception occurs, the session is rolled back and closed.
    """
    if settings is None:
        settings = get_settings()
    engine = create_engine_with_pool(settings)
    session_factory = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = session_factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()