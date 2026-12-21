# System Architecture

The AI-First CRM HCP Module uses a **3-column React + Astryx frontend** connected to an **async, layered FastAPI backend**, orchestrated around a **LangGraph AI agent** and persisted in **MySQL 8.0**.

## High-Level Architecture Diagram

```mermaid
flowchart LR
    User["Field Representative"] --> UI["React 19 + Vite + Astryx UI"]

    subgraph Frontend["frontend/src (White & Dark Brown Theme)"]
        Sidebar["InteractionSidebar (History + Search + New)"]
        Form["InteractionForm (12 Locked AI-Only Fields)"]
        Chat["AIAssistant (Chat UI + Model Switch)"]
        Toast["Astryx ToastViewport"]
        Redux["Redux Toolkit Store (interactionSlice)"]
    end

    UI --> Sidebar
    UI --> Form
    UI --> Chat
    Sidebar <--> Redux
    Form <--> Redux
    Chat <--> Redux
    Redux --> Toast

    Redux -->|"HTTP JSON /api/v1"| API

    subgraph Backend["backend/app (Async FastAPI Layered Stack)"]
        MW["Logging & Exception Middleware (main.py)"]
        API["api/routes (interactions.py, agent.py)"]
        CTRL["controllers (HTTP error mapping + logging)"]
        SVC["services (business logic + fallback titles)"]
        REPO["repositories (asyncio.to_thread SQLAlchemy)"]
        GRAPH["agents/graph.py (LangGraph + ChatPromptTemplate)"]
        TOOLS["agents/tools (4 async StructuredTools)"]
    end

    MW --> API
    API --> CTRL
    CTRL --> SVC
    SVC --> REPO
    SVC --> GRAPH
    GRAPH --> TOOLS
    TOOLS --> SVC

    REPO --> DB[("MySQL 8.0 (interactions table)")]
    GRAPH --> LLM["OpenAI API (gpt-6-luna / gpt-5.6-luna)"]
```

## Layer Responsibilities

### 1. Frontend (`frontend/src`)
| Area | Key Files | Responsibility |
| --- | --- | --- |
| App Shell & Auth Gate | `app/App.jsx`, `features/auth/AdminLoginPage.jsx`, `features/auth/authApi.js`, `styles/tokens.css`, `styles/global.css` | Checks `/api/v1/auth/session` on mount, renders `crm_password` login gate when unauthenticated, enforces 30-min auto-expiry timer and `401` redirect, wraps app with Astryx `<Theme>` and `<ToastViewport>` |
| History Sidebar | `components/InteractionSidebar/InteractionSidebar.jsx` | Lists saved interactions with ChatGPT-style `title`, local search filter, sentiment indicator, `+ New` draft reset, and click-to-load |
| Locked Form | `components/InteractionForm/`, `InteractionField/`, `FormActions/` | Renders the 12 AI-only fields in a compact 6-column / 5-row grid; manual editing is disabled via Astryx `isDisabled` + hint tooltip |
| AI Assistant | `components/AIAssistant/`, `components/ChatMessage/` | Natural-language chat (English, Hindi, Hinglish), quick-prompt chips, and model variant toggle (`primary` / `optional`) |
| Print Preview | `components/PreviewDialog/PreviewDialog.jsx` | Read-only print-style modal preview for saved records and unsaved drafts |
| State & API | `state/interactionSlice.js`, `hooks/useInteractionWorkspace.js`, `services/interactionApi.js` | Redux Toolkit thunks, `draftTitle` tracking, live sidebar upsert, toast dispatch via `useToast().unwrap()`, and fetch error extraction |

### 2. Backend (`backend/app`)
| Layer | Files | Responsibility |
| --- | --- | --- |
| Entrypoint & Observability | `main.py`, `core/logging.py`, `core/config.py`, `core/security.py` | Configures timestamped stdout logging (`LOG_LEVEL`), logs app lifespan, wraps HTTP requests with timing/exception capture, and verifies `crm_password` + stateless HMAC-SHA256 30-minute `HttpOnly` sessions (no DB table) |
| Routes | `api/routes/auth.py`, `api/routes/interactions.py`, `api/routes/agent.py` | Async FastAPI endpoints; all `/interactions` and `/agent` routes are protected by `Depends(require_admin_session)` |
| Controllers | `controllers/auth_controller.py`, `controllers/interaction_controller.py`, `controllers/agent_controller.py` | Issues/clears `crm_session` cookies, maps domain errors to explicit HTTP codes (`400`, `401`, `404`, `500`, `502`, `503`), logs root-cause tracebacks, and applies fallback titles on legacy `NULL` rows |
| Services | `services/interaction_service.py`, `services/agent_service.py` | Core business rules, `build_fallback_title()` generation, non-destructive clear/preview builders, and agent delegation |
| Repositories | `repositories/interaction_repository.py` | Executes SQLAlchemy ORM operations inside `asyncio.to_thread(...)` with rollback and error logging |
| Database | `db/session.py`, `db/base.py`, `db/models/interaction.py`, `backend/schema.sql` | Engine pooling (`pool_pre_ping=True`), async session lifecycle (`get_db`), and `Interaction` ORM entity matching MySQL InnoDB schema |
| AI Agent | `agents/graph.py`, `agents/prompts.py`, `agents/tools/interaction_tools.py` | Async LangGraph `StateGraph` using `ChatPromptTemplate`, `MessagesPlaceholder`, `_extract_text_content()` (strips OpenAI reasoning blocks), and 4 async `StructuredTool`s |

