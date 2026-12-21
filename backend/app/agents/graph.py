import json
import logging
from collections.abc import Sequence
from datetime import date
from typing import Annotated, Any, TypedDict

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import (
    AIMessage,
    BaseMessage,
    HumanMessage,
    ToolMessage,
)
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.tools import BaseTool
from langchain_openai import ChatOpenAI
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode, tools_condition
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.agents.prompts import (
    FIELD_EXTRACTION_PROMPT,
    INTERACTION_AGENT_SYSTEM_PROMPT,
)
from app.agents.tools import build_interaction_tools
from app.core.config import settings
from app.schemas.agent import (
    AgentChatRequest,
    AgentChatResponse,
    ExtractedInteractionFields,
    ModelVariant,
)
from app.schemas.interaction import (
    FORM_FIELD_NAMES,
    InteractionPreviewResponse,
    InteractionResponse,
)

logger = logging.getLogger(__name__)

# Pass prompt bodies as template variables so literal braces (e.g., "{name, quantity}"
# or JSON state) are never misinterpreted as LangChain format placeholders.
AGENT_CHAT_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "{system_prompt}\n"
            "Reference date: {reference_date}\n"
            "Active saved interaction_id: {active_interaction_id}\n"
            "Current form state (JSON): {current_form_state_json}",
        ),
        MessagesPlaceholder(variable_name="messages"),
    ]
)

EXTRACTION_CHAT_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "{extraction_prompt}\nReference date: {reference_date}",
        ),
        ("human", "{user_message}"),
    ]
)


class AgentConfigurationError(RuntimeError):
    """Raised when the configured LLM provider is missing required credentials."""


class InteractionAgentState(TypedDict):
    """Shared state passed across LangGraph nodes for a single chat turn."""

    messages: Annotated[list[BaseMessage], add_messages]
    user_message: str
    current_form_state: dict[str, Any]
    active_interaction_id: int | None
    reference_date: str
    extracted_fields: dict[str, Any]
    form_state: dict[str, Any]
    tools_used: list[str]
    action: str
    saved_interaction: dict[str, Any] | None
    preview_data: dict[str, Any] | None
    cleared: bool


def resolve_model_name(model_variant: ModelVariant = "primary") -> str:
    """Map the requested logical model variant to the configured OpenAI model ID."""
    if model_variant == "optional":
        return settings.OPENAI_OPTIONAL_MODEL
    return settings.OPENAI_PRIMARY_MODEL


def create_chat_model(model_variant: ModelVariant = "primary") -> ChatOpenAI:
    """Instantiate the OpenAI chat model after verifying credentials are present."""
    if not settings.OPENAI_API_KEY:
        logger.error("OPENAI_API_KEY is missing; cannot initialize chat model.")
        raise AgentConfigurationError(
            "OPENAI_API_KEY is not configured. Set it in backend/.env before calling the AI agent."
        )
    model_name = resolve_model_name(model_variant)
    try:
        logger.info("Initializing ChatOpenAI model=%s (variant=%s)", model_name, model_variant)
        return ChatOpenAI(
            model=model_name,
            api_key=settings.OPENAI_API_KEY,
        )
    except Exception:
        logger.exception("Failed to initialize ChatOpenAI model=%s", model_name)
        raise


def _empty_form_state() -> dict[str, Any]:
    """Return a clean form dictionary with every known field set to None."""
    return {name: None for name in FORM_FIELD_NAMES}


def _normalize_form_state(raw: dict[str, Any] | None) -> dict[str, Any]:
    """Keep only known form keys and fill missing keys with None."""
    state = _empty_form_state()
    if raw:
        for name in FORM_FIELD_NAMES:
            if name in raw:
                state[name] = raw[name]
    return state


def _parse_tool_payload(content: Any) -> dict[str, Any] | None:
    """Safely parse a ToolMessage payload returned as a dict or JSON string."""
    if isinstance(content, dict):
        return content
    if isinstance(content, str):
        try:
            parsed = json.loads(content)
            return parsed if isinstance(parsed, dict) else None
        except json.JSONDecodeError:
            logger.warning("Failed to decode ToolMessage JSON payload.")
            return None
    return None


def _extract_text_content(content: Any) -> str:
    """Extract only plain user-facing text from string or structured content blocks."""
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, str):
                text = block.strip()
                if text:
                    parts.append(text)
            elif isinstance(block, dict) and block.get("type") == "text":
                text = block.get("text")
                if isinstance(text, str) and text.strip():
                    parts.append(text.strip())
        return "\n\n".join(parts)
    return ""


