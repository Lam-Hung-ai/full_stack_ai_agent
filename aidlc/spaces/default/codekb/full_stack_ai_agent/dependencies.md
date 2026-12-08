# Dependencies

Danh sách đầy đủ phiên bản nằm ở [technology-stack.md](technology-stack.md). File này nêu cấu trúc phụ thuộc, nhóm theo mục đích, và các điểm cần chú ý. Phiên bản resolved đọc từ `backend/uv.lock` và `frontend/pnpm-lock.yaml` ngày 2026-12-08.

## Dịch vụ ngoài (runtime)

| Dịch vụ | Bắt buộc? | Dùng ở | Biến cấu hình |
|---|---|---|---|
| PostgreSQL | bắt buộc | toàn bộ module, saver checkpoint | `DATABASE_URL` (driver `postgresql+psycopg`), `DBMATE_DATABASE_URL` cho dbmate |
| Redis | gần như bắt buộc (không có thì live view và dừng chéo tiến trình suy giảm, rate limit rơi về bộ nhớ) | `ai/runtime/live.py`, `common/dependencies/rate_limit.py` | `REDIS_URL` |
| Object storage S3 | bắt buộc cho tệp | `common/storage`, `files`, `shares` | `STORAGE_*` |
| Nhà cung cấp LLM | bắt buộc để chat (503 `model_not_configured` nếu thiếu) | `llm/catalog`, `ai/models` | cấu hình trong `/admin/llm`, khoá mã hoá bằng `LLM_ENCRYPTION_KEY` |
| SMTP | tuỳ chọn (không có thì thư bị bỏ kèm cảnh báo) | `common/email`, `auth/letters`, `members/letters` | `SMTP_*`, `FRONTEND_URL` |
| Gotenberg | tuỳ chọn (không có thì Word được báo là không đọc được) | `common/documents`, `files/model_input` | `GOTENBERG_URL` |
| SearXNG, Tavily, Exa | tuỳ chọn; công cụ `search_web` chỉ được đưa ra khi có ít nhất một | `ai/tools/web.py` | `SEARXNG_URL`, `TAVILY_API_KEY`, `EXA_API_KEY`, `WEB_SEARCH_PROVIDERS` |
| crawl4ai, Tavily, Exa | tuỳ chọn; `read_web_page` | `ai/tools/web.py` | `CRAWL4AI_URL`, `CRAWL4AI_API_TOKEN`, `WEB_READ_PROVIDERS` |
| Langfuse | tuỳ chọn (tắt khi khoá rỗng) | `ai/observability/tracing.py` | `LANGFUSE_*` |
| Bộ thu OTLP (Grafana LGTM) | tuỳ chọn | `opentelemetry-instrument` | `OTEL_*` trong `deploy/grafana/backend.env.example` |
| dbmate, `pg_dump`, `initdb`, `pg_ctl` | công cụ ngoài cho migration và test | `db/`, `backend/tests/support/postgres.py` | không có trong lockfile |

## Phụ thuộc backend theo nhóm

- **Web và dữ liệu**: fastapi, starlette, uvicorn, pydantic, pydantic-settings, sqlalchemy (asyncio), psycopg. Bảng truy cập qua `generated_tables.py` do sqlacodegen sinh (nhóm dev).
- **Agent và AI**: langgraph, langgraph-checkpoint, langgraph-checkpoint-postgres, langchain, langchain-core, langchain-openrouter, langchain-openai, ag-ui-protocol, ag-ui-langgraph. Chỉ `pymupdf` pin cứng; các thư viện AI còn lại dùng cận dưới và dựa vào `uv.lock` để tái lập. Một số test bảo vệ chuỗi ghép LangGraph và AG-UI (`tests/api/agent`, `tests/api/llm/test_admin.py::test_langchain_still_lists_its_providers`) vì mã đọc bảng nhà cung cấp riêng của LangChain.
- **Bảo mật**: pyjwt, argon2-cffi, cryptography (Fernet), email-validator.
- **Hạ tầng**: redis, boto3 (kèm boto3-stubs), httpx, langfuse.
- **Xử lý tệp**: openpyxl, pymupdf.
- **Tìm kiếm web**: tavily-python, exa-py, httpx.
- **Telemetry**: opentelemetry-distro, opentelemetry-exporter-otlp và nhiều gói instrumentation. Trong đó có các gói không ứng với thành phần nào của stack (ví dụ tortoiseorm, grpc, wsgi, jinja2, sqlite3, click, urllib, urllib3, boto3sqs): cân nhắc gỡ.
- **Phát triển**: ruff, pyrefly, pytest, pytest-asyncio, fakeredis, sqlacodegen, boto3-stubs.

