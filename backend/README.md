# agent-backend

FastAPI + LangGraph backend for the chat agent. The agent (`langchain.agents.create_agent`, models configured in `/admin/llm` and built by `init_chat_model`) is exposed over the [AG-UI protocol](https://docs.ag-ui.com) as Server-Sent Events. Design, decisions and sprint plan: [`docs/chat_development`](../docs/chat_development/README.md). Coding rules: [`AGENTS.md`](AGENTS.md).

## Setup

Requires `uv`, Docker (or a PostgreSQL 18 you can create databases on) and [`dbmate`](https://github.com/amacneil/dbmate). Tests also need `initdb`, `pg_ctl` and `pg_dump` on `PATH`.

```bash
cp .env.example .env            # then assign a chat model in /admin/llm (QD-37)
uv sync
docker compose up -d postgres   # from the repository root; PostgreSQL 18 on 5433

# From the repository root: apply migrations, then let the LangGraph saver
# create its tables in schema langgraph_checkpoints.
dbmate --env-file backend/.env -e DBMATE_DATABASE_URL --no-dump-schema up
uv run --directory backend db checkpoints
uv run --directory backend iam sync-permissions   # permission catalog (L-04)
```

## Run

```bash
uv run uvicorn app.main:app --reload --port 8000
```

- `GET /health` — liveness.
- `/api/v1/...` — auth, workspaces, conversations. `POST /api/v1/conversations/{id}/turns` starts an assistant turn and streams it as AG-UI events; the turn runs in the app's runner, independent of the HTTP request. Full contract: `uv run openapi`.

Model reasoning (for example `reasoning: {"effort": "high"}` in a model's settings at `/admin/llm`) is streamed as `REASONING_*` events.

## Structure

```text
src/app/
├── main.py                 app, middleware, routers
├── config/settings.py      environment (pydantic-settings)
├── database/
│   ├── session.py          async engine (psycopg 3), search_path chat_app
│   └── generated_tables.py generated, never edited
├── common/                 errors, request id, logging, storage, redis, email
├── modules/
│   ├── ai/                 LangGraph agent, tools, skills, models, turn runner
│   ├── llm/                chat models configured at /admin/llm
│   ├── auth, users, workspaces, organizations, members, authorization
│   ├── conversations/      chats, history, turns
│   └── files, folders, shares
└── tools/                  `uv run db …`, `uv run iam …`, `uv run storage …`, `uv run openapi`
```

## Database workflow

Migrations are plain SQL in `../db/migrations`, run by dbmate (see AGENTS.md section 29). After a schema change, regenerate both generated files **from a freshly migrated database**:

```bash
uv run db export --clean   # ../db/schema/schema.sql
uv run db generate         # src/app/database/generated_tables.py
```

## Checks

```bash
uv run ruff check src tests
uv run ruff format --check src tests
uv run pyrefly check
uv run pytest
```

Tests start a disposable PostgreSQL cluster and load `db/schema/schema.sql`; `tests/integration/test_migrations.py` replays every migration and fails if that file drifts.