def build_interaction_graph(
    db: Session,
    *,
    llm: BaseChatModel | None = None,
    model_variant: ModelVariant = "primary",
    extra_tools: Sequence[BaseTool] | None = None,
):
    """Build and compile the LangGraph StateGraph for the HCP interaction agent."""
    try:
        chat_model = llm if llm is not None else create_chat_model(model_variant)
        tools = build_interaction_tools(db, extra_tools=extra_tools)
        model_with_tools = chat_model.bind_tools(tools)
        structured_extractor = chat_model.with_structured_output(ExtractedInteractionFields)
        tool_node = ToolNode(tools)
        logger.debug(
            "Building interaction graph (model_variant=%s, tool_count=%d)",
            model_variant,
            len(tools),
        )
    except AgentConfigurationError:
        raise
    except Exception:
        logger.exception("Failed to prepare LLM or tools for interaction graph.")
        raise

    async def agent_node(state: InteractionAgentState) -> dict[str, Any]:
        """Format dynamic system/history prompt via ChatPromptTemplate and call the LLM."""
        try:
            prompt_messages = AGENT_CHAT_PROMPT.format_messages(
                system_prompt=INTERACTION_AGENT_SYSTEM_PROMPT,
                reference_date=state["reference_date"],
                active_interaction_id=state["active_interaction_id"],
                current_form_state_json=json.dumps(
                    state["current_form_state"], default=str
                ),
                messages=state["messages"],
            )
            logger.debug(
                "Invoking agent LLM (messages=%d, active_interaction_id=%s)",
                len(prompt_messages),
                state["active_interaction_id"],
            )
            response = await model_with_tools.ainvoke(prompt_messages)
            tool_calls = getattr(response, "tool_calls", None) or []
            logger.info(
                "Agent LLM responded (tool_calls=%d)",
                len(tool_calls),
            )
            return {"messages": [response]}
        except Exception:
            logger.exception(
                "Error inside agent_node (active_interaction_id=%s, model_variant=%s)",
                state["active_interaction_id"],
                model_variant,
            )
            raise

    async def run_tools_node(state: InteractionAgentState) -> dict[str, Any]:
        """Execute LLM-requested tools asynchronously and fold results into graph state."""
        try:
            tool_output = await tool_node.ainvoke(state)
        except Exception:
            logger.exception("ToolNode execution failed.")
            raise

        new_messages = tool_output.get("messages", [])
        tools_used = list(state["tools_used"])
        action = state["action"]
        saved_interaction = state["saved_interaction"]
        preview_data = state["preview_data"]
        cleared = state["cleared"]
        form_state = dict(state["form_state"])

        for msg in new_messages:
            if not isinstance(msg, ToolMessage):
                continue
            payload = _parse_tool_payload(msg.content)
            if not payload:
                logger.warning("Ignoring unparseable output from tool=%s", msg.name)
                continue
            tool_name = payload.get("tool") or msg.name or "unknown"
            tools_used.append(tool_name)
            if not payload.get("ok"):
                logger.warning(
                    "Tool returned error (tool=%s, error=%s)",
                    tool_name,
                    payload.get("error"),
                )
                continue

            logger.info("Tool executed successfully (tool=%s)", tool_name)
            if tool_name == "clear_previous_interaction":
                cleared = True
                action = "clear_form"
                saved_interaction = None
                preview_data = None
                form_state = _empty_form_state()
            elif tool_name == "edit_interaction" and "interaction" in payload:
                cleared = False
                action = "edit_interaction"
                saved_interaction = payload["interaction"]
                form_state = _normalize_form_state(saved_interaction)
            elif tool_name == "log_interaction" and "interaction" in payload:
                cleared = False
                action = "log_interaction"
                saved_interaction = payload["interaction"]
                form_state = _normalize_form_state(saved_interaction)
            elif tool_name == "preview_interaction_form" and "preview" in payload:
                action = "preview_form"
                preview_data = payload["preview"]

        return {
            "messages": new_messages,
            "tools_used": tools_used,
            "action": action,
            "saved_interaction": saved_interaction,
            "preview_data": preview_data,
            "cleared": cleared,
            "form_state": form_state,
        }

    async def extract_fields_node(state: InteractionAgentState) -> dict[str, Any]:
        """Extract structured interaction fields asynchronously via ChatPromptTemplate."""
        if state["cleared"]:
            logger.info("Skipping field extraction because form was cleared.")
            return {
                "extracted_fields": ExtractedInteractionFields().model_dump(mode="json"),
                "form_state": _empty_form_state(),
                "action": "clear_form",
            }

        try:
            extraction_messages = EXTRACTION_CHAT_PROMPT.format_messages(
                extraction_prompt=FIELD_EXTRACTION_PROMPT,
                reference_date=state["reference_date"],
                user_message=state["user_message"],
            )
            extracted = await structured_extractor.ainvoke(extraction_messages)
            extracted_model = (
                extracted
                if isinstance(extracted, ExtractedInteractionFields)
                else ExtractedInteractionFields.model_validate(extracted)
            )
            extracted_dict = extracted_model.model_dump(mode="json")
        except Exception:
            logger.exception(
                "Structured field extraction failed (model_variant=%s)",
                model_variant,
            )
            raise

        populated_fields = [k for k, v in extracted_dict.items() if v is not None]
        logger.info("Extracted fields from user message: %s", populated_fields)

        # Saved DB state takes precedence after log/edit; otherwise merge non-null fields over current form.
        merged_form = _normalize_form_state(state["form_state"])
        has_new_values = False
        if state["saved_interaction"] is None:
            for field_name, value in extracted_dict.items():
                if field_name in FORM_FIELD_NAMES and value is not None:
                    merged_form[field_name] = value
                    has_new_values = True
        else:
            merged_form = _normalize_form_state(state["saved_interaction"])

        action = state["action"]
        if action == "none" and has_new_values:
            action = "populate_form"

        return {
            "extracted_fields": extracted_dict,
            "form_state": merged_form,
            "action": action,
        }

    graph = StateGraph(InteractionAgentState)
    graph.add_node("agent", agent_node)
    graph.add_node("tools", run_tools_node)
    graph.add_node("extract_fields", extract_fields_node)

    graph.add_edge(START, "agent")
    graph.add_conditional_edges(
        "agent",
        tools_condition,
        {"tools": "tools", END: "extract_fields"},
    )
    graph.add_edge("tools", "agent")
    graph.add_edge("extract_fields", END)

    return graph.compile()


