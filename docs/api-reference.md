# API Reference

Base URL (local default): `http://127.0.0.1:8000`  
API prefix: `/api/v1` (configurable via `API_V1_PREFIX`)  
Interactive Swagger docs: `http://127.0.0.1:8000/docs`

> For ready-to-paste Postman request bodies and negative test payloads, see [test.md](../test.md).

## Endpoints Summary

| Method | Path | Auth | Success Status | Purpose |
| --- | --- | --- | --- | --- |
| `GET` | `/health` | Public | `200 OK` | Liveness probe |
| `POST` | `/api/v1/auth/login` | Public | `200 OK` | Verify `crm_password` and issue 30-minute `HttpOnly` cookie |
| `GET` | `/api/v1/auth/session` | Session | `200 OK` | Check session validity and remaining expiry time |
| `POST` | `/api/v1/auth/logout` | Public | `200 OK` | Clear the active `crm_session` cookie |
| `POST` | `/api/v1/interactions` | Session | `201 Created` | Save a new HCP interaction (auto-generates `title` if omitted) |
| `GET` | `/api/v1/interactions` | Session | `200 OK` | List saved interactions (newest first) with optional filters |
| `GET` | `/api/v1/interactions/{interaction_id}` | Session | `200 OK` | Fetch a single saved interaction by ID |
| `PATCH` | `/api/v1/interactions/{interaction_id}` | Session | `200 OK` | Partially update an existing interaction |
| `POST` | `/api/v1/interactions/clear` | Session | `200 OK` | Return empty form state (never deletes DB rows) |
| `POST` | `/api/v1/interactions/preview` | Session | `200 OK` | Read-only preview of an unsaved draft |
| `GET` | `/api/v1/interactions/{interaction_id}/preview` | Session | `200 OK` | Read-only preview of a saved interaction |
| `POST` | `/api/v1/agent/chat` | Session | `200 OK` | Run one conversational turn through the LangGraph AI agent |

---

## Authentication (Stateless, No DB Table)

### `POST /api/v1/auth/login`
Request body:
```json
{ "crm_password": "your_crm_password" }
```
- **Success (`200 OK`)**: Sets `Set-Cookie: crm_session=<token>; HttpOnly; Max-Age=1800; Path=/; SameSite=lax` and returns:
```json
{
  "authenticated": true,
  "expires_at": "2026-12-20T14:50:00Z",
  "expires_in_seconds": 1800
}
```
- **Errors**: `401 Unauthorized` (wrong password), `503 Service Unavailable` (`CRM_PASSWORD` not configured).

### `GET /api/v1/auth/session`
- Validates `crm_session` cookie (or `Authorization: Bearer <token>`).
- **Responses**: `200 OK` (`AdminSessionResponse`), `401 Unauthorized` (missing, invalid, or expired after 30 minutes).

### `POST /api/v1/auth/logout`
- Clears the `crm_session` cookie immediately.
- **Response (`200 OK`)**: `{ "authenticated": false, "message": "Signed out successfully." }`

---

## Health

### `GET /health`
Returns:
```json
{ "status": "ok" }
```

---

## Interactions

### `InteractionResponse` Object
Returned by create, get, list, update, and nested inside `AgentChatResponse.saved_interaction`:

```json
{
  "id": 1,
  "title": "Dr. Amit Sharma — XYZ product efficacy",
  "hcp_name": "Dr. Amit Sharma",
  "interaction_type": "Meeting",
  "interaction_date": "2026-12-20",
  "interaction_time": "10:30:00",
  "attendees": ["Dr. Amit Sharma", "Field Rep"],
  "topics_discussed": "Discussed XYZ product efficacy.",
  "materials_shared": ["Product Brochure"],
  "samples_distributed": [{ "name": "XYZ 10mg", "quantity": 2 }],
  "hcp_sentiment": "Positive",
  "outcomes": "Requested follow-up clinical data.",
  "follow_up_actions": "Schedule next visit in 2 weeks.",
  "ai_summary": "Positive meeting with Dr. Amit Sharma about XYZ product.",
  "created_at": "2026-12-20T08:00:00",
  "updated_at": "2026-12-20T08:00:00"
}
```

### `POST /api/v1/interactions`
- **Required fields**: `hcp_name` (non-blank, ≤255), `interaction_type` (non-blank, ≤50), `interaction_date` (`YYYY-MM-DD`).
- **Optional fields**: `title` (≤120; auto-generated via `build_fallback_title()` if omitted/blank), `interaction_time`, `attendees`, `topics_discussed`, `materials_shared`, `samples_distributed` (`quantity >= 1` when object), `hcp_sentiment` (`"Positive" | "Neutral" | "Negative"`), `outcomes`, `follow_up_actions`, `ai_summary`.
- **Responses**: `201 Created` (`InteractionResponse`), `422 Unprocessable Entity`, `500 Internal Server Error`.

