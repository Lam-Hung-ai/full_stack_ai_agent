## Developer Code Scan Results

Repo: `full_stack_ai_agent` (dự án gốc chưa ghi nhận repo). Intent: `module-boundary-refactor`. Quét lại toàn bộ (`./`), head commit `343d3dabd95401cb56a83703f1149d1afe77a892`, độ sâu Minimal.

### Scan Coverage
- **Analyzed deeply**:
  - `backend/src/app/modules/` (toàn bộ 12 module: import, router, service, repository)
  - `backend/src/app/common/`, `backend/src/app/config/`, `backend/src/app/database/session.py`, `backend/src/app/main.py`
  - `backend/pyproject.toml`, `backend/AGENTS.md` (mục 4, 6, 7, 8, 14)
  - `backend/tests/` (bố cục và import từ `app.modules`, các `monkeypatch`)
  - `frontend/src/features/`, `frontend/src/app/`, `frontend/src/lib/`, `frontend/src/hooks/`, `frontend/src/stores/`, `frontend/src/proxy.ts`
  - `frontend/eslint.config.mjs`, `frontend/package.json`, `frontend/tsconfig.json`, `frontend/vitest.config.mts`, `frontend/next.config.ts`, `frontend/AGENTS.md` (mục 6, 7)
  - `.github/workflows/ci.yml`, `.gitlab-ci.yml`, `compose.yaml`
- **Skimmed only**:
  - `docs/` (chỉ tên thư mục và tệp), `db/migrations/`, `db/schema/`, `deploy/`
  - `backend/src/app/database/generated_tables.py`, `backend/src/app/tools/`, `backend/src/app/modules/ai/` (chỉ import và kích thước)
  - `frontend/src/components/ui/`, `frontend/src/components/ai-elements/`, `frontend/src/generated/api/` (sinh tự động), `frontend/e2e/`
- **Left out**: `.git/`, `.idea/`, `.playwright-mcp/`, `__pycache__/`, `backend/.venv/`, `frontend/node_modules/`, `frontend/.next/`, và phần cài đặt AI-DLC (`.claude/`, `aidlc/`, `aidlc.settings*.json`, `.mcp.json`).

### Packages Found
- `agent-backend` (`backend/`) — ứng dụng — Python 3.14 — FastAPI modular monolith, gói `app` dưới `src/`.
- `frontend` (`frontend/`) — ứng dụng — TypeScript — Next.js App Router, kiến trúc Feature-Based.
- Module backend `backend/src/app/modules/*`: `auth`, `users`, `workspaces`, `organizations`, `members`, `authorization`, `conversations`, `folders`, `files`, `shares`, `llm`, `ai` (12 module, mỗi module có `__init__.py` rỗng, riêng `ai` có thêm package con).
- Feature frontend `frontend/src/features/*`: `admin`, `auth`, `chat`, `organizations`, `shares`, `workspaces` (6 feature, mỗi feature có `index.ts`).

### Build System
- **Type**: uv + `uv_build` (backend), pnpm + Next.js/Turbopack (frontend), dbmate (migration SQL), Orval (client sinh từ OpenAPI).
- **Config Files**: `backend/pyproject.toml`, `backend/uv.lock`, `frontend/package.json`, `frontend/pnpm-lock.yaml`, `frontend/next.config.ts`, `frontend/orval.config.ts`, `compose.yaml`.
- **Build Dependencies**: `frontend` `generate:api` chạy `uv run --directory ../backend openapi` rồi `orval` (`frontend/package.json` dòng `generate:api`); phụ thuộc một chiều frontend -> backend ở thời điểm sinh client.

### APIs Discovered
- REST `/api/v1` (FastAPI) — `backend/src/app/modules/*/router.py`, lắp ở `backend/src/app/main.py:92-106` — khoảng 70 endpoint trên 13 router (auth 10, users 1, workspaces 2, authorization 5, conversations 14, folders 4, organizations 3, members 7 + invitations 3, files 3, shares 3 + share-links 3, llm 12).
- AG-UI agent (`backend/src/app/modules/ai/runtime/agui.py`, dùng ở `main.py:15`) — luồng sự kiện cho lượt chat.

