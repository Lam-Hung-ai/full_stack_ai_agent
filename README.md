# agent_project

- `backend/` — FastAPI + LangGraph agent, served over the [AG-UI protocol](https://docs.ag-ui.com) (SSE, `/agent`). Chat models (any LangChain provider: OpenRouter, OpenAI, …) are configured in the database at `/admin/llm`.
- `frontend/` — Next.js app with shadcn/ui (all components installed) and AI Elements (all patterns installed) for the chat UI, driven by `@ag-ui/client`.

## Quick start

Terminal 1 — backend:

```bash
cd backend
cp .env.example .env   # then assign a chat model in /admin/llm
uv sync
uv run uvicorn app.main:app --reload --port 8000   # services, migrations: see backend/README.md
```

Terminal 2 — frontend:

```bash
cd frontend
cp .env.example .env.local
pnpm install
pnpm dev
```

Open http://localhost:3000.

See `backend/README.md` and `frontend/README.md` for details.

See `docs/chat_development/` for notes on non-obvious decisions and bugs found during development (AG-UI manual wiring, the reasoning render-gap bug, math rendering).
