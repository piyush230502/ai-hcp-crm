from datetime import date

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.controllers import interaction_controller
from app.core.security import require_admin_session
from app.db.session import get_db
from app.schemas.interaction import (
    ClearFormResponse,
    InteractionCreate,
    InteractionPreviewRequest,
    InteractionPreviewResponse,
    InteractionResponse,
    InteractionUpdate,
)

router = APIRouter(
    prefix="/interactions",
    tags=["interactions"],
    dependencies=[Depends(require_admin_session)],
)


@router.post(
    "/clear",
    response_model=ClearFormResponse,
    status_code=status.HTTP_200_OK,
    summary="Clear unsaved interaction form state",
)
async def clear_interaction_form() -> ClearFormResponse:
    """Reset the unsaved interaction form without deleting saved records."""
    return await interaction_controller.clear_form()


@router.post(
    "/preview",
    response_model=InteractionPreviewResponse,
    status_code=status.HTTP_200_OK,
    summary="Preview an unsaved interaction form without saving",
)
async def preview_interaction(
    payload: InteractionPreviewRequest,
) -> InteractionPreviewResponse:
    """Render a read-only preview of an unsaved interaction draft."""
    return await interaction_controller.preview_unsaved_interaction(payload)


@router.post(
    "",
    response_model=InteractionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Log a new HCP interaction",
)
async def create_interaction(
    payload: InteractionCreate,
    db: Session = Depends(get_db),
) -> InteractionResponse:
    """Persist a new HCP interaction record."""
    return await interaction_controller.create_interaction(db, payload)


@router.get(
    "",
    response_model=list[InteractionResponse],
    status_code=status.HTTP_200_OK,
    summary="List logged HCP interactions",
)
async def list_interactions(
    hcp_name: str | None = Query(default=None),
    interaction_date: date | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> list[InteractionResponse]:
    """List saved HCP interactions with optional filters and pagination."""
    return await interaction_controller.list_interactions(
        db,
        hcp_name=hcp_name,
        interaction_date=interaction_date,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/{interaction_id}/preview",
    response_model=InteractionPreviewResponse,
    status_code=status.HTTP_200_OK,
    summary="Preview a saved interaction without modifying it",
)
async def preview_saved_interaction(
    interaction_id: int,
    db: Session = Depends(get_db),
) -> InteractionPreviewResponse:
    """Render a read-only preview for a saved interaction record."""
    return await interaction_controller.preview_saved_interaction(db, interaction_id)


@router.get(
    "/{interaction_id}",
    response_model=InteractionResponse,
    status_code=status.HTTP_200_OK,
    summary="Get an HCP interaction by ID",
)
async def get_interaction(
    interaction_id: int,
    db: Session = Depends(get_db),
) -> InteractionResponse:
    """Fetch a single saved interaction record by its ID."""
    return await interaction_controller.get_interaction(db, interaction_id)


@router.patch(
    "/{interaction_id}",
    response_model=InteractionResponse,
    status_code=status.HTTP_200_OK,
    summary="Edit an existing HCP interaction",
)
async def update_interaction(
    interaction_id: int,
    payload: InteractionUpdate,
    db: Session = Depends(get_db),
) -> InteractionResponse:
    """Partially update an existing saved interaction record."""
    return await interaction_controller.update_interaction(db, interaction_id, payload)
