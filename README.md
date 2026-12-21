<div align="center">

# AI-First CRM — HCP Module

**Record, track, and manage Healthcare Professional (HCP) interactions through natural language — powered by LangGraph, FastAPI, React, and Meta Astryx.**

[![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-Async-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![LangGraph](https://img.shields.io/badge/LangGraph-Agentic-1C3C3C)](https://langchain-ai.github.io/langgraph/)
[![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=000)](https://react.dev/)
[![MySQL](https://img.shields.io/badge/MySQL-8.0-4479A1?logo=mysql&logoColor=white)](https://www.mysql.com/)
[![Tests](https://img.shields.io/badge/Tests-28%20passing-2E7D32)](#testing)

[Problem & Solution](#why-this-exists) •
[Features](#features) •
[Architecture](#architecture) •
[Quick Start](#quick-start) •
[Demo Queries](#sample-queries-for-demo) •
[API](#api-overview) •
[Docs](#documentation)

</div>

---

## Why This Exists

Pharmaceutical **Field Representatives** meet **Healthcare Professionals (HCPs)** — doctors, physicians, and specialists — every day to introduce products, share clinical brochures, distribute samples, capture feedback, and plan follow-ups.

Keeping those interactions organized in a traditional CRM is slow and error-prone: reps spend time manually filling dozens of fields after every visit, or skip details altogether.

| Traditional CRM | AI-First CRM (This Project) |
| --- | --- |
| Manual form entry after every clinic visit | Natural-language chat (English, Hindi, or Hinglish) extracts structured data automatically |
| Cluttered, long scrollable pages | Compact, 3-column viewport-fit workspace (`History Sidebar` + `Form` + `AI Assistant`) |
| Risk of inconsistent or incomplete titles | Auto-generated ChatGPT-style thread titles for instant history recall |
| AI tools that guess missing details | Strict **zero-fabrication guardrail**: unstated fields remain `null` until provided |
| Unclear backend errors | Timestamped structured logging with full `502` / `500` root-cause tracebacks |

### Domain Roles

| Role | Responsibility |
| --- | --- |
| **Field Representative** | Sales & marketing professional (not a clinician) who promotes approved products, shares clinical material, distributes compliant samples, gathers feedback, schedules follow-ups, and logs interactions. |
| **Healthcare Professional (HCP)** | Qualified medical professional (doctor, physician, specialist) who reviews product information, asks clinical questions, and shares product feedback. |

---

## Features

- **3-Column White & Dark Brown Workspace** built with **Meta Astryx (`@astryxdesign/core`)** — compact, zero-clutter desktop layout (`100dvh`) with graceful mobile stacking.
- **Conversational AI Assistant (English / Hindi / Hinglish)** powered by **LangGraph** and **`ChatPromptTemplate`** (`MessagesPlaceholder`) with brace-safe variable injection and switchable OpenAI models (`gpt-6-luna` primary / `gpt-5.6-luna` optional).
- **AI-Only Locked Form (12 Fields)** — prevents accidental manual drift while displaying clear tooltips and hints when clicked. Reasoning blocks from OpenAI models are automatically stripped so only clean assistant text reaches the UI.
- **History Sidebar with ChatGPT-Style Auto-Titles** — searchable list of previously saved interactions synced live on create/edit, with click-to-load and `+ New` draft reset. Fallback titles ensure even direct saves and legacy DB rows look clean.
- **Toast Notifications** (`@astryxdesign/core/Toast`) — instant success toasts on save/update and persistent error toasts displaying the exact failure reason without mutating or saving incomplete records.
- **Non-Destructive Preview & Clear** — print-ready read-only preview modal and safe form clearing that **never** deletes saved database records.
- **Async, Non-Blocking Backend** — `async def` across routes, controllers, services, repositories, LangGraph nodes, and tools; native `ainvoke` for LLM calls and `asyncio.to_thread(...)` for PyMySQL/SQLAlchemy I/O.
- **Stateless 30-Minute Admin Gate** — single `crm_password` login page backed by `backend/app/core/security.py` using constant-time SHA-256 verification and HMAC-SHA256 signed `HttpOnly` cookies (**no DB table required**). Sessions automatically expire after 30 minutes even if the browser tab is closed directly.
- **Observability Ready** — centralized stdout logging (`LOG_LEVEL`), request duration middleware, and detailed `4xx` / `500` / `502` / `503` diagnostics without exposing secrets.

---

## Architecture

```mermaid
flowchart LR
    User["Field Rep / Admin"] --> Gate["Admin Login Gate (crm_password, 30m HttpOnly cookie)"]
    Gate --> UI["React 19 + Astryx 3-Column UI"]

    subgraph Frontend["frontend/src"]
        Sidebar["InteractionSidebar (History + Search)"]
        Form["InteractionForm (12 AI-Only Fields)"]
        Chat["AIAssistant (Chat + Model Toggle)"]
        Toast["ToastViewport"]
        Redux["Redux Toolkit Store"]
    end

    UI --> Sidebar & Form & Chat
    Sidebar & Form & Chat <--> Redux
    Redux --> Toast
    Redux -->|"HTTP JSON /api/v1"| API

    subgraph Backend["backend/app (Async FastAPI)"]
        MW["Logging Middleware (main.py)"]
        SEC["core/security.py (HMAC Session)"]
        API["api/routes (auth, interactions, agent)"]
        CTRL["controllers (HTTP error mapping)"]
        SVC["services (business rules + auto-title)"]
        REPO["repositories (asyncio.to_thread)"]
        GRAPH["agents/graph.py (LangGraph + ChatPromptTemplate)"]
        TOOLS["agents/tools (4 async StructuredTools)"]
    end

    MW --> SEC --> API --> CTRL --> SVC
    SVC --> REPO --> DB[("MySQL 8.0 (interactions)")]
    SVC --> GRAPH --> TOOLS --> SVC
    GRAPH --> LLM["OpenAI API (gpt-6-luna / gpt-5.6-luna)"]
```

> Deep-dive diagrams (folder-to-folder data flow, sequence diagrams, and state machine) live in [docs/data-flow.md](docs/data-flow.md) and [docs/architecture.md](docs/architecture.md).

---

## Tech Stack

| Layer | Technology |
| --- | --- |
| **Frontend** | React 19, Vite 6, Redux Toolkit, Meta Astryx (`@astryxdesign/core`, `@astryxdesign/theme-neutral`), Inter |
| **Backend** | Python 3.12+, FastAPI (async), Pydantic v2, SQLAlchemy 2.x (`pymysql`), stdlib `logging` & `hmac` |
| **AI Agent** | LangGraph (`StateGraph`, `ToolNode`), `ChatPromptTemplate`, OpenAI (`gpt-6-luna`, `gpt-5.6-luna`) |
| **Database** | MySQL 8.0 (`InnoDB`, `utf8mb4_unicode_ci`) |
| **Testing** | Pytest (backend async + DDL + auth), Vitest + React Testing Library (frontend) |

---

## Project Structure

```text
ai-hcp-crm/
├── backend/
│   ├── app/
│   │   ├── main.py                      # App init, lifespan, request logging middleware
│   │   ├── core/                        # config.py, logging.py, security.py (30m auth)
│   │   ├── api/routes/                  # auth.py, interactions.py, agent.py
│   │   ├── controllers/                 # HTTP coordination, status mapping, tracebacks
│   │   ├── services/                    # Business rules & auto-title generation
│   │   ├── repositories/                # Non-blocking SQLAlchemy persistence
│   │   ├── db/                          # base.py, session.py, models/interaction.py
│   │   ├── schemas/                     # Pydantic v2 contracts (auth, interaction, agent)
│   │   └── agents/                      # graph.py, prompts.py, tools/interaction_tools.py
│   ├── tests/                           # test_agent.py, test_auth.py, test_interactions_api.py
│   ├── schema.sql                       # Ready-to-run MySQL database & table DDL
│   ├── .env.example                     # Environment template
│   └── pyproject.toml
├── frontend/
│   ├── src/
│   │   ├── app/                         # App.jsx (Auth gate + Theme + ToastViewport), store.js
│   │   ├── features/
│   │   │   ├── auth/                    # AdminLoginPage.jsx, authApi.js
│   │   │   └── interactions/            # pages, components, hooks, state, services, utils, tests
│   │   └── styles/                      # tokens.css, global.css (White & Dark Brown theme)
│   ├── package.json
│   └── vite.config.js
├── docs/                                # Detailed architecture, DFD, API reference & workflows
├── problem-statement-understanding.md   # Domain & problem analysis
├── test.md                              # Ready-to-paste Postman manual testing guide
└── README.md
```

---

## Quick Start

### Prerequisites
- Python `>=3.12` and [`uv`](https://docs.astral.sh/uv/)
- Node.js `>=20` and `npm`
- MySQL 8.0 server
- OpenAI API key with access to `gpt-6-luna` / `gpt-5.6-luna`

### 1. Database Setup
Execute [backend/schema.sql](backend/schema.sql) to create the `ai_hcp_crm` database and `interactions` table (including the `title` column):

```bash
mysql -u root -p < backend/schema.sql
```

*(Existing databases created before `title` was added should run: `ALTER TABLE interactions ADD COLUMN title VARCHAR(120) NULL AFTER id;`)*

### 2. Backend Setup

```powershell
cd backend
uv sync --extra dev
copy .env.example .env
```

Configure `backend/.env`:
```env
# MySQL
MYSQL_HOST=localhost
MYSQL_PORT=3306
MYSQL_USER=root
MYSQL_PASSWORD=your_mysql_password
MYSQL_DATABASE=ai_hcp_crm

# OpenAI
OPENAI_API_KEY=your_openai_api_key
OPENAI_PRIMARY_MODEL=gpt-6-luna
OPENAI_OPTIONAL_MODEL=gpt-5.6-luna

# Admin Access Gate (stateless, 30-minute expiry, no DB table)
CRM_PASSWORD=your_strong_password
# Optional fixed key so active sessions survive server restarts:
# SESSION_SECRET_KEY=replace_with_random_secret
SESSION_EXPIRE_MINUTES=30
SESSION_COOKIE_SECURE=false

LOG_LEVEL=INFO
```

Start FastAPI:
```powershell
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

- Swagger UI: `http://127.0.0.1:8000/docs`
- Health check: `http://127.0.0.1:8000/health`

### 3. Frontend Setup

In a second terminal:
```powershell
cd frontend
npm install
npm run dev
```

Open `http://127.0.0.1:5173`, enter your `crm_password`, and start logging interactions. Vite proxies `/api` requests to `http://127.0.0.1:8000`.

---

## Sample Queries for Demo

Try these 5 prompts in the **AI Assistant** panel to showcase form filling and the core agent tools (`log_interaction`, `edit_interaction`, and `clear_previous_interaction`; preview excluded):

1. **Populate Form (Draft Only — No Fabrication)**
   > Today I met Dr. Amit Sharma regarding the XYZ product. His feedback was positive and I shared the Product Brochure.
   - *Result:* Populates `hcp_name`, `interaction_date`, `topics_discussed`, `hcp_sentiment`, and `materials_shared`. Leaves unmentioned fields blank and asks for the missing `interaction_type` before saving.

2. **Log a Complete Interaction (`log_interaction`)**
   > Please log my in-person Meeting with Dr. Neha Verma on 2026-12-20 at 10:30 AM. Attendees: Dr. Neha Verma, Field Rep Rahul. We discussed ABC 20mg efficacy and dosing protocol. Shared the Clinical Trial Deck and distributed 2 samples of ABC 20mg. Sentiment was Positive. Outcome: agreed to review patient cases. Follow-up: send dosing sheet by next Monday.
   - *Result:* Calls `log_interaction`, persists the record in MySQL with an auto-generated title, displays a success toast, and prepends it to the History sidebar.

3. **Log an Interaction in Hindi-English (`log_interaction`)**
   > Aaj 2026-12-20 ko Dr. Vikram Patel ke saath Virtual Meeting hui. Topic tha CardioPlus launch overview aur side-effect profile. Sentiment Neutral tha, unhone extra safety data manga hai. Follow-up me Friday ko email bhejna hai. Ise log kar do.
   - *Result:* Demonstrates multilingual extraction, invokes `log_interaction`, keeps unmentioned fields empty, and adds a clean title to the sidebar.

4. **Edit a Previously Saved Interaction (`edit_interaction`)**
   > Update the interaction I just saved: change the HCP sentiment to Positive and update follow-up actions to "Schedule follow-up meeting in 2 weeks with safety dossier."
   - *Result:* Calls `edit_interaction` with the active `interaction_id`, updates only the requested fields without wiping untouched ones, and shows an update toast.

5. **Clear the Form Safely (`clear_previous_interaction`)**
   > Clear the previous interaction form so I can start a fresh entry.
   - *Result:* Calls `clear_previous_interaction`, resets all form fields to blank, and keeps every saved record intact in MySQL and the History sidebar.

---

## API Overview

All `/api/v1/interactions/*` and `/api/v1/agent/*` endpoints require a valid 30-minute `crm_session` cookie (or `Authorization: Bearer <token>`). Full schemas and status codes are in [docs/api-reference.md](docs/api-reference.md); ready-to-paste Postman payloads are in [test.md](test.md).

| Method | Endpoint | Auth | Purpose |
| --- | --- | --- | --- |
| `GET` | `/health` | Public | Liveness check |
| `POST` | `/api/v1/auth/login` | Public | Verify `crm_password` and issue 30-minute `HttpOnly` cookie |
| `GET` | `/api/v1/auth/session` | Session | Check session validity & remaining lifetime |
| `POST` | `/api/v1/auth/logout` | Public | Clear session cookie immediately |
| `POST` | `/api/v1/interactions` | Session | Create/log interaction (`201`, auto-generates `title` if omitted) |
| `GET` | `/api/v1/interactions` | Session | List interactions (`hcp_name`, `interaction_date`, `limit`, `offset`) |
| `GET` | `/api/v1/interactions/{id}` | Session | Retrieve a single interaction by ID |
| `PATCH` | `/api/v1/interactions/{id}` | Session | Partially update an existing interaction |
| `POST` | `/api/v1/interactions/clear` | Session | Return empty form state (DB untouched) |
| `POST` | `/api/v1/interactions/preview` | Session | Read-only preview of unsaved draft |
| `GET` | `/api/v1/interactions/{id}/preview` | Session | Read-only preview of saved interaction |
| `POST` | `/api/v1/agent/chat` | Session | Send a prompt to the async LangGraph agent |

### LangGraph Tools
All four tools in [interaction_tools.py](backend/app/agents/tools/interaction_tools.py) are async `StructuredTool`s delegating strictly to `interaction_service`:
1. **`log_interaction`** — Validates and persists a new interaction with required fields (`hcp_name`, `interaction_type`, `interaction_date`).
2. **`edit_interaction`** — Partially updates an existing saved interaction by `interaction_id` (ignores `null` args).
3. **`clear_previous_interaction`** — Clears unsaved form state without deleting any DB row.
4. **`preview_interaction_form`** — Builds a read-only print-style preview without mutating the DB.

---

## Testing

```powershell
# Backend (21 tests: async LangGraph, tools, auth/30m expiry, DDL, titles, 502 logging)
cd backend
uv run --offline --extra dev pytest -v

# Frontend (7 tests: login gate, sidebar, locked form, toast success/error, preview, clear)
cd frontend
npm test

# Frontend production build
npm run build
```

---

## Documentation

- [docs/index.md](docs/index.md) — Documentation hub
- [docs/architecture.md](docs/architecture.md) — System layers, async design, DB schema, security & logging
- [docs/data-flow.md](docs/data-flow.md) — Folder-to-folder data flow diagrams, 16-step trace & error flow
- [docs/api-reference.md](docs/api-reference.md) — Complete REST, Auth & Agent API reference
- [docs/workflows.md](docs/workflows.md) — Auth expiry, Field Rep UX, LangGraph state machine & DB migration
- [test.md](test.md) — Manual Postman testing payloads & checklist
- [problem-statement-understanding.md](problem-statement-understanding.md) — Domain analysis & problem statement

---

## Production Notes

- Set `SESSION_COOKIE_SECURE=true` behind HTTPS and configure a fixed random `SESSION_SECRET_KEY` in `backend/.env`.
- Set `LOG_LEVEL=INFO` in production (`DEBUG` only when actively diagnosing issues).
- Never commit `backend/.env` — it is excluded by [.gitignore](.gitignore).
