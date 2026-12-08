# Technology Stack

Phiên bản đọc từ manifest và lockfile ngày 2026-12-08: `backend/pyproject.toml`, `backend/uv.lock`, `backend/.python-version`, `frontend/package.json`, `frontend/pnpm-lock.yaml`, `compose.yaml`. "Resolved" là phiên bản trong lockfile (giá trị thực chạy); "Khai báo" là ràng buộc trong manifest.

## Languages và Runtime

| Thành phần | Phiên bản | Nguồn |
|---|---|---|
| Python (backend) | `.python-version` = 3.14; `requires-python >=3.14` | `backend/.python-version`, `pyproject.toml`, `uv.lock` |
| TypeScript | 6.0.3 (khai báo ^6.0.3), `strict: true`, target ES2017 | `frontend/package.json`, `tsconfig.json` |
| Node.js | không khai báo `engines`; `@types/node` 24.19.4 | `frontend/package.json` |
| SQL | PostgreSQL (migration thuần) | `db/` |

Backend dùng `uuid.uuid7` của thư viện chuẩn Python 3.14 (thay cho gói `uuid-utils` trước đây) và `uuidv7()` của PostgreSQL ở cột `id` sinh bởi DB.

## Backend Frameworks và Libraries

| Thư viện | Khai báo | Resolved | Vai trò |
|---|---|---|---|
| fastapi[standard] | >=0.165.2 | 0.165.2 | web framework |
| starlette | (gián tiếp) | 1.10.0 | nền của FastAPI |
| uvicorn[standard] | >=0.56.0 | 0.56.0 | ASGI server |
| pydantic | (gián tiếp) | 2.14.4 | schema |
| pydantic-settings | >=2.16.4 | 2.16.4 | cấu hình |
| python-dotenv | >=1.2.4 | 1.2.4 | đọc `.env` |
| sqlalchemy[asyncio] | >=2.1.10 | 2.1.10 | truy cập dữ liệu async |
| psycopg[binary] | >=3.3.9 | 3.3.9 | driver PostgreSQL (SQLAlchemy và saver) |
| langgraph | >=1.2.25 | 1.2.25 | runtime agent |
| langgraph-checkpoint | >=4.3.2 | 4.3.2 | checkpoint cơ sở |
| langgraph-checkpoint-postgres | >=3.2.1 | 3.2.1 | saver PostgreSQL |
| langchain | >=1.5.2 | 1.5.2 | `create_agent`, middleware, `init_chat_model` |
| langchain-core | >=1.9.2 | 1.9.2 | lõi |
| langchain-openrouter | >=0.3.0 | 0.3.0 | nhà cung cấp OpenRouter |
| langchain-openai | >=1.8.8 | 1.8.8 | nhà cung cấp OpenAI |
| ag-ui-protocol | >=1.0.0 | 1.0.0 | sự kiện AG-UI |
| ag-ui-langgraph | >=0.1.0 | 0.1.0 | `LangGraphAgent` |
| langfuse | >=5.3.0 | 5.3.0 | trace lượt chat (tuỳ chọn) |
| redis | >=8.2.0 | 8.2.0 | client Redis async |
| boto3 | >=1.44.20 | 1.44.20 | S3-tương-thích |
| pyjwt | >=2.15.1 | 2.15.1 | access token |
| argon2-cffi | >=25.1.0 | 25.1.0 | băm mật khẩu |
| cryptography | >=51.0.1 | 51.0.1 | Fernet mã hoá khoá API |
| email-validator | >=2.4.0 | 2.4.0 | kiểm tra email |
| httpx | >=0.29.0 | 0.29.0 | gọi dịch vụ HTTP (Gotenberg, SearXNG, crawl4ai) |
| tavily-python | >=0.8.5 | 0.8.5 | tìm kiếm và đọc trang |
| exa-py | >=2.30.0 | 2.30.0 | tìm kiếm và đọc trang |
| openpyxl | >=3.1.5 | 3.1.5 | đọc và ghi Excel |
| pymupdf | ==1.28.2 (pin cứng) | 1.28.2 | render trang PDF |
| opentelemetry-distro | >=0.67b1 | 0.67b1 | khởi chạy telemetry |
| opentelemetry-api / sdk | (gián tiếp) | 1.46.1 | telemetry |
| opentelemetry-exporter-otlp, các instrumentation | >=0.67b1 / >=1.46.1 | xem `uv.lock` | xuất OTLP, đo FastAPI, SQLAlchemy, psycopg, redis, httpx... |

Công cụ build và phát triển backend:

| Công cụ | Khai báo | Resolved |
|---|---|---|
| uv_build (build backend) | >=0.12.9,<0.13.0 | theo uv |
| ruff | >=0.17.6 | 0.17.6 |
| pyrefly | >=1.5.2 | 1.5.2 |
| pytest | >=9.1.1 | 9.2.0 |
| pytest-asyncio | >=1.5.0 | 1.5.0 |
| fakeredis | >=2.41.0 | 2.41.0 |
| sqlacodegen | >=5.0.0 | 5.0.0 |
| boto3-stubs[s3] | ~=1.44.20 | 1.44.20 |
| dbmate | công cụ ngoài, chưa pin | không có trong lockfile |