### `GET /api/v1/interactions`
Query parameters:

| Param | Type | Default | Constraints |
| --- | --- | --- | --- |
| `hcp_name` | `string` | `null` | Case-insensitive substring match (`ILIKE`) |
| `interaction_date` | `YYYY-MM-DD` | `null` | Exact date match |
| `limit` | `int` | `50` | `1..200` |
| `offset` | `int` | `0` | `>= 0` |

- **Response**: `200 OK` (`list[InteractionResponse]`, ordered `interaction_date DESC, id DESC`). Legacy rows with `NULL` title receive a computed fallback title on read without mutating the DB.

### `GET /api/v1/interactions/{interaction_id}`
- **Responses**: `200 OK` (`InteractionResponse`), `404 Not Found`, `500 Internal Server Error`.

### `PATCH /api/v1/interactions/{interaction_id}`
- Accepts any subset of fields from `InteractionUpdate` (including `title`).
- **Validation rules**:
  - Empty payload `{}` → `400 Bad Request` (`"At least one field must be provided to update."`).
  - Explicitly passing `null` for required fields (`hcp_name`, `interaction_type`, `interaction_date`) → `422 Unprocessable Entity`.
- **Responses**: `200 OK` (`InteractionResponse`), `400`, `404`, `422`, `500`.

### `POST /api/v1/interactions/clear`
- **Response (`200 OK`)**:
```json
{
  "cleared": true,
  "message": "Unsaved interaction form state cleared. Saved records were not modified.",
  "form_state": {
    "hcp_name": null,
    "interaction_type": null,
    "interaction_date": null,
    "interaction_time": null,
    "attendees": null,
    "topics_discussed": null,
    "materials_shared": null,
    "samples_distributed": null,
    "hcp_sentiment": null,
    "outcomes": null,
    "follow_up_actions": null,
    "ai_summary": null
  }
}
```

### `POST /api/v1/interactions/preview`
- Body: any subset of `InteractionPreviewRequest` fields (all optional).
- Returns `200 OK` with `document_title`, `is_saved: false`, `id: null`, `generated_at`, and `fields`.

### `GET /api/v1/interactions/{interaction_id}/preview`
- Returns `200 OK` with `is_saved: true`, `id`, `generated_at`, and `fields`, or `404 Not Found`.

---

## AI Agent

### `POST /api/v1/agent/chat`
Request body (`AgentChatRequest`):
```json
{
  "message": "Today I met Dr. Amit about XYZ product. Positive feedback.",
  "current_form_state": null,
  "active_interaction_id": null,
  "history": [
    { "role": "user", "content": "..." },
    { "role": "assistant", "content": "..." }
  ],
  "model_variant": "primary"
}
```

- `model_variant`: `"primary"` (`OPENAI_PRIMARY_MODEL`, default `gpt-6-luna`) or `"optional"` (`OPENAI_OPTIONAL_MODEL`, default `gpt-5.6-luna`).

Response body (`AgentChatResponse`, `200 OK`):
```json
{
  "reply": "Plain user-facing assistant text (reasoning blocks stripped).",
  "extracted_fields": {
    "title": "Dr. Amit — XYZ product meeting",
    "hcp_name": "Dr. Amit",
    "interaction_type": null,
    "interaction_date": "2026-12-20",
    "interaction_time": null,
    "attendees": null,
    "topics_discussed": "XYZ product",
    "materials_shared": null,
    "samples_distributed": null,
    "hcp_sentiment": "Positive",
    "outcomes": null,
    "follow_up_actions": null,
    "ai_summary": "Met Dr. Amit regarding XYZ product with positive feedback."
  },
  "form_state": { "hcp_name": "Dr. Amit", "...": "..." },
  "action": "populate_form",
  "saved_interaction": null,
  "preview_data": null,
  "cleared": false,
  "tools_used": [],
  "model_used": "gpt-6-luna"
}
```

Possible `action` values: `"populate_form"`, `"log_interaction"`, `"edit_interaction"`, `"clear_form"`, `"preview_form"`, `"none"`.

---

## Error Status Reference

| Status | Cause | Backend Log Level |
| --- | --- | --- |
| `400 Bad Request` | Empty `PATCH` payload | `WARNING` |
| `401 Unauthorized` | Missing, wrong password, tampered, or expired (>30 min) session | `WARNING` |
| `404 Not Found` | `interaction_id` does not exist | `WARNING` |
| `422 Unprocessable Entity` | Pydantic schema validation failure | FastAPI default |
| `500 Internal Server Error` | Database (`SQLAlchemyError`) or unexpected server error | `ERROR` + traceback (`logger.exception`) |
| `502 Bad Gateway` | Error during `/agent/chat` LLM/graph execution | `ERROR` + traceback with model & interaction ID |
| `503 Service Unavailable` | `OPENAI_API_KEY` or `CRM_PASSWORD` not configured in `backend/.env` | `ERROR` |
