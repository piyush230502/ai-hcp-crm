# Data Flow Diagrams

These diagrams show how data moves across every **folder and file** in the frontend, FastAPI backend, LangGraph agent, OpenAI API, and MySQL database.

---

## 1. Admin Password Gate & 30-Minute Session Flow

```mermaid
sequenceDiagram
    actor Admin as Admin / Field Rep
    participant App as App.jsx / AdminLoginPage.jsx
    participant AuthAPI as POST /api/v1/auth/login
    participant Sec as backend/app/core/security.py
    participant Protected as /api/v1/interactions & /agent/*

    App->>AuthAPI: GET /api/v1/auth/session (on mount)
    AuthAPI-->>App: 401 (no valid cookie) -> renders AdminLoginPage
    Admin->>App: Enters crm_password and clicks Sign In
    App->>AuthAPI: POST /api/v1/auth/login { crm_password }
    AuthAPI->>Sec: verify_crm_password() (constant-time SHA-256 compare)
    Sec-->>AuthAPI: Valid -> create_session_token() (exp = now + 30 min)
    AuthAPI-->>App: 200 + Set-Cookie: crm_session (HttpOnly, Max-Age=1800)
    App->>Protected: Subsequent fetch(..., credentials: "same-origin")
    Protected->>Sec: Depends(require_admin_session) checks signature + exp
    Sec-->>Protected: Valid (or 401 after 30 min / tab closed & reopened late)
    Protected-->>App: 200 JSON (or 401 -> redirects back to AdminLoginPage)
```

---

## 2. Save / Log Interaction Flow (Folder-to-Folder)

```mermaid
flowchart TD
    U["User clicks 'Log Interaction' / 'Update Interaction'"] --> FA["frontend/src/features/interactions/components/FormActions/FormActions.jsx"]
    FA --> HK["frontend/src/features/interactions/hooks/useInteractionWorkspace.js (saveInteraction)"]
    HK --> SL["frontend/src/features/interactions/state/interactionSlice.js (saveOrUpdateInteraction thunk)"]
    SL --> APIJS["frontend/src/features/interactions/services/interactionApi.js (fetch POST/PATCH /api/v1/interactions)"]
    APIJS --> VP["frontend/vite.config.js (proxy /api -> http://127.0.0.1:8000)"]

    VP --> MAIN["backend/app/main.py (log_requests HTTP middleware)"]
    MAIN --> ROUTE["backend/app/api/routes/interactions.py (create_interaction / update_interaction)"]
    ROUTE --> DBDEP["backend/app/db/session.py (async get_db -> Session)"]
    ROUTE --> SCHEMA["backend/app/schemas/interaction.py (Pydantic InteractionCreate / InteractionUpdate)"]
    SCHEMA --> CTRL["backend/app/controllers/interaction_controller.py (error mapping + logging)"]
    CTRL --> SVC["backend/app/services/interaction_service.py (business logic + build_fallback_title)"]
    SVC --> REPO["backend/app/repositories/interaction_repository.py (asyncio.to_thread SQLAlchemy)"]
    REPO --> MODEL["backend/app/db/models/interaction.py (Interaction ORM)"]
    MODEL --> MYSQL[("MySQL 8.0: ai_hcp_crm.interactions")]

    MYSQL -->|"Committed row"| REPO
    REPO --> SVC
    SVC --> CTRL
    CTRL -->|"InteractionResponse (201 / 200)"| MAIN
    MAIN -->|"Logs status + duration ms"| APIJS
    APIJS --> SL
    SL -->|"upsertInteractionInList + Saved #id"| UI["InteractionForm + InteractionSidebar"]
    HK -->|"unwrap() resolved / rejected"| TOAST["Astryx ToastViewport (Success / Error Toast)"]
```

---

## 2. AI Chat Request Flow (Folder-to-Folder)

