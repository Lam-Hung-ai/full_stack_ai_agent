# Code Structure

Quy mô (đo bằng đếm dòng, không gồm file sinh tự động và mã vendor): backend `src` khoảng 14.3 nghìn dòng, backend `tests` khoảng 7.5 nghìn dòng, frontend hand-written khoảng 13.0 nghìn dòng, frontend vendor UI (`components/ui`, `components/ai-elements`) khoảng 13.7 nghìn dòng, `generated_tables.py` 1256 dòng, `schema.sql` 1538 dòng.

## Root Layout

```text
.
├── backend/              ứng dụng FastAPI (uv)
├── frontend/             ứng dụng Next.js (pnpm)
├── db/                   migration dbmate và schema dump
├── deploy/               grafana (dashboards, provider), searxng (settings)
├── docs/                 kiến trúc, quyết định, nghiên cứu, thí nghiệm
├── compose.yaml          dịch vụ phát triển cục bộ
├── AGENTS.md, README.md
└── (không có .github, Dockerfile, pre-commit, Makefile)
```

## Backend (`backend/src/app/`)

```text
main.py                    lifespan (Redis, Runner), middleware, router, /health
config/                    settings.py (pydantic-settings), security.py (băm mật khẩu, JWT, token mờ)
database/                  session.py (engine async, search_path), generated_tables.py (sinh tự động)
common/
  dependencies/            auth, organization, workspace, rate_limit, storage
  exceptions/handlers.py   DomainError, fail(), error contract JSON
  schemas/                 common, pagination
  storage/                 client (ObjectStorage trên boto3), file_types, exceptions, schemas
  background.py, documents.py (Gotenberg), email.py, logging.py, redis.py, request_context.py
modules/
  auth/ users/ workspaces/ authorization/ organizations/ members/    nền tảng định danh và quyền
  conversations/           hội thoại, turn, connect, tìm kiếm, xuất, đặt tên
  folders/ files/ shares/  thư mục, tệp, chia sẻ
  llm/                     kết nối, mô hình, phân công mô hình (superuser)
  ai/                      agents, runtime, tools, models, memory, observability, skills, prompts
tools/                     CLI: database, iam, openapi, storage, loadtest, chat_eval, clean_schema
```

Mẫu mỗi module: `router.py` (HTTP), `schemas.py` (DTO Pydantic), `service.py` (nghiệp vụ, quyền, transaction), `repository.py` (truy vấn). Module lớn tách thêm file có chủ đích (ví dụ `conversations/turns.py`, `connect.py`, `interactions.py`, `tree.py`, `context.py`, `titles.py`, `search.py`, `export.py`; `files/generated.py`, `model_input.py`, `policy.py`, `cleanup.py`; `shares/links.py`, `copies.py`).

### Phân loại file nguồn backend

| Loại | Ví dụ |
|---|---|
| Controller/Handler | `modules/*/router.py` |
| Service/UseCase | `modules/*/service.py`, `conversations/turns.py`, `shares/copies.py`, `files/generated.py` |
| Repository/DAO | `modules/*/repository.py` |
| Model/Entity (DTO) | `modules/*/schemas.py`; bảng ở `database/generated_tables.py` |
| Configuration | `config/settings.py`, `config/security.py`, `database/session.py` |
| Middleware | `common/request_context.py`, `common/exceptions/handlers.py`, `ai/tools/permissions.py`, `ai/models/fallback.py` |
| Utility | `common/storage/file_types.py`, `ai/runtime/bundle.py`, `ai/runtime/lifecycle.py`, `conversations/tree.py` |
| Static/Asset | `ai/prompts/chat.md`, `ai/skills/spreadsheet-report/` |
| Migration | `db/migrations/*.sql` |
| Test | `backend/tests/**` |

## Database (`db/`)

Bốn migration: `chat_baseline` (nền tảng, 1436 dòng), `chat_search` (trigram, không dấu), `rename_messages_to_turns`, `llm_models`. `db/schema/schema.sql` là dump đã làm sạch. Hai schema: `chat_app` (bảng ứng dụng) và `langgraph_checkpoints` (do saver LangGraph quản lý, tạo bằng `uv run db checkpoints`). Có 27 bảng trong `chat_app`, nhiều hàm và trigger bảo vệ bất biến, extension `citext`, `pg_trgm`, `unaccent`.

## Frontend (`frontend/src/`)

```text
app/                   (app)/ (auth)/ (public)/ layout, providers.tsx, globals.css
components/
  ui/                  shadcn/ui (vendor)        ai-elements/  AI Elements (vendor)
  layout/              app-shell, page-header, theme-menu, theme-provider
  shared/              confirm-dialog, name-dialog
config/env.ts          cấu hình công khai
features/              admin, auth, chat, organizations, shares, workspaces
  <feature>/           api/ components/ hooks/ schemas/ types/ utils/ (+ index.ts barrel)
generated/api/         openapi.json, schema.ts (sinh tự động)
hooks/                 use-debounced-value, use-elapsed-seconds, use-highlighted-code, use-mobile, use-on-visible
lib/                   api/, auth/session.ts, storage/upload.ts, clipboard, download, highlighter, latex, math-plugin, random-id, utils
stores/                workspace-store.ts (Zustand, lưu id workspace)
```

Phân loại frontend: route/layout trong `app/`; component trong `features/*/components` và `components/*`; hook trong `features/*/hooks` và `hooks/`; client API trong `features/*/api` cùng `lib/api`; schema Zod trong `features/*/schemas`; store Zustand trong `features/chat/stores` và `stores/`; test đặt cạnh mã (`*.test.ts(x)`).

## Mẫu mã đáng chú ý

- **Error contract**: mọi lỗi nghiệp vụ qua `fail(status, code, ...)` trong `common/exceptions/handlers.py`; frontend ánh xạ bằng `ApiError`.
- **Dependency injection kiểu `Annotated`**: `CurrentUser`, `CurrentWorkspace`, `SessionDep`, `OptionalUser`, `SuperUser`.
- **Docstring mang mã quyết định**: `QD-xx`, `RR-xx`, mã use case (`C01`, `T07`, `O03`...) trỏ tới `docs/chat_development/nhat-ky/`.
- **Đăng ký công cụ theo `ToolSpec`** (`ai/tools/registry.py`): tên công cụ là hành động của quyền `tool.<tên>`; thêm công cụ phải thêm quyền vào `authorization/catalog.py`.
- **Skill như dữ liệu**: thư mục `ai/skills/<tên>/SKILL.md` với front matter, nạp bằng `read_skill`.
- **Thẻ công cụ ở frontend**: `features/chat/components/tool-cards/index.ts` (hiện rỗng) ánh xạ `tool_name` sang component.
- **Không có vòng phụ thuộc đã quan sát** giữa các module backend ở mức quét này; `turns.py` import nhiều module (conversations, files, llm, authorization, workspaces), là điểm điều phối trung tâm.
