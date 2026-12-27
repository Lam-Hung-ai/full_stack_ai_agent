# agent_project

- `backend/` — FastAPI + LangGraph agent, served as a REST API (`/api/v1`) whose turns stream over the [AG-UI protocol](https://docs.ag-ui.com) (SSE). Chat models (any LangChain provider: OpenRouter, OpenAI, …) are configured in the database at `/admin/llm`.
- `frontend/` — Next.js app with shadcn/ui (all components installed) and AI Elements (all patterns installed except `web-preview`, which put a typed address straight into an `iframe`) for the chat UI, driven by `@ag-ui/client`.

## Quick start

Terminal 1 — backend:

```bash
cd backend
cp .env.example .env   # then assign a chat model in /admin/llm
uv sync
# start the services and apply the migrations first: see backend/README.md
uv run uvicorn app.main:app --reload --port 8000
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

Design, decisions and development log: [`docs/chat_development`](docs/chat_development/README.md). Rules for AI agents: [`AGENTS.md`](AGENTS.md).

## License

[MIT](LICENSE), except:

- `frontend/src/components/ai-elements/` comes from [Vercel AI Elements](https://github.com/vercel/ai-elements), under the [Apache License 2.0](frontend/src/components/ai-elements/LICENSE).
- `frontend/src/components/ui/` is based on [shadcn/ui](https://github.com/shadcn-ui/ui), also MIT.

Dependencies keep their own licenses. One to know about before reusing this code in a closed product: the backend reads PDF files with [PyMuPDF](https://pymupdf.readthedocs.io), which is AGPL-3.0 or a paid commercial license.
