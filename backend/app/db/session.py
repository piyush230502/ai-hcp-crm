import asyncio
import logging
from collections.abc import AsyncGenerator
from functools import lru_cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings

logger = logging.getLogger(__name__)


@lru_cache
def get_engine() -> Engine:
    """Create and cache the SQLAlchemy engine using centralized settings."""
    try:
        # Log connection target metadata without exposing credentials or the full URL.
        logger.info(
            "Creating SQLAlchemy engine (host=%s, port=%s, database=%s, custom_url=%s)",
            settings.MYSQL_HOST,
            settings.MYSQL_PORT,
            settings.MYSQL_DATABASE,
            bool(settings.DATABASE_URL),
        )
        return create_engine(
            settings.sqlalchemy_database_url,
            echo=settings.SQLALCHEMY_ECHO,
            pool_pre_ping=True,
        )
    except SQLAlchemyError:
        logger.exception("Failed to initialize SQLAlchemy engine.")
        raise


@lru_cache
def get_session_factory() -> sessionmaker[Session]:
    """Create and cache the SQLAlchemy session factory."""
    return sessionmaker(
        bind=get_engine(),
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )


async def get_db() -> AsyncGenerator[Session, None]:
    """FastAPI async dependency providing a scoped SQLAlchemy session per request.

    Sync PyMySQL I/O executes in worker threads via asyncio.to_thread in the repository
    layer so concurrent requests never block the event loop.
    """
    db = await asyncio.to_thread(get_session_factory())
    try:
        yield db
    except Exception:
        logger.exception("Database session error; rolling back transaction.")
        await asyncio.to_thread(db.rollback)
        raise
    finally:
        await asyncio.to_thread(db.close)
