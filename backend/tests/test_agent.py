import asyncio
from typing import Any

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_core.runnables import RunnableLambda
from langchain_core.tools import StructuredTool
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.agents.graph import (
    AgentConfigurationError,
    resolve_model_name,
    run_interaction_agent,
)
from app.agents.tools import build_interaction_tools
from app.core.config import settings
from app.core.security import require_admin_session
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.schemas.agent import AgentChatRequest, ExtractedInteractionFields
from app.services import interaction_service


class FakeChatModel:
    """Minimal deterministic async-compatible chat model for LangGraph unit tests."""

    def __init__(
        self,
        responses: list[AIMessage],
        extracted: ExtractedInteractionFields | None = None,
        delay_seconds: float = 0.0,
    ):
        self._responses = list(responses)
        self._extracted = extracted or ExtractedInteractionFields()
        self._delay_seconds = delay_seconds
        self.agent_prompts: list[list[Any]] = []
        self.extraction_prompts: list[list[Any]] = []

    def bind_tools(self, tools):
        async def _ainvoke(messages):
            self.agent_prompts.append(list(messages))
            if self._delay_seconds:
                await asyncio.sleep(self._delay_seconds)
            if not self._responses:
                return AIMessage(content="Done.")
            return self._responses.pop(0)

        def _invoke(messages):
            self.agent_prompts.append(list(messages))
            if not self._responses:
                return AIMessage(content="Done.")
            return self._responses.pop(0)

        return RunnableLambda(_invoke, afunc=_ainvoke)

    def with_structured_output(self, schema):
        async def _aextract(messages):
            self.extraction_prompts.append(list(messages))
            if self._delay_seconds:
                await asyncio.sleep(self._delay_seconds)
            return self._extracted

        def _extract(messages):
            self.extraction_prompts.append(list(messages))
            return self._extracted

        return RunnableLambda(_extract, afunc=_aextract)


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )
    Base.metadata.create_all(bind=engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def _tools_by_name(db_session, extra_tools=None) -> dict[str, Any]:
    return {
        tool.name: tool
        for tool in build_interaction_tools(db_session, extra_tools=extra_tools)
    }


def test_model_resolution_uses_verified_ids():
    assert resolve_model_name("primary") == "gpt-6-luna"
    assert resolve_model_name("optional") == "gpt-5.6-luna"


def test_all_four_tools_and_extensibility(db_session):
    async def _run():
        extra = StructuredTool.from_function(
            func=lambda note: {"ok": True, "tool": "custom_note", "note": note},
            name="custom_note",
            description="Test future tool extension.",
        )
        tools = _tools_by_name(db_session, extra_tools=[extra])
        assert set(tools) == {
            "log_interaction",
            "edit_interaction",
            "clear_previous_interaction",
            "preview_interaction_form",
            "custom_note",
        }

        # Missing required field fails gracefully without saving.
        bad_log = await tools["log_interaction"].ainvoke(
            {"hcp_name": "Dr. Amit", "interaction_type": "   ", "interaction_date": "2026-12-20"}
        )
        assert bad_log["ok"] is False
        assert await interaction_service.list_interactions(db_session) == []

        # Valid log persists via service layer.
        good_log = await tools["log_interaction"].ainvoke(
            {
                "hcp_name": "Dr. Amit",
                "interaction_type": "Meeting",
                "interaction_date": "2026-12-20",
                "hcp_sentiment": "Positive",
                "materials_shared": ["Product Brochure"],
            }
        )
        assert good_log["ok"] is True
        record_id = good_log["interaction"]["id"]

        # Partial edit preserves untouched fields.
        edited = await tools["edit_interaction"].ainvoke(
            {"interaction_id": record_id, "hcp_sentiment": "Neutral"}
        )
        assert edited["ok"] is True
        assert edited["interaction"]["hcp_sentiment"] == "Neutral"
        assert edited["interaction"]["materials_shared"] == ["Product Brochure"]

        missing_edit = await tools["edit_interaction"].ainvoke(
            {"interaction_id": 999, "outcomes": "Nope"}
        )
        assert missing_edit["ok"] is False

        # Clear resets form state and NEVER deletes saved record.
        cleared = await tools["clear_previous_interaction"].ainvoke({"reason": "Restart"})
        assert cleared["ok"] is True
        assert cleared["cleared"] is True
        assert cleared["form_state"]["hcp_name"] is None
        assert len(await interaction_service.list_interactions(db_session)) == 1

        # Preview never saves unsaved data.
        preview = await tools["preview_interaction_form"].ainvoke(
            {"hcp_name": "Dr. Unsaved", "topics_discussed": "Cardiology"}
        )
        assert preview["ok"] is True
        assert preview["preview"]["is_saved"] is False
        assert len(await interaction_service.list_interactions(db_session)) == 1

    asyncio.run(_run())


def test_graph_populates_form_without_fabricating_missing_fields(db_session):
    fake_llm = FakeChatModel(
        responses=[
            AIMessage(
                content="Captured Dr. Amit, positive sentiment, and Product Brochure. Please specify the interaction type before saving."
            )
        ],
        extracted=ExtractedInteractionFields(
            hcp_name="Dr. Amit",
            interaction_date="2026-12-20",
            hcp_sentiment="Positive",
            materials_shared=["Product Brochure"],
            ai_summary="Met Dr. Amit; positive feedback and shared Product Brochure.",
        ),
    )

    result = asyncio.run(
        run_interaction_agent(
            db_session,
            AgentChatRequest(
                message="Today I met Dr. Amit. Feedback was positive and he took a Product Brochure."
            ),
            llm=fake_llm,
        )
    )
    assert result.action == "populate_form"
    assert result.form_state["hcp_name"] == "Dr. Amit"
    assert result.form_state["interaction_type"] is None
    assert result.form_state["interaction_time"] is None
    assert result.form_state["samples_distributed"] is None
    assert result.saved_interaction is None
    assert result.model_used == "gpt-6-luna"


def test_graph_logs_edits_previews_and_clears_without_deleting_db(db_session):
    async def _run():
        # 1. Log interaction via tool call
        log_llm = FakeChatModel(
            responses=[
                AIMessage(
                    content="",
                    tool_calls=[
                        {
                            "id": "call_log_1",
                            "name": "log_interaction",
                            "args": {
                                "hcp_name": "Dr. Neha Verma",
                                "interaction_type": "Meeting",
                                "interaction_date": "2026-12-20",
                                "hcp_sentiment": "Positive",
                            },
                        }
                    ],
                ),
                AIMessage(content="Saved your meeting with Dr. Neha Verma."),
            ]
        )
        logged = await run_interaction_agent(
            db_session,
            AgentChatRequest(message="Log my positive meeting with Dr. Neha Verma today."),
            llm=log_llm,
        )
        assert logged.action == "log_interaction"
        assert logged.tools_used == ["log_interaction"]
        assert logged.saved_interaction is not None
        saved_id = logged.saved_interaction.id

        # 2. Edit interaction via tool call
        edit_llm = FakeChatModel(
            responses=[
                AIMessage(
                    content="",
                    tool_calls=[
                        {
                            "id": "call_edit_1",
                            "name": "edit_interaction",
                            "args": {
                                "interaction_id": saved_id,
                                "follow_up_actions": "Send clinical deck next week.",
                            },
                        }
                    ],
                ),
                AIMessage(content="Updated follow-up actions."),
            ]
        )
        edited = await run_interaction_agent(
            db_session,
            AgentChatRequest(
                message="Add follow-up: send clinical deck next week.",
                active_interaction_id=saved_id,
                current_form_state=logged.form_state,
            ),
            llm=edit_llm,
        )
        assert edited.action == "edit_interaction"
        assert edited.saved_interaction.follow_up_actions == "Send clinical deck next week."
        assert edited.form_state["hcp_name"] == "Dr. Neha Verma"

        # 3. Preview unsaved draft via tool call does not save extra rows
        preview_llm = FakeChatModel(
            responses=[
                AIMessage(
                    content="",
                    tool_calls=[
                        {
                            "id": "call_prev_1",
                            "name": "preview_interaction_form",
                            "args": {"hcp_name": "Dr. Draft Only"},
                        }
                    ],
                ),
                AIMessage(content="Here is your print-ready preview."),
            ]
        )
        previewed = await run_interaction_agent(
            db_session,
            AgentChatRequest(message="Preview this form."),
            llm=preview_llm,
        )
        assert previewed.action == "preview_form"
        assert previewed.preview_data is not None
        assert previewed.preview_data.is_saved is False
        assert len(await interaction_service.list_interactions(db_session)) == 1

        # 4. Clear form resets form_state even if extractor had values, and keeps DB record intact
        clear_llm = FakeChatModel(
            responses=[
                AIMessage(
                    content="",
                    tool_calls=[
                        {
                            "id": "call_clear_1",
                            "name": "clear_previous_interaction",
                            "args": {"reason": "User wants to restart"},
                        }
                    ],
                ),
                AIMessage(content="Cleared the form. Saved records were not deleted."),
            ],
            extracted=ExtractedInteractionFields(hcp_name="Should Not Repopulate"),
        )
        cleared = await run_interaction_agent(
            db_session,
            AgentChatRequest(
                message="Clear the previous form.",
                current_form_state=edited.form_state,
                active_interaction_id=saved_id,
                model_variant="optional",
            ),
            llm=clear_llm,
        )
        assert cleared.action == "clear_form"
        assert cleared.cleared is True
        assert cleared.form_state["hcp_name"] is None
        assert cleared.extracted_fields.hcp_name is None
        assert cleared.model_used == "gpt-5.6-luna"
        assert len(await interaction_service.list_interactions(db_session)) == 1

    asyncio.run(_run())


def test_agent_chat_endpoint_returns_503_when_api_key_missing(db_session, monkeypatch):
    monkeypatch.setattr(settings, "OPENAI_API_KEY", "")

    async def override_get_db():
        yield db_session

    async def override_auth():
        return {"sub": "admin", "exp": 9999999999}

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[require_admin_session] = override_auth
    try:
        with TestClient(app) as client:
            response = client.post(
                "/api/v1/agent/chat",
                json={"message": "Met Dr. Amit today."},
            )
        assert response.status_code == 503
        assert "OPENAI_API_KEY" in response.json()["detail"]
    finally:
        app.dependency_overrides.clear()


def test_chat_prompt_templates_handle_dynamic_vars_and_literal_braces(db_session):
    fake_llm = FakeChatModel(
        responses=[AIMessage(content="Noted the draft details.")],
        extracted=ExtractedInteractionFields(hcp_name="Dr. Kavita"),
    )

    result = asyncio.run(
        run_interaction_agent(
            db_session,
            AgentChatRequest(
                message="Met Dr. Kavita with sample note {dose: 10mg}",
                active_interaction_id=42,
                current_form_state={"hcp_name": "Dr. Kavita"},
            ),
            llm=fake_llm,
        )
    )

    assert result.action == "populate_form"
    assert len(fake_llm.agent_prompts) == 1
    agent_msgs = fake_llm.agent_prompts[0]
    assert isinstance(agent_msgs[0], SystemMessage)
    assert "Active saved interaction_id: 42" in agent_msgs[0].content
    assert "{name, quantity}" in agent_msgs[0].content
    assert isinstance(agent_msgs[-1], HumanMessage)
    assert "{dose: 10mg}" in agent_msgs[-1].content

    assert len(fake_llm.extraction_prompts) == 1
    ext_msgs = fake_llm.extraction_prompts[0]
    assert isinstance(ext_msgs[0], SystemMessage)
    assert "Reference date:" in ext_msgs[0].content
    assert isinstance(ext_msgs[1], HumanMessage)
    assert ext_msgs[1].content == "Met Dr. Kavita with sample note {dose: 10mg}"


def test_agent_chat_endpoint_logs_502_root_cause(db_session, monkeypatch, caplog):
    from app.services import agent_service

    async def boom(_db, _request):
        raise RuntimeError("Upstream OpenAI timeout")

    monkeypatch.setattr(agent_service, "chat_with_agent", boom)

    async def override_get_db():
        yield db_session

    async def override_auth():
        return {"sub": "admin", "exp": 9999999999}

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[require_admin_session] = override_auth
    try:
        with caplog.at_level("ERROR"), TestClient(app) as client:
            response = client.post(
                "/api/v1/agent/chat",
                json={"message": "Met Dr. Amit today."},
            )
        assert response.status_code == 502
        assert any("Returning 502" in rec.message for rec in caplog.records)
        assert any("Upstream OpenAI timeout" in rec.message for rec in caplog.records)
    finally:
        app.dependency_overrides.clear()


def test_concurrent_agent_turns_run_non_blocking(db_session):
    async def _run():
        llm_a = FakeChatModel(
            responses=[AIMessage(content="Reply A")],
            extracted=ExtractedInteractionFields(hcp_name="Dr. A"),
            delay_seconds=0.05,
        )
        llm_b = FakeChatModel(
            responses=[AIMessage(content="Reply B")],
            extracted=ExtractedInteractionFields(hcp_name="Dr. B"),
            delay_seconds=0.05,
        )
        res_a, res_b = await asyncio.gather(
            run_interaction_agent(db_session, AgentChatRequest(message="Met Dr. A"), llm=llm_a),
            run_interaction_agent(db_session, AgentChatRequest(message="Met Dr. B"), llm=llm_b),
        )
        assert res_a.form_state["hcp_name"] == "Dr. A"
        assert res_b.form_state["hcp_name"] == "Dr. B"

    asyncio.run(_run())


def test_reply_extracts_only_text_from_reasoning_content_blocks(db_session):
    structured_reply = [
        {
            "id": "rs_123",
            "summary": [],
            "type": "reasoning",
            "content": [],
            "encrypted_content": "secret_blob",
        },
        {
            "type": "text",
            "text": "I have the interaction details for Dr. Amit. Would you like me to save it?",
            "annotations": [],
            "id": "msg_123",
            "phase": "final_answer",
        },
    ]
    fake_llm = FakeChatModel(
        responses=[AIMessage(content=structured_reply)],
        extracted=ExtractedInteractionFields(hcp_name="Dr. Amit"),
    )

    result = asyncio.run(
        run_interaction_agent(
            db_session,
            AgentChatRequest(message="Today I met Dr. Amit."),
            llm=fake_llm,
        )
    )
    assert result.reply == (
        "I have the interaction details for Dr. Amit. Would you like me to save it?"
    )
    assert "encrypted_content" not in result.reply
    assert "reasoning" not in result.reply
