# AI-First CRM — HCP Module Documentation

This folder complements the root [README.md](../README.md) (setup, prerequisites, quick start) and [test.md](../test.md) (Postman manual test payloads) with technical design docs, diagrams, API contracts, and runtime workflows.

## Documentation Map

| Document | Contents |
| --- | --- |
| [architecture.md](architecture.md) | System layers, frontend/backend module responsibilities, async/non-blocking model, logging, and database schema |
| [data-flow.md](data-flow.md) | Data flow diagrams (DFD) and sequence diagrams for AI chat, form save/update, sidebar history, preview, and clear |
| [api-reference.md](api-reference.md) | Full REST & AI agent endpoint reference, request/response schemas, query parameters, and HTTP error codes |
| [workflows.md](workflows.md) | Field Rep UX workflows, LangGraph execution graph, async concurrency flow, and operational/dev workflows |

## Related Project Files

- Root setup guide: [README.md](../README.md)
- Manual Postman testing guide: [test.md](../test.md)
- MySQL DDL script: [schema.sql](../backend/schema.sql)
