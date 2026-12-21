import asyncio
import logging
from datetime import date
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db.models.interaction import Interaction

logger = logging.getLogger(__name__)


def _create_interaction_sync(db: Session, data: dict[str, Any]) -> Interaction:
    """Run INSERT + COMMIT + REFRESH on a worker thread with rollback safety."""
    interaction = Interaction(**data)
    db.add(interaction)
    try:
        db.commit()
        db.refresh(interaction)
        logger.info("Inserted interaction id=%s", interaction.id)
        return interaction
    except SQLAlchemyError:
        db.rollback()
        logger.exception("Database error while inserting interaction.")
        raise


async def create_interaction(db: Session, data: dict[str, Any]) -> Interaction:
    """Insert a new interaction row without blocking the event loop."""
    return await asyncio.to_thread(_create_interaction_sync, db, data)


def _get_interaction_by_id_sync(db: Session, interaction_id: int) -> Interaction | None:
    """Fetch a single interaction row on a worker thread."""
    try:
        return db.get(Interaction, interaction_id)
    except SQLAlchemyError:
        logger.exception("Database error while fetching interaction id=%s", interaction_id)
        raise


async def get_interaction_by_id(db: Session, interaction_id: int) -> Interaction | None:
    """Fetch a single interaction by primary key without blocking the event loop."""
    return await asyncio.to_thread(_get_interaction_by_id_sync, db, interaction_id)


def _list_interactions_sync(
    db: Session,
    *,
    hcp_name: str | None = None,
    interaction_date: date | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[Interaction]:
    """Query interactions with optional filters on a worker thread."""
    stmt = select(Interaction)
    if hcp_name:
        stmt = stmt.where(Interaction.hcp_name.ilike(f"%{hcp_name.strip()}%"))
    if interaction_date is not None:
        stmt = stmt.where(Interaction.interaction_date == interaction_date)
    stmt = (
        stmt.order_by(Interaction.interaction_date.desc(), Interaction.id.desc())
        .offset(offset)
        .limit(limit)
    )
    try:
        results = list(db.scalars(stmt).all())
        logger.debug(
            "Listed %d interactions (hcp_name=%s, interaction_date=%s, limit=%d, offset=%d)",
            len(results),
            hcp_name,
            interaction_date,
            limit,
            offset,
        )
        return results
    except SQLAlchemyError:
        logger.exception("Database error while listing interactions.")
        raise


async def list_interactions(
    db: Session,
    *,
    hcp_name: str | None = None,
    interaction_date: date | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[Interaction]:
    """Query interactions asynchronously with optional HCP name and date filters."""
    return await asyncio.to_thread(
        _list_interactions_sync,
        db,
        hcp_name=hcp_name,
        interaction_date=interaction_date,
        limit=limit,
        offset=offset,
    )


def _update_interaction_sync(
    db: Session,
    interaction: Interaction,
    updates: dict[str, Any],
) -> Interaction:
    """Apply partial field updates + COMMIT + REFRESH on a worker thread."""
    for field_name, value in updates.items():
        setattr(interaction, field_name, value)
    try:
        db.commit()
        db.refresh(interaction)
        logger.info("Updated interaction id=%s (fields=%s)", interaction.id, list(updates.keys()))
        return interaction
    except SQLAlchemyError:
        db.rollback()
        logger.exception("Database error while updating interaction id=%s", interaction.id)
        raise


async def update_interaction(
    db: Session,
    interaction: Interaction,
    updates: dict[str, Any],
) -> Interaction:
    """Apply partial updates to an existing interaction without blocking the event loop."""
    return await asyncio.to_thread(_update_interaction_sync, db, interaction, updates)