## Phụ thuộc frontend theo nhóm

- **Framework**: next, react, react-dom (pin cứng cả ba).
- **Dữ liệu và giao thức**: @tanstack/react-query, @ag-ui/client, @ag-ui/core, ai (chỉ import kiểu: `ChatStatus`, `UIMessage`, `ToolUIPart`...), zod, react-hook-form, @hookform/resolvers, zustand.
- **UI**: tailwindcss, @tailwindcss/turbopack, @base-ui/react, radix-ui, shadcn, @shadcn/react, lucide-react, class-variance-authority, cn, tw-animate-css, next-themes, motion, sonner, vaul, cmdk, input-otp, embla-carousel-react, react-resizable-panels, recharts, @xyflow/react, react-day-picker, date-fns.
- **Nội dung chat**: streamdown, @streamdown/math, remend, shiki, katex, use-stick-to-bottom, tokenlens.
- **Tiện ích**: uuid (dùng `v7`), nanoid.
- **Phát triển**: typescript, eslint, eslint-config-next, vitest, @testing-library/react, @testing-library/jest-dom, jsdom, openapi-typescript, @types/*.
- Lưu ý: cả `@base-ui/react` và `radix-ui` cùng có mặt (shadcn style `radix-nova`); `cn` và `class-variance-authority` cùng tồn tại bên cạnh `lib/utils.ts`.

## Phụ thuộc nội bộ giữa các thành phần

### Backend module (hướng phụ thuộc chính)

```mermaid
flowchart TD
  Main["main.py"] --> Routers["modules/*/router.py"]
  Routers --> CommonDeps["common/dependencies"]
  Routers --> Services["modules/*/service.py"]
  Services --> Repos["modules/*/repository.py"]
  Repos --> Tables["database/generated_tables.py"]
  Conv["conversations/turns.py"] --> Runtime["ai/runtime"]
  Conv --> Files["files"]
  Conv --> Authz["authorization"]
  Conv --> LLMc["llm/catalog"]
  Conv --> Wks["workspaces"]
  Runtime --> Agents["ai/agents"]
  Agents --> Tools["ai/tools"]
  Agents --> Models["ai/models"]
  Tools --> Files
  Shares["shares"] --> Files
  Members["members"] --> Authz
  CommonDeps --> Auth["auth/repository"]
  CommonDeps --> Wks
```

Text fallback: `main.py` gắn router; router dùng dependency chung và service; service dùng repository; repository dùng bảng sinh tự động. `conversations/turns.py` là điểm điều phối: phụ thuộc runtime AI, files, authorization, llm catalog, workspaces. Runtime AI dùng agent, agent dùng tools và models. `shares` dùng `files`; `members` dùng `authorization`. Dependency chung dùng `auth/repository` và `workspaces`.

### Frontend feature

`app/` phụ thuộc `features/*` (qua `index.ts`) và `components/*`. `features/*` phụ thuộc `lib/api`, `lib/auth`, `components/ui`, `hooks/`. `features/shares` dùng thành phần của `features/chat`; `features/chat` dùng tiện ích `features/workspaces`. Không phát hiện phụ thuộc vòng ở mức quét này. `components/ui` và `ai-elements` không phụ thuộc feature.

### Giữa frontend và backend

Hợp đồng qua OpenAPI: `uv run openapi` (backend) sinh `openapi.json`, `openapi-typescript` sinh `schema.ts` (`pnpm generate:api`). Runtime: trình duyệt gọi `/api/v1` trên origin Next; `next.config.ts` rewrite sang `BACKEND_URL`.

## Điểm cần chú ý

- Phiên bản đã nâng lên mới nhất so với lần quét trước; quyết định trong memory dự án còn ghi Next.js 16.4.6, `ag-ui-langgraph==0.0.47`, LangGraph `==1.2.16` (pin), trong khi thực tế là 16.5.0, 0.1.0 và `>=1.2.25`.
- Gói `uv-build` bị chặn trong khoảng `<0.13.0`; khi nâng uv cần sửa `pyproject.toml`.
- Nhiều thư viện frontend ở phiên bản major mới (TypeScript, ESLint, Vitest, Zod, lucide-react, motion, react-day-picker, @hookform/resolvers); cần theo dõi tương thích với `eslint-config-next`.
- Không có công cụ quét lỗ hổng phụ thuộc tự động (không CI, không Dependabot).
