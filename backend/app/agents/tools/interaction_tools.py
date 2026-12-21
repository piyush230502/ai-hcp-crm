import logging
from collections.abc import Sequence
from typing import Any

from langchain_core.tools import BaseTool, StructuredTool
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.schemas.interaction import (
    InteractionCreate,
    InteractionPreviewRequest,
    InteractionResponse,
    InteractionUpdate,
    SampleDistributedItem,
    SentimentType,
)
from app.services import interaction_service
from app.services.interaction_service import InteractionNotFoundError

logger = logging.getLogger(__name__)


class LogInteractionToolInput(BaseModel):
    """Input schema for saving a new HCP interaction."""

    title: str | None = Field(
        default=None,
        max_length=120,
        description="Short 3-6 word factual title for the history sidebar.",
    )
    hcp_name: str = Field(..., description="Full name of the Healthcare Professional.")
    interaction_type: str = Field(..., description="Type such as Meeting, Call, Email.")
    interaction_date: str = Field(..., description="ISO date YYYY-MM-DD.")
    interaction_time: str | None = Field(default=None, description="ISO time HH:MM[:SS].")
    attendees: list[str] | None = None
    topics_discussed: str | None = None
    materials_shared: list[str] | None = None
    samples_distributed: list[str | SampleDistributedItem] | None = None
    hcp_sentiment: SentimentType | None = None
    outcomes: str | None = None
    follow_up_actions: str | None = None
    ai_summary: str | None = None


class EditInteractionToolInput(BaseModel):
    """Input schema for partially updating an existing saved interaction."""

    interaction_id: int = Field(..., ge=1, description="ID of the saved interaction to edit.")
    title: str | None = Field(default=None, max_length=120)
    hcp_name: str | None = None
    interaction_type: str | None = None
    interaction_date: str | None = Field(default=None, description="ISO date YYYY-MM-DD.")
    interaction_time: str | None = Field(default=None, description="ISO time HH:MM[:SS].")
    attendees: list[str] | None = None
    topics_discussed: str | None = None
    materials_shared: list[str] | None = None
    samples_distributed: list[str | SampleDistributedItem] | None = None
    hcp_sentiment: SentimentType | None = None
    outcomes: str | None = None
    follow_up_actions: str | None = None
    ai_summary: str | None = None


class ClearPreviousInteractionToolInput(BaseModel):
    """Input schema for resetting the unsaved form state."""

    reason: str | None = Field(
        default=None,
        description="Optional short note explaining why the form is being cleared.",
    )


class PreviewInteractionToolInput(BaseModel):
    """Input schema for generating a read-only interaction preview."""

    id: int | None = None
    hcp_name: str | None = None
    interaction_type: str | None = None
    interaction_date: str | None = None
    interaction_time: str | None = None
    attendees: list[str] | None = None
    topics_discussed: str | None = None
    materials_shared: list[str] | None = None
    samples_distributed: list[str | SampleDistributedItem] | None = None
    hcp_sentiment: SentimentType | None = None
    outcomes: str | None = None
    follow_up_actions: str | None = None
    ai_summary: str | None = None