```mermaid
flowchart TD
    U["User sends chat message"] --> AI["frontend/src/features/interactions/components/AIAssistant/AIAssistant.jsx"]
    AI --> HK["hooks/useInteractionWorkspace.js (sendMessage)"]
    HK --> SL["state/interactionSlice.js (sendAgentMessage thunk)"]
    SL --> APIJS["services/interactionApi.js (fetch POST /api/v1/agent/chat)"]
    APIJS --> VP["frontend/vite.config.js (proxy /api -> backend)"]

    VP --> MAIN["backend/app/main.py (log_requests middleware)"]
    MAIN --> AROUTE["backend/app/api/routes/agent.py (chat)"]
    AROUTE --> ASCHEMA["backend/app/schemas/agent.py (AgentChatRequest)"]
    ASCHEMA --> ACTRL["backend/app/controllers/agent_controller.py (503 / 502 logging & mapping)"]
    ACTRL --> ASVC["backend/app/services/agent_service.py (chat_with_agent)"]
    ASVC --> GRAPH["backend/app/agents/graph.py (LangGraph StateGraph)"]
    GRAPH --> PROMPTS["backend/app/agents/prompts.py (system + extraction prompt text)"]
    GRAPH --> LLM["OpenAI API (ChatOpenAI.ainvoke)"]
    GRAPH --> TOOLS["backend/app/agents/tools/interaction_tools.py (4 async StructuredTools)"]
    TOOLS --> ISVC["backend/app/services/interaction_service.py"]
    ISVC --> REPO["backend/app/repositories/interaction_repository.py"]
    REPO --> MYSQL[("MySQL 8.0: ai_hcp_crm.interactions")]

    GRAPH -->|"AgentChatResponse (_extract_text_content strips reasoning blocks)"| ACTRL
    ACTRL --> MAIN
    MAIN --> APIJS
    APIJS --> SL
    SL -->|"Updates formState, draftTitle, messages, sidebar"| UI["Form + Chat + Sidebar + PreviewDialog"]
    HK --> TOAST["Astryx ToastViewport (on save / clear / error)"]
```

---

## 3. AI Chat & Form Population Sequence

```mermaid
sequenceDiagram
    actor Rep as Field Rep
    participant UI as AIAssistant + Redux
    participant API as POST /api/v1/agent/chat
    participant Graph as LangGraph (graph.py)
    participant LLM as OpenAI ChatOpenAI
    participant Form as Locked InteractionForm

    Rep->>UI: Sends natural-language message
    UI->>API: message, current_form_state, active_interaction_id, history, model_variant
    API->>Graph: await run_interaction_agent()
    Graph->>LLM: AGENT_CHAT_PROMPT.format_messages() -> ainvoke()
    LLM-->>Graph: AIMessage (may include reasoning + text blocks or tool_calls)

    opt LLM requested a tool
        Graph->>Graph: await run_tools_node() (executes interaction_tools)
        Graph->>LLM: Re-invokes agent node with ToolMessage results
        LLM-->>Graph: Final AIMessage
    end

    alt Form was not cleared
        Graph->>LLM: EXTRACTION_CHAT_PROMPT -> structured_extractor.ainvoke()
        LLM-->>Graph: ExtractedInteractionFields (nullable fields + optional title)
    end

    Graph->>Graph: _extract_text_content() strips reasoning blocks
    Graph-->>API: AgentChatResponse (reply, form_state, extracted_fields, action, saved_interaction, preview_data, tools_used)
    API-->>UI: 200 JSON (or 502 / 503 with logged traceback)
    UI->>Form: Updates locked fields & stores draftTitle
    UI->>UI: Upserts sidebar if saved; shows Astryx toast on save/clear/error
```

### Key Safeguards
- **Prompt brace safety**: System prompt text, `current_form_state_json`, and `user_message` are passed as values into `ChatPromptTemplate.from_messages(...)`, so literal `{...}` characters never trigger `KeyError`.
- **Reasoning block stripping**: `_extract_text_content()` extracts only `type: "text"` blocks (or plain strings) so encrypted reasoning payloads never reach the UI.
- **No fabrication**: Unmentioned fields stay `null`; `title` is excluded from `FORM_FIELD_NAMES` and kept separately in `extracted_fields.title` / `draftTitle`.

---

## 4. History Sidebar Load & New Draft Flow