### Frameworks & Libraries
- Xem `technology-stack.md`. Quan trọng với intent: ruff, pyrefly, pytest (backend), ESLint 10 với `eslint-config-next`, TypeScript strict, vitest, Playwright (frontend).

### Test Coverage
- **Test Directories**: `backend/tests/{api,unit,security,integration,fixtures,support}`; `frontend/src/**/*.test.{ts,tsx}` (32 tệp), `frontend/e2e/`.
- **Test Frameworks**: pytest + pytest-asyncio (`asyncio_mode = "auto"`), vitest + React Testing Library + MSW, Playwright.
- **Coverage Config**: absent (không có ngưỡng coverage ở `pyproject.toml` hay `vitest.config.mts`).

### Code Quality Indicators
- **Linting**: ruff `select = ["E", "F", "I"]` (`backend/pyproject.toml`, mục `[tool.ruff.lint]`); pyrefly `search-path = ["src", "."]`; ESLint chỉ có `no-restricted-properties` cho `crypto.randomUUID` và `navigator.clipboard` (`frontend/eslint.config.mjs`). Không có import-linter, dependency-cruiser hay `no-restricted-imports`.
- **CI/CD**: `.github/workflows/ci.yml` (jobs `backend`, `frontend`, `e2e`, `contract`), `.gitlab-ci.yml` tương đương. Backend chạy `ruff check`, `pyrefly check`, `pytest -q`; frontend chạy `pnpm lint`, `typecheck`, `test`, `build`.
- **Documentation**: `AGENTS.md` ở gốc, `backend/AGENTS.md` (2653 dòng), `frontend/AGENTS.md` (1268 dòng), `docs/` rất dày (kiến trúc, quyết định, sprint).

### Technical Debt Signals
- Chu trình module `conversations` <-> `files`: `backend/src/app/modules/conversations/turns.py:50` (`from app.modules.files.service import FileService, file_part`) và `backend/src/app/modules/files/service.py:29` (`from app.modules.conversations.service import ConversationService`, dùng ở `:184`).
- Import repository của module khác (6 tệp, 10 câu import; chi tiết ở `code-quality-assessment.md`): `conversations/export.py:25`, `conversations/turns.py:49`, `members/service.py:23,25`, `shares/service.py:23,27`, `shares/copies.py:25,30,34`, và `common/dependencies/auth.py:12`.
- `__init__.py` của 12 module backend đều rỗng (0 byte), nên không có hợp đồng công khai; mọi import đi qua tệp nội bộ.
- Frontend: 7 dòng import đi vòng qua `index.ts` của feature (chi tiết ở `code-quality-assessment.md`); `shares/utils/branch.ts` lặp logic dựng `RowView` và đi nhánh của `features/chat`.
- 10 chỗ `eslint-disable` trong `frontend/src` (không tính `generated`), 2 chỗ `noqa`/`type: ignore` ở backend, 0 TODO/FIXME.

## Handoff Summary
- **Intent-relevant finding**: Đồ thị module backend chỉ có đúng một chu trình giữa các module trong `modules/*`: `conversations` -> `files` (`conversations/turns.py:47-50`, `conversations/schemas.py:16`) và `files` -> `conversations` (`files/service.py:29`). Không có chu trình ở mức tệp. 10 câu import `repository` của module khác nằm ở 6 tệp; không `__init__.py` nào export gì. Frontend không có chu trình giữa feature, nhưng 7 dòng import bỏ qua `index.ts` và chưa có quy tắc tự động nào.
- **Risks / follow-up**: Test patch trực tiếp tên trong module nội bộ (`tests/api/tools/conftest.py:81` patch `turns.SPECS_BY_NAME`, `:82` patch `chat.TOOLS`, `:83-87` patch `service.PERSONAL_ALLOWED`; `tests/api/files/*` patch `model_input` và `generated`), nên di chuyển hay đổi tên các ký hiệu này làm vỡ bộ test. `common/dependencies/auth.py:12` import `auth.repository` trái `backend/AGENTS.md` dòng 1087 ("common không import module feature"); mọi module cần `Principal` từ `common.dependencies.auth` nên mọi module gián tiếp phụ thuộc `auth`. Quy tắc import-linter cần cho phép `common.dependencies.*` hoặc dời `Principal` ra khỏi đó.
