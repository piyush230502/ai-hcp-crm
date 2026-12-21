import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.dialects import mysql
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from sqlalchemy.schema import CreateIndex, CreateTable

from app.core.security import require_admin_session
from app.db.base import Base
from app.db.models import Interaction
from app.db.session import get_db
from app.main import app


@pytest.fixture
def client():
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

    async def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    async def override_auth():
        return {"sub": "admin", "exp": 9999999999}

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[require_admin_session] = override_auth
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def test_health_endpoint(client: TestClient):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_create_get_list_and_update_interaction(client: TestClient):
    payload = {
        "hcp_name": "  Dr. Amit Sharma  ",
        "interaction_type": "Meeting",
        "interaction_date": "2026-12-20",
        "interaction_time": "10:30:00",
        "attendees": ["Dr. Amit Sharma", "Field Rep"],
        "topics_discussed": "Discussed XYZ product efficacy and dosage.",
        "materials_shared": ["Product Brochure"],
        "samples_distributed": [{"name": "XYZ 10mg", "quantity": 2}],
        "hcp_sentiment": "Positive",
        "outcomes": "Requested follow-up clinical data.",
        "follow_up_actions": "Schedule next visit in 2 weeks.",
        "ai_summary": "Positive meeting with Dr. Amit about XYZ product.",
    }
    created = client.post("/api/v1/interactions", json=payload)
    assert created.status_code == 201
    data = created.json()
    assert data["id"] == 1
    assert data["hcp_name"] == "Dr. Amit Sharma"
    assert data["hcp_sentiment"] == "Positive"
    assert data["samples_distributed"] == [{"name": "XYZ 10mg", "quantity": 2}]

    fetched = client.get(f"/api/v1/interactions/{data['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["topics_discussed"] == payload["topics_discussed"]

    listed = client.get(
        "/api/v1/interactions",
        params={"hcp_name": "Amit", "interaction_date": "2026-12-20"},
    )
    assert listed.status_code == 200
    assert len(listed.json()) == 1

    updated = client.patch(
        f"/api/v1/interactions/{data['id']}",
        json={"hcp_sentiment": "Neutral", "outcomes": "Needs more trial info."},
    )
    assert updated.status_code == 200
    updated_data = updated.json()
    assert updated_data["hcp_sentiment"] == "Neutral"
    assert updated_data["outcomes"] == "Needs more trial info."
    assert updated_data["topics_discussed"] == payload["topics_discussed"]


def test_create_minimal_interaction_keeps_optional_fields_null(client: TestClient):
    response = client.post(
        "/api/v1/interactions",
        json={
            "hcp_name": "Dr. Priya Nair",
            "interaction_type": "Call",
            "interaction_date": "2026-12-20",
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert data["interaction_time"] is None
    assert data["hcp_sentiment"] is None
    assert data["samples_distributed"] is None
    assert data["ai_summary"] is None


def test_validation_and_error_handling(client: TestClient):
    missing_req = client.post(
        "/api/v1/interactions",
        json={"hcp_name": "Dr. Rao"},
    )
    assert missing_req.status_code == 422

    blank_name = client.post(
        "/api/v1/interactions",
        json={
            "hcp_name": "   ",
            "interaction_type": "Call",
            "interaction_date": "2026-12-20",
        },
    )
    assert blank_name.status_code == 422

    bad_sentiment = client.post(
        "/api/v1/interactions",
        json={
            "hcp_name": "Dr. Rao",
            "interaction_type": "Call",
            "interaction_date": "2026-12-20",
            "hcp_sentiment": "Excited",
        },
    )
    assert bad_sentiment.status_code == 422

    bad_sample_qty = client.post(
        "/api/v1/interactions",
        json={
            "hcp_name": "Dr. Rao",
            "interaction_type": "Call",
            "interaction_date": "2026-12-20",
            "samples_distributed": [{"name": "XYZ", "quantity": 0}],
        },
    )
    assert bad_sample_qty.status_code == 422

    created = client.post(
        "/api/v1/interactions",
        json={
            "hcp_name": "Dr. Rao",
            "interaction_type": "Call",
            "interaction_date": "2026-12-20",
        },
    ).json()

    empty_patch = client.patch(f"/api/v1/interactions/{created['id']}", json={})
    assert empty_patch.status_code == 400

    null_required = client.patch(
        f"/api/v1/interactions/{created['id']}",
        json={"hcp_name": None},
    )
    assert null_required.status_code == 422

    assert client.get("/api/v1/interactions/999").status_code == 404
    assert (
        client.patch("/api/v1/interactions/999", json={"outcomes": "Updated"}).status_code
        == 404
    )
    assert client.get("/api/v1/interactions/999/preview").status_code == 404


def test_clear_does_not_delete_saved_records(client: TestClient):
    created = client.post(
        "/api/v1/interactions",
        json={
            "hcp_name": "Dr. Mehta",
            "interaction_type": "Meeting",
            "interaction_date": "2026-12-20",
        },
    )
    assert created.status_code == 201

    cleared = client.post("/api/v1/interactions/clear")
    assert cleared.status_code == 200
    body = cleared.json()
    assert body["cleared"] is True
    assert body["form_state"]["hcp_name"] is None
    assert body["form_state"]["ai_summary"] is None

    still_there = client.get("/api/v1/interactions")
    assert still_there.status_code == 200
    assert len(still_there.json()) == 1


def test_preview_does_not_save_or_mutate_database(client: TestClient):
    unsaved = client.post(
        "/api/v1/interactions/preview",
        json={"hcp_name": "Dr. Kapoor", "topics_discussed": "Oncology brief"},
    )
    assert unsaved.status_code == 200
    unsaved_body = unsaved.json()
    assert unsaved_body["is_saved"] is False
    assert unsaved_body["fields"]["hcp_name"] == "Dr. Kapoor"
    assert unsaved_body["fields"]["hcp_sentiment"] is None
    assert client.get("/api/v1/interactions").json() == []

    saved_id = client.post(
        "/api/v1/interactions",
        json={
            "hcp_name": "Dr. Kapoor",
            "interaction_type": "Meeting",
            "interaction_date": "2026-12-20",
        },
    ).json()["id"]

    saved_preview = client.get(f"/api/v1/interactions/{saved_id}/preview")
    assert saved_preview.status_code == 200
    assert saved_preview.json()["is_saved"] is True
    assert saved_preview.json()["id"] == saved_id


def test_mysql_ddl_matches_approved_schema():
    dialect = mysql.dialect()
    table_ddl = str(CreateTable(Interaction.__table__).compile(dialect=dialect))
    assert "CREATE TABLE interactions" in table_ddl
    assert "BIGINT UNSIGNED NOT NULL AUTO_INCREMENT" in table_ddl
    assert "title VARCHAR(120)" in table_ddl
    assert "ENUM('Positive','Neutral','Negative')" in table_ddl
    assert "attendees JSON" in table_ddl
    assert "materials_shared JSON" in table_ddl
    assert "samples_distributed JSON" in table_ddl
    assert "ENGINE=InnoDB" in table_ddl
    assert "utf8mb4" in table_ddl

    indexes = list(Interaction.__table__.indexes)
    assert len(indexes) == 1
    index_ddl = str(CreateIndex(indexes[0]).compile(dialect=dialect))
    assert "idx_interactions_hcp_date" in index_ddl


def test_auto_generated_and_explicit_titles_in_list(client: TestClient):
    auto_created = client.post(
        "/api/v1/interactions",
        json={
            "hcp_name": "Dr. Ananya Rao",
            "interaction_type": "Meeting",
            "interaction_date": "2026-12-20",
            "topics_discussed": "Cardiology drug safety trial discussion",
        },
    )
    assert auto_created.status_code == 201
    auto_title = auto_created.json()["title"]
    assert auto_title and "Dr. Ananya Rao" in auto_title

    explicit_created = client.post(
        "/api/v1/interactions",
        json={
            "title": "Q4 Oncology Follow-up",
            "hcp_name": "Dr. Vikram Patel",
            "interaction_type": "Call",
            "interaction_date": "2026-12-21",
        },
    )
    assert explicit_created.status_code == 201
    assert explicit_created.json()["title"] == "Q4 Oncology Follow-up"

    listed = client.get("/api/v1/interactions")
    assert listed.status_code == 200
    items = listed.json()
    assert len(items) == 2
    assert items[0]["title"] == "Q4 Oncology Follow-up"
    assert items[1]["title"] == auto_title