```mermaid
sequenceDiagram
    participant Page as LogInteractionPage
    participant Redux as interactionSlice
    participant API as FastAPI /api/v1/interactions
    participant DB as MySQL

    Page->>Redux: Mount -> loadInteractions()
    Redux->>API: GET /api/v1/interactions?limit=50
    API->>DB: SELECT ... ORDER BY interaction_date DESC, id DESC
    DB-->>API: Rows (legacy NULL titles filled via build_fallback_title)
    API-->>Redux: 200 list[InteractionResponse]
    Redux-->>Page: Sidebar renders titles, dates, sentiment pills

    Page->>Redux: User clicks saved item #12
    Redux->>API: GET /api/v1/interactions/12
    API-->>Redux: 200 InteractionResponse
    Redux-->>Page: Loads form fields, Saved #12 badge, and context chat note

    Page->>Redux: User clicks "+ New"
    Redux-->>Page: Resets formState, draftTitle, activeInteractionId, chat (DB untouched)
```

---

## 5. Step-by-Step Folder & File Trace (Form Save Example)

| Step | Folder / File | Function / Symbol | What Happens to the Payload |
| --- | --- | --- | --- |
| 1 | `frontend/.../components/FormActions/FormActions.jsx` | `FormActions` | User clicks **Log Interaction** (enabled only when required fields exist) |
| 2 | `frontend/.../hooks/useInteractionWorkspace.js` | `saveInteraction()` | Dispatches Redux thunk with `.unwrap()` to trigger success/error toast |
| 3 | `frontend/.../state/interactionSlice.js` | `saveOrUpdateInteraction` | Reads `formState`, `draftTitle`, `activeInteractionId`; attaches `title` if present |
| 4 | `frontend/.../services/interactionApi.js` | `createInteraction()` / `requestJson()` | Runs `fetch("/api/v1/interactions", { method: "POST", body: JSON.stringify(payload) })` |
| 5 | `frontend/vite.config.js` | Dev server proxy | Forwards `/api/*` request to `http://127.0.0.1:8000` |
| 6 | `backend/app/main.py` | `log_requests` | Starts timer, passes request into FastAPI, catches uncaught exceptions |
| 7 | `backend/app/api/routes/interactions.py` | `create_interaction()` | Validates JSON body via Pydantic (`InteractionCreate`), injects `db` from `get_db()` |
| 8 | `backend/app/db/session.py` | `get_db()` | Opens scoped SQLAlchemy `Session` (rolls back & closes automatically on exit) |
| 9 | `backend/app/controllers/interaction_controller.py` | `create_interaction()` | Calls service inside `try/except`, logs errors, converts ORM row via `_to_interaction_response()` |
| 10 | `backend/app/services/interaction_service.py` | `log_interaction()` | Auto-generates `title` via `build_fallback_title()` if blank/missing |
| 11 | `backend/app/repositories/interaction_repository.py` | `create_interaction()` | Runs `_create_interaction_sync` inside `asyncio.to_thread(...)` (non-blocking) |
| 12 | `backend/app/db/models/interaction.py` | `Interaction` | Maps dict fields to MySQL table columns (`interactions`) |
| 13 | MySQL (`backend/schema.sql`) | `ai_hcp_crm.interactions` | Executes `INSERT` + `COMMIT`, returns row with `id`, `created_at`, `updated_at` |
| 14 | Return path (`repo -> service -> controller -> route -> main`) | `InteractionResponse` | Serialized JSON sent with `201 Created`; middleware logs method, path, status, duration (ms) |
| 15 | `frontend/.../state/interactionSlice.js` | `.fulfilled` reducer | Updates `formState`, `activeInteractionId`, `draftTitle`, and prepends record to `interactionsList` |
| 16 | `frontend/.../hooks/useInteractionWorkspace.js` | `showToast()` | Shows `"Interaction #<id> saved successfully."` in `ToastViewport` |

---

## 6. Error Flow

