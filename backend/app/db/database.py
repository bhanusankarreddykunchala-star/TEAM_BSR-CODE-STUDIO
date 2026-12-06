"""SQLAlchemy database engine, session management, and initialization.

Supports SQLite for local development and PostgreSQL via DATABASE_URL.
"""

from contextlib import contextmanager
from typing import Generator
from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings


settings = get_settings()

db_url = settings.normalized_database_url
is_sqlite = db_url.startswith("sqlite")
connect_args = {"check_same_thread": False} if is_sqlite else {}

engine = create_engine(
    db_url,
    connect_args=connect_args,
    pool_pre_ping=True,
    future=True,
)

if is_sqlite:
    @event.listens_for(engine, "connect")
    def _set_sqlite_pragmas(dbapi_connection, connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.close()


SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)


class Base(DeclarativeBase):
    """Declarative base for all ORM entities."""


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a transactional database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@contextmanager
def db_session() -> Generator[Session, None, None]:
    """Context manager for background tasks or CLI scripts."""
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def init_db() -> None:
    """Create database tables and seed default local developer profile and settings."""
    from app.db import models  # noqa: F401

    Base.metadata.create_all(bind=engine)

    with db_session() as db:
        default_profile = db.query(models.UserProfile).filter_by(username="local-architect").first()
        if not default_profile:
            default_profile = models.UserProfile(
                username="local-architect",
                display_name="Lead Benchmark Engineer",
                email="architect@team-bsr.local",
                role="Principal Engineer",
            )
            db.add(default_profile)

        default_settings = [
            ("ai_provider", settings.ai_provider, "AI provider mode: auto, gemini, or demo"),
            ("gemini_model", settings.gemini_model, "Active Gemini model identifier"),
            ("sandbox_mode", settings.sandbox_mode, "Execution sandbox mode: auto, docker, or subprocess"),
            ("sandbox_timeout_seconds", str(settings.sandbox_timeout_seconds), "Per-run execution timeout in seconds"),
        ]
        for key, value, desc in default_settings:
            existing = db.query(models.AppSetting).filter_by(key=key).first()
            if not existing:
                db.add(models.AppSetting(key=key, value=value, description=desc, is_secret=False))