async def run_interaction_agent(
    db: Session,
    request: AgentChatRequest,
    *,
    llm: BaseChatModel | None = None,
    extra_tools: Sequence[BaseTool] | None = None,
) -> AgentChatResponse:
    """Execute one conversational turn asynchronously through the LangGraph agent."""
    model_name = resolve_model_name(request.model_variant)
    logger.info(
        "Starting agent turn (model=%s, variant=%s, active_interaction_id=%s, history_len=%d)",
        model_name,
        request.model_variant,
        request.active_interaction_id,
        len(request.history or []),
    )

    try:
        compiled = build_interaction_graph(
            db,
            llm=llm,
            model_variant=request.model_variant,
            extra_tools=extra_tools,
        )

        history_messages: list[BaseMessage] = []
        for item in request.history or []:
            if item.role == "user":
                history_messages.append(HumanMessage(content=item.content))
            else:
                history_messages.append(AIMessage(content=item.content))
        history_messages.append(HumanMessage(content=request.message))

        initial_form = _normalize_form_state(request.current_form_state)
        final_state = await compiled.ainvoke(
            {
                "messages": history_messages,
                "user_message": request.message,
                "current_form_state": initial_form,
                "active_interaction_id": request.active_interaction_id,
                "reference_date": date.today().isoformat(),
                "extracted_fields": ExtractedInteractionFields().model_dump(mode="json"),
                "form_state": initial_form,
                "tools_used": [],
                "action": "none",
                "saved_interaction": None,
                "preview_data": None,
                "cleared": False,
            }
        )

        reply = ""
        for msg in reversed(final_state["messages"]):
            if isinstance(msg, AIMessage):
                text = _extract_text_content(msg.content)
                if text:
                    reply = text
                    break

        saved_interaction = (
            InteractionResponse.model_validate(final_state["saved_interaction"])
            if final_state["saved_interaction"] is not None
            else None
        )
        preview_data = (
            InteractionPreviewResponse.model_validate(final_state["preview_data"])
            if final_state["preview_data"] is not None
            else None
        )

        response = AgentChatResponse(
            reply=reply,
            extracted_fields=ExtractedInteractionFields.model_validate(
                final_state["extracted_fields"]
            ),
            form_state=final_state["form_state"],
            action=final_state["action"],
            saved_interaction=saved_interaction,
            preview_data=preview_data,
            cleared=final_state["cleared"],
            tools_used=final_state["tools_used"],
            model_used=model_name,
        )
        logger.info(
            "Completed agent turn (model=%s, action=%s, tools_used=%s, cleared=%s, saved_id=%s)",
            response.model_used,
            response.action,
            response.tools_used,
            response.cleared,
            response.saved_interaction.id if response.saved_interaction else None,
        )
        return response
    except AgentConfigurationError:
        logger.error("Agent configuration error during turn (model=%s)", model_name)
        raise
    except ValidationError:
        logger.exception("Failed to validate final agent response payload (model=%s)", model_name)
        raise
    except Exception:
        logger.exception(
            "Agent turn failed (model=%s, variant=%s, active_interaction_id=%s)",
            model_name,
            request.model_variant,
            request.active_interaction_id,
        )
        raise