## Frontend Frameworks và Libraries

| Thư viện | Khai báo | Resolved | Vai trò |
|---|---|---|---|
| next | 16.5.0 (pin cứng) | 16.5.0 | framework, App Router, Turbopack |
| react / react-dom | 19.3.1 (pin cứng) | 19.3.1 | UI |
| @tanstack/react-query | ^5.108.6 | 5.108.6 | server state |
| zustand | ^5.1.0 | 5.1.0 | state UI cục bộ |
| react-hook-form | ^7.93.0 | 7.93.0 | form |
| @hookform/resolvers | ^7.0.12 | 7.0.12 | nối Zod |
| zod | ^4.6.7 | 4.6.7 | validate |
| @ag-ui/client, @ag-ui/core | ^1.0.5 | 1.0.5 | giao thức AG-UI phía client |
| ai | ^7.1.1 | 7.1.1 | chỉ import kiểu (ChatStatus, UIMessage, ToolUIPart) |
| tailwindcss, @tailwindcss/turbopack | ^4.3.5 | 4.3.5 | CSS tiện ích |
| @base-ui/react | ^1.9.0 | 1.9.0 | primitive UI |
| radix-ui | ^1.8.3 | 1.8.3 | primitive UI |
| shadcn, @shadcn/react | ^4.24.1, ^0.3.1 | 4.24.1, 0.3.1 | CLI và hỗ trợ shadcn (`components.json`, style `radix-nova`) |
| lucide-react | ^1.88.0 | 1.88.0 | biểu tượng |
| class-variance-authority, cn, tw-animate-css | ^0.7.1, ^0.5.2, ^1.4.0 | 0.7.1, 0.5.2, 1.4.0 | tiện ích style |
| next-themes | ^0.4.6 | 0.4.6 | chủ đề sáng tối |
| motion | ^15.0.1 | 15.0.1 | hoạt ảnh |
| sonner | ^2.0.8 | 2.0.8 | toast |
| recharts | ^3.11.3 | 3.11.3 | biểu đồ |
| @xyflow/react | ^13.0.3 | 13.0.3 | sơ đồ node (ai-elements canvas) |
| streamdown, @streamdown/math, remend | ^2.8.1, ^1.0.4, ^1.5.1 | 2.8.1, 1.0.4, 1.5.1 | render Markdown streaming và toán |
| shiki | ^4.6.0 | 4.6.0 | tô màu mã |
| katex | ^0.19.1 | 0.19.1 | công thức toán |
| date-fns, react-day-picker | ^4.4.0, ^10.0.2 | 4.4.0, 10.0.2 | ngày |
| cmdk, vaul, input-otp, embla-carousel-react, react-resizable-panels, use-stick-to-bottom, tokenlens, nanoid, uuid | xem `package.json` | uuid 14.0.3 | tiện ích UI |

Công cụ phát triển frontend:

| Công cụ | Khai báo | Resolved |
|---|---|---|
| vitest | ^5.1.2 | 5.1.2 (vite 8.4.1) |
| @testing-library/react / jest-dom | ^16.3.3 / ^8.0.0 | 16.3.3 / 8.0.0 |
| jsdom | ^31.0.1 | 31.0.1 |
| eslint, eslint-config-next | ^10.16.0, 16.5.0 | 10.16.0, 16.5.0 |
| openapi-typescript | ^7.13.0 | 7.13.0 |
| pnpm | trình quản lý gói (`pnpm-lock.yaml` lockfileVersion 9.0) | không pin phiên bản trong `package.json` |

## Dữ liệu và Hạ tầng (compose.yaml, chỉ phát triển)

| Dịch vụ | Image | Ghi chú |
|---|---|---|
| PostgreSQL | postgres:18.0 | cổng 5433; schema `chat_app`, `langgraph_checkpoints`; extension citext, pg_trgm, unaccent |
| Redis | redis:8.2 | stream, pub/sub, giới hạn tốc độ |
| RustFS | rustfs/rustfs:1.0.0-rc.5 | S3-tương-thích, cổng 9000 và 9001 |
| Mailpit | axllent/mailpit:v1.27 | bắt thư SMTP |
| Gotenberg | gotenberg/gotenberg:8.37.0 | Word sang PDF |
| SearXNG | searxng/searxng:2026.11.2-cccbc9e15 | tìm kiếm web |
| crawl4ai (profile) | unclecode/crawl4ai:0.9.2 | đọc trang bằng trình duyệt headless |
| Grafana LGTM (profile) | grafana/otel-lgtm theo digest | OTLP 4317 và 4318, Grafana cổng 4010 |

## Observability

OpenTelemetry (OTLP) qua `opentelemetry-instrument`, Grafana LGTM cục bộ với 7 dashboard, Langfuse tuỳ chọn (che nội dung mặc định), log JSON có `request_id`.

## Chưa có trong code hiện tại

CI/CD, Dockerfile, IaC cloud, E2E trình duyệt (Playwright), MSW, Husky/lint-staged, Prettier, Sentry, Orval, `proxy.ts`, nuqs, TanStack Table, Storybook, pre-commit. Chưa kiểm tra thấy `output: "standalone"` trong `next.config.ts`.