## Async / Non-Blocking Model

- **Routes, controllers, services, repositories, LangGraph nodes, and tools** are all `async def`.
- **OpenAI / LangGraph I/O** uses native async (`ainvoke`) so multiple concurrent users do not block each other waiting on LLM responses.
- **Database I/O** uses `asyncio.to_thread(...)` around PyMySQL/SQLAlchemy worker functions (with rollback executed on the same worker thread as `commit()`), keeping Python 3.14 compatibility and existing `mysql+pymysql://` `.env` settings intact without blocking the asyncio event loop.
- Each request receives its own independent SQLAlchemy `Session` from `async def get_db()`.

## Database Schema (`interactions`)

Matches [schema.sql](../backend/schema.sql) and `backend/app/db/models/interaction.py`:

| Column | MySQL Type | Nullable | Purpose |
| --- | --- | --- | --- |
| `id` | `BIGINT UNSIGNED` | No | `PRIMARY KEY AUTO_INCREMENT` (SQLite `INTEGER` in tests) |
| `title` | `VARCHAR(120)` | Yes | ChatGPT-style thread title shown in the History sidebar |
| `hcp_name` | `VARCHAR(255)` | No | Required form field 1 |
| `interaction_type` | `VARCHAR(50)` | No | Required form field 2 (e.g., Meeting, Call, Email) |
| `interaction_date` | `DATE` | No | Required form field 3 |
| `interaction_time` | `TIME` | Yes | Optional form field 4 |
| `attendees` | `JSON` | Yes | Optional `list[str]` |
| `topics_discussed` | `TEXT` | Yes | Optional text |
| `materials_shared` | `JSON` | Yes | Optional `list[str]` |
| `samples_distributed` | `JSON` | Yes | Optional `list[str \| {name, quantity}]` |
| `hcp_sentiment` | `ENUM('Positive','Neutral','Negative')` | Yes | Optional sentiment |
| `outcomes` | `TEXT` | Yes | Optional outcomes |
| `follow_up_actions` | `TEXT` | Yes | Optional follow-up actions |
| `ai_summary` | `TEXT` | Yes | Optional factual AI summary |
| `created_at` | `DATETIME` | No | `DEFAULT CURRENT_TIMESTAMP` |
| `updated_at` | `DATETIME` | No | `ON UPDATE CURRENT_TIMESTAMP` |

Index: `idx_interactions_hcp_date (hcp_name, interaction_date)`.

## Authentication & Session Security (No DB Table)

- Single password gate using `CRM_PASSWORD` in `backend/.env` (fails closed with `503` if unset).
- All verification lives in `backend/app/core/security.py` using Python stdlib only (`hmac`, `hashlib`, `base64`, `secrets`):
  - Constant-time password check using SHA-256 digests + `hmac.compare_digest`.
  - Stateless HMAC-SHA256 signed token stored in an `HttpOnly`, `SameSite=Lax` cookie (`crm_session`) with `max_age = 1800` (30 minutes).
  - Server enforces `exp > now` on every request, so closing the browser tab or replaying a stale cookie after 30 minutes always returns `401 Unauthorized`.
  - Frontend also runs a client-side expiry timer and redirects to `AdminLoginPage` on any `401` response.
  - Optional `Authorization: Bearer <token>` fallback is accepted for API clients.

## Logging & Error Handling Strategy

- Format: `%(asctime)s | %(levelname)-8s | %(name)s | %(message)s` (configured once in `setup_logging()`).
- Secrets (API keys, DB passwords, full raw DB URLs) are **never** logged.
- `404` / `400` / validation errors log at `WARNING`.
- `503` (missing `OPENAI_API_KEY`) logs at `ERROR`.
- `502` (`/agent/chat` failures), `500`, and DB failures log with `logger.exception(...)` (full stack trace + `model_variant` + `active_interaction_id`).
- `/health` request logs run at `DEBUG` level to keep `INFO` logs clean.
