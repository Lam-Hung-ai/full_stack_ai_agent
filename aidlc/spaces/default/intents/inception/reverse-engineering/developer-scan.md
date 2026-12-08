# Developer Scan Handoff: full_stack_ai_agent

Quét lại toàn bộ (full rescan), độ sâu Standard, commit gốc 6c3a2992bcd95591db06b6ef71965dcad6a0d366 (working tree còn thay đổi chưa commit: nâng cấp phụ thuộc, backend chuyển sang Python 3.14, fixture test, tài liệu). Ngày quét: 2026-12-08.

## Developer Code Scan Results

### Scan Coverage
- **Analyzed deeply**:
  - `backend/pyproject.toml`, `backend/uv.lock` (chỉ đọc phiên bản đã resolve), `backend/.python-version`, `backend/.env.example`, `backend/README.md`, `backend/AGENTS.md` (mục lục và các phần 1-16)
  - `backend/src/app/main.py`, `backend/src/app/config/`, `backend/src/app/database/session.py`
  - `backend/src/app/common/` (dependencies, exceptions, storage, logging, email, redis, background, request_context, schemas)
  - `backend/src/app/modules/ai/` (runtime, agents, tools, memory, models, observability, skills, prompts)
  - `backend/src/app/modules/conversations/` (router, turns, connect, interactions, tree, context, titles, search, export)
  - `backend/src/app/modules/auth/`, `authorization/`, `llm/`, `files/`, `shares/` (router, service, docstring và logic chính)
  - `backend/src/app/tools/` (đầu mỗi file CLI)
  - `backend/tests/conftest.py`, `backend/tests/fixtures/` (ai, database), `backend/tests/api/llm/test_admin.py`
  - `db/schema/schema.sql` (danh sách bảng, hàm, trigger), `db/migrations/` (tên và quy mô)
  - `compose.yaml`, `deploy/grafana/README.md`
  - `frontend/package.json`, `frontend/pnpm-lock.yaml` (importers: phiên bản đã resolve), `frontend/next.config.ts`, `frontend/tsconfig.json`, `frontend/eslint.config.mjs`, `frontend/vitest.config.ts`, `frontend/components.json`, `frontend/.env.example`
  - `frontend/src/lib/api/client.ts`, `frontend/src/lib/auth/session.ts`, `frontend/src/config/env.ts`, `frontend/src/app/providers.tsx`, `frontend/src/app/(app)/layout.tsx`
  - `frontend/src/features/chat/agent/chat-agent.ts`, `frontend/src/features/chat/hooks/use-conversation-chat.ts`, `frontend/src/features/auth/components/auth-gate.tsx`, `frontend/src/features/auth/hooks/use-session.ts`, `frontend/src/stores/workspace-store.ts`, `frontend/src/features/chat/components/tool-cards/index.ts`
  - `README.md`, `AGENTS.md` (gốc), `frontend/AGENTS.md` (mục lục và phần 1-3), `docs/chat_development/README.md`
  - Toàn bộ danh sách file nguồn do con người viết (git ls-files, tôn trọng .gitignore) để phân loại và đếm
- **Skimmed only**:
  - `backend/src/app/modules/{users,workspaces,organizations,members,folders}/` (nhận diện qua router và đầu service)
  - `backend/src/app/modules/*/repository.py`, `schemas.py` (chỉ kích thước và vai trò)
  - `backend/src/app/database/generated_tables.py` (file sinh tự động, chỉ xác nhận cấu trúc)
  - `backend/src/app/tools/chat_eval_files/`, `chat_eval_questions.json`
  - `backend/tests/api/` (chỉ đếm hàm test theo file), `backend/tests/security/`, `backend/tests/unit/`, `backend/tests/integration/`
  - `frontend/src/components/ui/`, `frontend/src/components/ai-elements/` (mã vendor shadcn/AI Elements, chỉ đếm và kiểm directive)
  - `frontend/src/features/*/components`, `utils`, `schemas`, `api` (phân loại qua tên file, đếm test)
  - `frontend/src/generated/api/` (openapi.json, schema.ts: file sinh)
  - `frontend/public/` (asset mặc định create-next-app)
  - `deploy/grafana/dashboards/*.json`, `deploy/grafana/provider.yaml`, `deploy/searxng/settings.yml`
  - `docs/` (architecture, chat_development, database_decisions, database_research, experiments: chỉ liệt kê và đọc README)
  - `backend/AGENTS.md` từ mục 17 trở đi, `frontend/AGENTS.md` từ mục 4 trở đi
- **Left out**: `node_modules/`, `.next/`, `.venv/`, `__pycache__/`, `.pytest_cache/`, `.ruff_cache/`, `backend/.env` (không mở theo yêu cầu), thân của `uv.lock` và `pnpm-lock.yaml` (chỉ đọc phiên bản). Thư mục và file cài đặt của AI-DLC (`.claude/`, `aidlc/`, `.mcp.json`, `aidlc.settings.json`, phần AI-DLC của `.gitignore`) không quét.