def build_interaction_tools(
    db: Session,
    extra_tools: Sequence[BaseTool] | None = None,
) -> list[BaseTool]:
    """Create the four async HCP interaction tools backed by the service layer.

    Pass `extra_tools` to register future tools without altering graph orchestration.
    """

    async def log_interaction(**kwargs: Any) -> dict[str, Any]:
        """Validate and persist a new interaction record asynchronously."""
        try:
            payload = InteractionCreate.model_validate(kwargs)
            record = await interaction_service.log_interaction(db, payload)
            logger.info("Tool log_interaction saved record id=%s", record.id)
        except ValidationError as exc:
            logger.warning("Tool log_interaction validation failed: %s", exc.errors())
            return {"ok": False, "tool": "log_interaction", "error": exc.errors()}
        except SQLAlchemyError:
            logger.exception("Database error in tool log_interaction.")
            return {
                "ok": False,
                "tool": "log_interaction",
                "error": "Database error while saving the interaction.",
            }
        except Exception:
            logger.exception("Unexpected error in tool log_interaction.")
            return {
                "ok": False,
                "tool": "log_interaction",
                "error": "Unexpected error while saving the interaction.",
            }
        return {
            "ok": True,
            "tool": "log_interaction",
            "interaction": _serialize_record(record),
        }

    async def edit_interaction(interaction_id: int, **kwargs: Any) -> dict[str, Any]:
        """Validate and apply partial updates to an existing interaction asynchronously."""
        # Ignore null args from LLM tool calls so omitted fields are not overwritten.
        updates = {k: v for k, v in kwargs.items() if v is not None}
        try:
            payload = InteractionUpdate.model_validate(updates)
            record = await interaction_service.edit_interaction(db, interaction_id, payload)
            logger.info(
                "Tool edit_interaction updated record id=%s (fields=%s)",
                record.id,
                list(updates.keys()),
            )
        except (ValidationError, ValueError) as exc:
            error = exc.errors() if isinstance(exc, ValidationError) else str(exc)
            logger.warning(
                "Tool edit_interaction invalid input (id=%s): %s", interaction_id, error
            )
            return {"ok": False, "tool": "edit_interaction", "error": error}
        except InteractionNotFoundError as exc:
            logger.warning("Tool edit_interaction not found (id=%s): %s", interaction_id, exc)
            return {"ok": False, "tool": "edit_interaction", "error": str(exc)}
        except SQLAlchemyError:
            logger.exception("Database error in tool edit_interaction (id=%s).", interaction_id)
            return {
                "ok": False,
                "tool": "edit_interaction",
                "error": "Database error while updating the interaction.",
            }
        except Exception:
            logger.exception("Unexpected error in tool edit_interaction (id=%s).", interaction_id)
            return {
                "ok": False,
                "tool": "edit_interaction",
                "error": "Unexpected error while updating the interaction.",
            }
        return {
            "ok": True,
            "tool": "edit_interaction",
            "interaction": _serialize_record(record),
        }

    async def clear_previous_interaction(reason: str | None = None) -> dict[str, Any]:
        """Clear unsaved form state without deleting saved database records."""
        try:
            result = await interaction_service.clear_interaction_form_state()
            logger.info("Tool clear_previous_interaction executed (reason=%s)", reason)
        except Exception:
            logger.exception("Unexpected error in tool clear_previous_interaction.")
            return {
                "ok": False,
                "tool": "clear_previous_interaction",
                "error": "Unexpected error while clearing the form state.",
            }
        return {
            "ok": True,
            "tool": "clear_previous_interaction",
            "reason": reason,
            "cleared": result.cleared,
            "message": result.message,
            "form_state": result.form_state,
        }

    async def preview_interaction_form(**kwargs: Any) -> dict[str, Any]:
        """Build a read-only preview for either a saved record or an unsaved draft."""
        try:
            payload = InteractionPreviewRequest.model_validate(kwargs)
            if payload.id is not None:
                preview = await interaction_service.get_saved_interaction_preview(db, payload.id)
                logger.info("Tool preview_interaction_form built saved preview (id=%s)", payload.id)
                return {
                    "ok": True,
                    "tool": "preview_interaction_form",
                    "preview": preview.model_dump(mode="json"),
                }
            preview = await interaction_service.build_interaction_preview(payload, is_saved=False)
            logger.info("Tool preview_interaction_form built unsaved preview")
        except ValidationError as exc:
            logger.warning("Tool preview_interaction_form validation failed: %s", exc.errors())
            return {
                "ok": False,
                "tool": "preview_interaction_form",
                "error": exc.errors(),
            }
        except InteractionNotFoundError as exc:
            logger.warning("Tool preview_interaction_form not found: %s", exc)
            return {
                "ok": False,
                "tool": "preview_interaction_form",
                "error": str(exc),
            }
        except SQLAlchemyError:
            logger.exception("Database error in tool preview_interaction_form.")
            return {
                "ok": False,
                "tool": "preview_interaction_form",
                "error": "Database error while generating the interaction preview.",
            }
        except Exception:
            logger.exception("Unexpected error in tool preview_interaction_form.")
            return {
                "ok": False,
                "tool": "preview_interaction_form",
                "error": "Unexpected error while generating the interaction preview.",
            }
        return {
            "ok": True,
            "tool": "preview_interaction_form",
            "preview": preview.model_dump(mode="json"),
        }

    tools: list[BaseTool] = [
        StructuredTool.from_function(
            coroutine=log_interaction,
            name="log_interaction",
            description=(
                "Save a new HCP interaction record. Requires hcp_name, "
                "interaction_type, and interaction_date (YYYY-MM-DD). "
                "Never invent missing values."
            ),
            args_schema=LogInteractionToolInput,
        ),
        StructuredTool.from_function(
            coroutine=edit_interaction,
            name="edit_interaction",
            description=(
                "Update an existing saved HCP interaction record by interaction_id. "
                "Only pass the fields that should change."
            ),
            args_schema=EditInteractionToolInput,
        ),
        StructuredTool.from_function(
            coroutine=clear_previous_interaction,
            name="clear_previous_interaction",
            description=(
                "Clear the currently populated unsaved interaction form state so the "
                "user can start over. Does NOT delete any saved database record."
            ),
            args_schema=ClearPreviousInteractionToolInput,
        ),
        StructuredTool.from_function(
            coroutine=preview_interaction_form,
            name="preview_interaction_form",
            description=(
                "Build a read-only print-style preview of the interaction form. "
                "Does NOT save or modify any interaction record."
            ),
            args_schema=PreviewInteractionToolInput,
        ),
    ]
    if extra_tools:
        tools.extend(extra_tools)
    return tools


def _serialize_record(record: Any) -> dict[str, Any]:
    """Serialize an ORM Interaction instance to a JSON-compatible dictionary."""
    return InteractionResponse.model_validate(record).model_dump(mode="json")
