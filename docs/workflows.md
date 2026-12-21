# Workflows

## 0. Admin Authentication & 30-Minute Session Expiry Workflow

1. Set `CRM_PASSWORD=<strong-password>` in `backend/.env` (optionally set `SESSION_SECRET_KEY` so active sessions survive `--reload` / restarts). No database table is needed.
2. When opening the app, `App.jsx` calls `GET /api/v1/auth/session`. If missing or expired, `AdminLoginPage` asks for `crm_password`.
3. Submitting the correct password creates a stateless HMAC-SHA256 signed `HttpOnly` cookie (`crm_session`) with `Max-Age=1800` (30 minutes).
4. **If the user closes the tab directly:**
   - Reopening within 30 minutes keeps the session active.
   - Reopening after 30 minutes rejects the expired cookie (`401`) on both the browser and server and forces a fresh login.
5. **If the user keeps the tab open idle:** A timer triggers automatic redirect to the login page at `expires_at`, and any `401` API response redirects immediately.
6. Clicking **Logout** calls `POST /api/v1/auth/logout` and clears the cookie immediately.

---

## 1. Field Representative End-to-End Workflow

```mermaid
flowchart LR
    Start["Open Workspace"] --> Load["Sidebar loads saved interactions (GET /interactions)"]
    Load --> Choose{"Action"}
    Choose -- "New interaction" --> Chat["Describe meeting in AI Assistant"]
    Choose -- "Open existing" --> Select["Click item in History sidebar"]
    Select --> Edit["Ask AI to update fields or click Update Interaction"]
    Chat --> Pop["Locked form populates (missing fields stay blank)"]
    Pop --> Decide{"Next step"}
    Decide -- "Inspect print layout" --> Prev["Click Preview (read-only modal)"]
    Decide -- "Save record" --> Save["Click Log Interaction or ask AI to log"]
    Decide -- "Restart draft" --> Clear["Click Clear Form (DB untouched)"]
    Save --> Toast{"API result"}
    Toast -- "201 / 200" --> Ok["Success Toast + item appears at top of sidebar"]
    Toast -- "4xx / 5xx" --> Err["Error Toast with reason; draft remains unsaved"]
    Edit --> Toast
```

---

## 2. LangGraph Agent State Machine (`backend/app/agents/graph.py`)

```mermaid
stateDiagram-v2
    [*] --> agent
    agent --> tools: tool_calls present (tools_condition)
    agent --> extract_fields: no tool_calls
    tools --> agent: ToolMessage appended to state
    extract_fields --> [*]: returns final state
```

### Node Behavior
1. **`agent_node`**:
   - Formats `AGENT_CHAT_PROMPT` (`ChatPromptTemplate` + `MessagesPlaceholder`) with `system_prompt`, `reference_date`, `active_interaction_id`, `current_form_state_json`, and conversation `messages`.
   - Calls `await model_with_tools.ainvoke(...)`.
2. **`run_tools_node`**:
   - Runs `await tool_node.ainvoke(state)` over the 4 async `StructuredTool`s:
     - `log_interaction` → persists record (auto-generates `title` fallback if missing), sets `action="log_interaction"`.
     - `edit_interaction` → partially updates record (ignores `null` LLM args), sets `action="edit_interaction"`.
     - `clear_previous_interaction` → resets form state (never deletes DB rows), sets `cleared=True`, `action="clear_form"`.
     - `preview_interaction_form` → builds read-only preview, sets `action="preview_form"`.
   - Logs each tool outcome (`INFO` on success, `WARNING` on validation/not-found error).
3. **`extract_fields_node`**:
   - Skips extraction if `state["cleared"]` is `True` (prevents cleared drafts from repopulating).
   - Formats `EXTRACTION_CHAT_PROMPT` (`system` + `human` `{user_message}`) and calls `await structured_extractor.ainvoke(...)`.
   - Merges only keys in `FORM_FIELD_NAMES` over `form_state` (keeping `title` in `extracted_fields.title` so the frontend captures it as `draftTitle`).
4. **Final response assembly**:
   - `_extract_text_content()` scans `final_state["messages"]` in reverse and picks the latest non-empty user-facing text, ignoring OpenAI `reasoning` blocks.

---

## 3. Toast & Feedback Workflow

| Event | UI Behavior |
| --- | --- |
| Manual `Log Interaction` / `Update Interaction` succeeds | Auto-hide Astryx toast (`"Interaction #<id> saved/updated successfully."`) + green `Saved #<id>` badge + sidebar updated |
| Manual save fails (`4xx` / `5xx` / network error) | Persistent error toast (`isAutoHide: false`) showing backend `detail` message + stays `Draft · Unsaved` |
| AI tool logs or edits a record | Auto-hide toast confirming save/update + sidebar updated |
| AI chat request fails (`502` / `503`) | Persistent error toast + error message appended in chat thread |
| Form cleared (button or AI tool) | Auto-hide info toast reminding saved records were not deleted |
| Sidebar item load fails | Persistent error toast; current form state unchanged |

---

## 4. Database Setup & Migration Workflow

- **Fresh database**: Run [schema.sql](../backend/schema.sql) in MySQL (`mysql -u root -p < backend/schema.sql`).
- **Existing database created before `title` was added**:
  ```sql
  ALTER TABLE `interactions` ADD COLUMN `title` VARCHAR(120) NULL AFTER `id`;
  ```
- **Legacy rows with `NULL` title**: Automatically receive a readable fallback title (`build_fallback_title()`) on `GET` responses, or optionally backfill with:
  ```sql
  UPDATE `interactions`
  SET `title` = LEFT(CONCAT(`hcp_name`, ' — ', `interaction_type`, ' (', `interaction_date`, ')'), 120)
  WHERE `title` IS NULL;
  ```

---

## 5. Development & Verification Workflow

| Check | Command |
| --- | --- |
| Run backend server | `cd backend; uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000` |
| Run backend tests | `cd backend; uv run --offline --extra dev pytest -v` |
| Run frontend dev server | `cd frontend; npm run dev` |
| Run frontend tests | `cd frontend; npm test` |
| Build frontend for production | `cd frontend; npm run build` |
| Manual Postman testing | Follow [test.md](../test.md) |