### Packages Found
- `agent-backend` (backend/) — ứng dụng Python — Python — FastAPI + LangGraph, phát AG-UI qua SSE, modular monolith
- `frontend` (frontend/) — ứng dụng Next.js — TypeScript — giao diện chat, kiến trúc feature-based
- `db/` — migration SQL thuần (dbmate) và schema dump
- `deploy/` — cấu hình Grafana dashboards và SearXNG cho môi trường dev
- `docs/` — tài liệu thiết kế, quyết định, nghiên cứu, thí nghiệm checkpoint

### Build System
- **Type**: backend dùng uv (build backend `uv_build`, module `app` trong `src/`); frontend dùng pnpm + Next.js (Turbopack)
- **Config Files**: `backend/pyproject.toml`, `backend/uv.lock`, `backend/.python-version`, `frontend/package.json`, `frontend/pnpm-lock.yaml`, `frontend/pnpm-workspace.yaml`, `frontend/next.config.ts`, `frontend/tsconfig.json`, `compose.yaml`
- **Build Dependencies**: frontend sinh kiểu API từ backend (`pnpm generate:api` chạy `uv run openapi` rồi `openapi-typescript`); backend sinh `generated_tables.py` từ schema đã migrate (`uv run db generate`); không có Dockerfile cho ứng dụng

