import logging
from datetime import UTC, date, datetime

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db.models.interaction import Interaction
from app.repositories import interaction_repository
from app.schemas.interaction import (
    ClearFormResponse,
    FORM_FIELD_NAMES,
    InteractionCreate,
    InteractionPreviewRequest,
    InteractionPreviewResponse,
    InteractionUpdate,
)

logger = logging.getLogger(__name__)


class InteractionNotFoundError(Exception):
    """Raised when an interaction record does not exist."""


def build_fallback_title(
    hcp_name: str,
    interaction_type: str,
    interaction_date: date,
    topics_discussed: str | None = None,
) -> str:
    """Build a short ChatGPT-style thread title when no explicit title is provided."""
    clean_name = hcp_name.strip()
    if topics_discussed and topics_discussed.strip():
        short_topic = " ".join(topics_discussed.strip().split()[:5])
        candidate = f"{clean_name} — {short_topic}"
    else:
        candidate = f"{clean_name} — {interaction_type.strip()} ({interaction_date})"
    return candidate[:120].rstrip()


async def log_interaction(db: Session, payload: InteractionCreate) -> Interaction:
    """Create and persist a new HCP interaction record asynchronously."""
    try:
        data = payload.model_dump()
        if not (data.get("title") and data["title"].strip()):
            data["title"] = build_fallback_title(
                data["hcp_name"],
                data["interaction_type"],
                data["interaction_date"],
                data.get("topics_discussed"),
            )
        else:
            data["title"] = data["title"].strip()[:120]
        interaction = await interaction_repository.create_interaction(db, data)
        logger.info("Logged interaction id=%s (title=%s)", interaction.id, interaction.title)
        return interaction
    except SQLAlchemyError:
        logger.exception("Service failed to log interaction.")
        raise


async def get_interaction(db: Session, interaction_id: int) -> Interaction:
    """Return an interaction by ID or raise InteractionNotFoundError."""
    try:
        interaction = await interaction_repository.get_interaction_by_id(db, interaction_id)
    except SQLAlchemyError:
        logger.exception("Service failed to retrieve interaction id=%s", interaction_id)
        raise
    if interaction is None:
        logger.warning("Interaction not found (id=%s)", interaction_id)
        raise InteractionNotFoundError(f"Interaction {interaction_id} not found.")
    return interaction


async def list_interactions(
    db: Session,
    *,
    hcp_name: str | None = None,
    interaction_date: date | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[Interaction]:
    """List interactions matching optional search filters asynchronously."""
    try:
        return await interaction_repository.list_interactions(
            db,
            hcp_name=hcp_name,
            interaction_date=interaction_date,
            limit=limit,
            offset=offset,
        )
    except SQLAlchemyError:
        logger.exception("Service failed to list interactions.")
        raise


async def edit_interaction(
    db: Session,
    interaction_id: int,
    payload: InteractionUpdate,
) -> Interaction:
    """Partially update an existing interaction; requires at least one field."""
    updates = payload.model_dump(exclude_unset=True)
    if not updates:
        logger.warning("Empty update payload rejected for interaction id=%s", interaction_id)
        raise ValueError("At least one field must be provided to update.")
    if "title" in updates and updates["title"] is not None:
        cleaned_title = updates["title"].strip()[:120]
        updates["title"] = cleaned_title or None
    interaction = await get_interaction(db, interaction_id)
    try:
        return await interaction_repository.update_interaction(db, interaction, updates)
    except SQLAlchemyError:
        logger.exception("Service failed to update interaction id=%s", interaction_id)
        raise


async def clear_interaction_form_state() -> ClearFormResponse:
    """Return an empty form payload without modifying or deleting saved records."""
    logger.info("Cleared unsaved interaction form state.")
    return ClearFormResponse(form_state={name: None for name in FORM_FIELD_NAMES})


async def build_interaction_preview(
    payload: InteractionPreviewRequest,
    *,
    is_saved: bool = False,
) -> InteractionPreviewResponse:
    """Generate a read-only preview payload without saving or mutating the database."""
    raw = payload.model_dump(mode="json")
    record_id = raw.pop("id", None)
    fields = {name: raw.get(name) for name in FORM_FIELD_NAMES}
    logger.debug("Built interaction preview (is_saved=%s, id=%s)", is_saved, record_id)
    return InteractionPreviewResponse(
        is_saved=is_saved,
        id=record_id,
        generated_at=datetime.now(UTC),
        fields=fields,
    )


async def get_saved_interaction_preview(
    db: Session,
    interaction_id: int,
) -> InteractionPreviewResponse:
    """Load a saved interaction and render it as a read-only preview."""
    interaction = await get_interaction(db, interaction_id)
    preview_request = InteractionPreviewRequest(
        id=interaction.id,
        **{name: getattr(interaction, name) for name in FORM_FIELD_NAMES},
    )
    return await build_interaction_preview(preview_request, is_saved=True)
