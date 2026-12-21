import logging
from datetime import date

from fastapi import HTTPException, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.schemas.interaction import (
    ClearFormResponse,
    InteractionCreate,
    InteractionPreviewRequest,
    InteractionPreviewResponse,
    InteractionResponse,
    InteractionUpdate,
)
from app.services import interaction_service
from app.services.interaction_service import InteractionNotFoundError

logger = logging.getLogger(__name__)


def _to_interaction_response(interaction) -> InteractionResponse:
    """Serialize an interaction and supply a display title for legacy NULL rows."""
    response = InteractionResponse.model_validate(interaction)
    if not response.title:
        response.title = interaction_service.build_fallback_title(
            response.hcp_name,
            response.interaction_type,
            response.interaction_date,
            response.topics_discussed,
        )
    return response


async def create_interaction(db: Session, payload: InteractionCreate) -> InteractionResponse:
    """Create a new interaction asynchronously and return the serialized response."""
    try:
        interaction = await interaction_service.log_interaction(db, payload)
        return _to_interaction_response(interaction)
    except SQLAlchemyError as exc:
        logger.exception("Database error while creating interaction.")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to save interaction record.",
        ) from exc
    except Exception as exc:
        logger.exception("Unexpected error while creating interaction.")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to save interaction record.",
        ) from exc


async def list_interactions(
    db: Session,
    *,
    hcp_name: str | None = None,
    interaction_date: date | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[InteractionResponse]:
    """Retrieve interactions asynchronously matching optional query filters."""
    try:
        interactions = await interaction_service.list_interactions(
            db,
            hcp_name=hcp_name,
            interaction_date=interaction_date,
            limit=limit,
            offset=offset,
        )
        return [_to_interaction_response(item) for item in interactions]
    except SQLAlchemyError as exc:
        logger.exception("Database error while listing interactions.")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve interactions.",
        ) from exc
    except Exception as exc:
        logger.exception("Unexpected error while listing interactions.")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve interactions.",
        ) from exc


async def get_interaction(db: Session, interaction_id: int) -> InteractionResponse:
    """Fetch a single interaction record by ID asynchronously."""
    try:
        interaction = await interaction_service.get_interaction(db, interaction_id)
        return _to_interaction_response(interaction)
    except InteractionNotFoundError as exc:
        logger.warning("GET interaction not found (id=%s)", interaction_id)
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except SQLAlchemyError as exc:
        logger.exception("Database error while retrieving interaction id=%s", interaction_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve interaction record.",
        ) from exc
    except Exception as exc:
        logger.exception("Unexpected error while retrieving interaction id=%s", interaction_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve interaction record.",
        ) from exc


async def update_interaction(
    db: Session,
    interaction_id: int,
    payload: InteractionUpdate,
) -> InteractionResponse:
    """Update an existing interaction record asynchronously with partial fields."""
    try:
        interaction = await interaction_service.edit_interaction(db, interaction_id, payload)
        return _to_interaction_response(interaction)
    except ValueError as exc:
        logger.warning("Invalid PATCH payload for interaction id=%s: %s", interaction_id, exc)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except InteractionNotFoundError as exc:
        logger.warning("PATCH interaction not found (id=%s)", interaction_id)
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except SQLAlchemyError as exc:
        logger.exception("Database error while updating interaction id=%s", interaction_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update interaction record.",
        ) from exc
    except Exception as exc:
        logger.exception("Unexpected error while updating interaction id=%s", interaction_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update interaction record.",
        ) from exc


async def clear_form() -> ClearFormResponse:
    """Reset the unsaved interaction form state asynchronously."""
    try:
        return await interaction_service.clear_interaction_form_state()
    except Exception as exc:
        logger.exception("Unexpected error while clearing interaction form state.")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to clear interaction form state.",
        ) from exc


async def preview_unsaved_interaction(
    payload: InteractionPreviewRequest,
) -> InteractionPreviewResponse:
    """Generate a read-only preview for unsaved form fields asynchronously."""
    try:
        return await interaction_service.build_interaction_preview(payload, is_saved=False)
    except Exception as exc:
        logger.exception("Unexpected error while previewing unsaved interaction.")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate interaction preview.",
        ) from exc


async def preview_saved_interaction(
    db: Session,
    interaction_id: int,
) -> InteractionPreviewResponse:
    """Generate a read-only preview for an existing saved interaction asynchronously."""
    try:
        return await interaction_service.get_saved_interaction_preview(db, interaction_id)
    except InteractionNotFoundError as exc:
        logger.warning("Preview interaction not found (id=%s)", interaction_id)
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except SQLAlchemyError as exc:
        logger.exception(
            "Database error while generating preview for interaction id=%s", interaction_id
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate interaction preview.",
        ) from exc
    except Exception as exc:
        logger.exception(
            "Unexpected error while generating preview for interaction id=%s", interaction_id
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate interaction preview.",
        ) from exc