### APIs Discovered
- REST `/api/v1` — backend/src/app/modules/*/router.py — 13 router, 70 endpoint (auth, users, workspaces, conversations, folders, files, organizations, members, invitations, authorization, shares, share links, admin LLM)
- AG-UI qua SSE — `POST /api/v1/conversations/{id}/turns`, `/turns/{turn}/edit`, `/regenerate`, `/resume`, `/connect` — 5 endpoint streaming
- Health — `GET /health` — 1 endpoint
- Giao diện CLI — `db`, `iam`, `openapi`, `storage`, `loadtest`, `chat-eval` (project.scripts)

### Frameworks & Libraries
- FastAPI — 0.165.2 — web framework (uvicorn 0.56.0, starlette 1.10.0)
- SQLAlchemy asyncio — 2.1.10 — truy cập dữ liệu (psycopg 3.3.9, bảng sinh bằng sqlacodegen 5.0.0)
- Pydantic / pydantic-settings — 2.14.4 / 2.16.4 — schema và cấu hình
- LangGraph — 1.2.25 (checkpoint 4.3.2, checkpoint-postgres 3.2.1) — runtime agent
- LangChain — 1.5.2 (core 1.9.2, openrouter 0.3.0, openai 1.8.8) — mô hình và `create_agent`
- AG-UI — ag-ui-protocol 1.0.0, ag-ui-langgraph 0.1.0 — giao thức sự kiện
- redis-py — 8.2.0; boto3 — 1.44.20; langfuse — 5.3.0; pymupdf — 1.28.2 (pin cứng); openpyxl — 3.1.5; tavily-python 0.8.5; exa-py 2.30.0; cryptography 51.0.1; pyjwt 2.15.1; argon2-cffi 25.1.0
- OpenTelemetry — api/sdk 1.46.1, distro 0.67b1 — telemetry
- Next.js — 16.5.0 (pin cứng), React 19.3.1 — frontend
- TypeScript 6.0.3, Tailwind CSS 4.3.5, TanStack Query 5.108.6, Zustand 5.1.0, Zod 4.6.7, React Hook Form 7.93.0
- @ag-ui/client và @ag-ui/core 1.0.5, `ai` 7.1.1 (kiểu ChatStatus), streamdown 2.8.1, shiki 4.6.0, katex 0.19.1, @xyflow/react 13.0.3
- @base-ui/react 1.9.0, radix-ui 1.8.3, lucide-react 1.88.0, motion 15.0.1, recharts 3.11.3, sonner 2.0.8, next-themes 0.4.6
- Vitest 5.1.2 (vite 8.4.1), @testing-library/react 16.3.3, jsdom 31.0.1, ESLint 10.16.0, eslint-config-next 16.5.0, openapi-typescript 7.13.0

### Test Coverage
- **Test Directories**: `backend/tests/{api,unit,integration,security,fixtures,support}`; frontend: file `*.test.ts(x)` đặt cạnh mã nguồn (30 file)
- **Test Frameworks**: backend pytest + pytest-asyncio (asyncio_mode auto) + fakeredis, PostgreSQL tạm thời qua `initdb`/`pg_ctl`; frontend Vitest + Testing Library + jsdom
- **Coverage Config**: không có (không có pytest-cov, không có ngưỡng coverage ở backend; frontend không bật coverage trong `vitest.config.ts`)
- Quy mô: backend khoảng 295 test (đếm tĩnh hàm `test_` được khoảng 270, phần còn lại do tham số hoá), frontend 137 test (đếm tĩnh `it/test` được khoảng 125 vì có `.each`); không có E2E trình duyệt
- Fixture đáng chú ý: Langfuse bị tắt trong fixture `pg` (khóa rỗng), mô hình chat được thay bằng `ScriptedModel`, Redis thay bằng fake, `test_admin.py` kiểm tra mã hoá khoá API LLM và quyền superuser

### Code Quality Indicators
- **Linting**: backend ruff (`select = E, F, I`, loại trừ `generated_tables.py`) và pyrefly (`search-path src, .`) trong `pyproject.toml`; frontend ESLint flat config (`eslint.config.mjs`) có luật cấm `crypto.randomUUID` và `navigator.clipboard` ngoài helper; TypeScript `strict: true`
- **CI/CD**: không có (không có `.github/`, không có pipeline, không có pre-commit, không có Husky)
- **Documentation**: README gốc, backend/README, frontend/README, hai AGENTS.md rất dài (backend 2632 dòng, frontend 1268 dòng), thư mục `docs/` lớn (kiến trúc, nhật ký quyết định QD/RR, sprint). Docstring cấp module phong phú, nêu mã quyết định (QD-xx, RR-xx)

### Technical Debt Signals
- Không có TODO/FIXME/HACK trong mã backend và frontend (đã grep)
- Chỉ 3 chỗ `pyrefly: ignore` và 1 `type: ignore` (backend), 10 `eslint-disable-next-line` về `<img>` (frontend, đều có lý do)
- `pyproject.toml` khai báo nhiều gói OpenTelemetry instrumentation không dùng tới trong stack này (tortoiseorm, grpc, wsgi, jinja2, sqlite3, click, urllib, urllib3, boto3sqs): phình phụ thuộc
- AI libraries dùng cận dưới `>=` thay vì pin; chỉ `pymupdf` pin cứng; khóa file giữ phiên bản (rủi ro RR-09 đã ghi trong docs)
- `backend/AGENTS.md` mô tả Celery, `organization_units`, module tuyển dụng, `IMPLEMENTATION_PLAN.md` không tồn tại trong repo: tài liệu mẫu chung chưa dọn hết (có mục "Ghi đè cho dự án chat" ở đầu)
- `frontend/.env.example` nhắc "legacy /api/agent proxy" nhưng `next.config.ts` chỉ còn rewrite `/api/v1`
- Frontend dùng `openapi-typescript` (không phải Orval như quyết định), không có `proxy.ts`, không có Route Handler BFF; toàn bộ trang `(app)`, `(auth)`, `(public)` là Client Component qua `AuthGate`, access token giữ trong bộ nhớ, trình duyệt gọi `/api/v1` qua rewrite của Next
- `frontend/src/components/ui` và `ai-elements` là mã vendor lớn (khoảng 13.7 nghìn dòng) lẫn trong cây nguồn, không có test
- Tệp lớn nhất: `conversations/turns.py` (718 dòng), `ai/tools/web.py` (640), `ai/runtime/runner.py` (503), `use-conversation-chat.ts` (417)
- Không có Dockerfile, IaC, kiểm tra bảo mật phụ thuộc tự động

## Handoff Summary
- **Intent-relevant finding**: hệ thống là chat agent đa tenant (workspace cá nhân hoặc của tổ chức). Lượt trả lời chạy trong `Runner` ngay trong tiến trình FastAPI (`backend/src/app/modules/ai/runtime/runner.py`), phát sự kiện AG-UI qua SSE, phản chiếu sang Redis Streams (`runtime/live.py`) để `connect` và `stop` hoạt động giữa nhiều tiến trình; checkpoint LangGraph chỉ ghi xuống PostgreSQL khi lượt tạm dừng (`memory/checkpoints.py`). Quyền tool kiểm hai lớp (`tools/registry.py`, `tools/permissions.py`). Hội thoại là cây turn (`conversations/tree.py`, bảng `turns`) hỗ trợ sửa và tạo lại câu trả lời bằng nhánh.
- **Risks / follow-up**: (1) chưa có CI, E2E, ngưỡng coverage; (2) bản quét trước ghi UUIDv7 bằng thư viện ngoài, hiện đã dùng `uuid.uuid7` của stdlib (Python 3.14) và `uuidv7()` của PostgreSQL 18: mọi chỗ cần đồng bộ; (3) frontend lệch so với quyết định trong memory (BFF/Server Component, Orval, Next 16.4.6): thực tế Next 16.5.0, client-rendered, openapi-typescript; (4) pyproject khai báo `>=` cho thư viện AI nên phụ thuộc vào `uv.lock` để tái lập; (5) `backend/.env` không được mở.