| Failure Point | Folder / File | Action Taken | Response to Frontend |
| --- | --- | --- | --- |
| Missing/invalid request field | `backend/app/schemas/` | FastAPI rejects before controller | `422 Unprocessable Entity` → Error Toast |
| Empty `PATCH` body | `backend/app/services/interaction_service.py` | Raises `ValueError` → caught in controller, logged `WARNING` | `400 Bad Request` → Error Toast |
| Missing record ID | `backend/app/services/interaction_service.py` | Raises `InteractionNotFoundError` → logged `WARNING` | `404 Not Found` → Error Toast |
| DB failure (`SQLAlchemyError`) | `backend/app/repositories/` → `controllers/` | `db.rollback()` on worker thread + `logger.exception()` | `500 Internal Server Error` → Error Toast (no row saved) |
| Missing `OPENAI_API_KEY` | `backend/app/agents/graph.py` → `agent_controller.py` | Raises `AgentConfigurationError` → logged `ERROR` | `503 Service Unavailable` → Error Toast |
| OpenAI / LangGraph crash | `backend/app/agents/graph.py` → `agent_controller.py` | `logger.exception()` logs model, interaction ID, full traceback | `502 Bad Gateway` → Error Toast |
| Backend unreachable / down | `frontend/.../services/interactionApi.js` | `catch` around `fetch()` throws readable message | Persistent Error Toast (draft stays unsaved) |

---

## 7. Non-Destructive Preview & Clear Flows

- **Preview (`POST /api/v1/interactions/preview` or `GET /api/v1/interactions/{id}/preview`)**: Builds a read-only `InteractionPreviewResponse`; **never** inserts or updates MySQL.
- **Clear Form (`POST /api/v1/interactions/clear` or `clear_previous_interaction` tool)**: Returns `cleared: true` and all-`null` `form_state`; **never** deletes saved MySQL rows.

---

## 8. Folder Map (Quick Reference)

```text
ai-hcp-crm/
├── frontend/src/
│   ├── app/                          # App.jsx (Auth gate + Theme + ToastViewport), store.js
│   ├── features/
│   │   ├── auth/                     # AdminLoginPage.jsx, authApi.js (crm_password gate)
│   │   └── interactions/
│   │       ├── pages/                # LogInteractionPage.jsx (3-column layout + Logout)
│   │   ├── components/
│   │   │   ├── InteractionSidebar/   # History list + search + New button
│   │   │   ├── InteractionForm/      # Locked 12-field form container
│   │   │   ├── InteractionField/     # Individual AI-only field
│   │   │   ├── FormActions/          # Preview / Clear / Log-Update buttons
│   │   │   ├── AIAssistant/          # Chat composer + model switcher
│   │   │   ├── ChatMessage/          # Chat bubble + tool badges
│   │   │   └── PreviewDialog/        # Print-style modal preview
│   │   ├── hooks/                    # useInteractionWorkspace.js (Toast + dispatch)
│   │   ├── state/                    # interactionSlice.js (Redux thunks & reducers)
│   │   ├── services/                 # interactionApi.js (fetch client)
│   │   └── utils/                    # formFields.js
│   └── styles/                       # tokens.css, global.css (White & Dark Brown)
└── backend/app/
    ├── main.py                       # App init, lifespan, request logging middleware
    ├── core/                         # config.py, logging.py, security.py (30m HMAC session)
    ├── api/routes/                   # auth.py, interactions.py, agent.py
    ├── schemas/                      # auth.py, interaction.py, agent.py (Pydantic contracts)
    ├── controllers/                  # auth_controller.py, interaction_controller.py, agent_controller.py
    ├── services/                     # interaction_service.py, agent_service.py
    ├── agents/
    │   ├── graph.py                  # LangGraph StateGraph + ChatPromptTemplate
    │   ├── prompts.py                # System & extraction prompts
    │   └── tools/                    # interaction_tools.py (4 async StructuredTools)
    ├── repositories/                 # interaction_repository.py (asyncio.to_thread)
    └── db/
        ├── base.py                   # SQLAlchemy DeclarativeBase
        ├── session.py                # Async get_db + pooled engine
        └── models/                   # interaction.py (Interaction ORM)
```
