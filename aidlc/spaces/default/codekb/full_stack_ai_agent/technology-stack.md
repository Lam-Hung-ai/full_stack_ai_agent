# Technology Stack

Nguồn: `backend/pyproject.toml`, `frontend/package.json`, `compose.yaml`. Phiên bản chính xác nằm ở `backend/uv.lock` và `frontend/pnpm-lock.yaml`; ở đây ghi ràng buộc trong manifest.

## Backend

| Mục | Công nghệ |
|---|---|
| Ngôn ngữ | Python `>=3.14` (`requires-python`) |
| Web | FastAPI `>=0.165`, Uvicorn, Pydantic Settings |
| Dữ liệu | SQLAlchemy async `>=2.1`, psycopg 3 (dùng chung cho SQLAlchemy và saver LangGraph), PostgreSQL 18 |
| Agent/AI | LangGraph, langgraph-checkpoint-postgres, LangChain, langchain-openrouter, langchain-openai, ag-ui-protocol, ag-ui-langgraph, Langfuse, tavily-python, exa-py |
| Hạ tầng | Redis, boto3 (S3/RustFS), pymupdf `==1.28.2` (pin có lý do), openpyxl, httpx |
| Bảo mật | pyjwt, argon2-cffi, cryptography |
| Quan sát | OpenTelemetry (distro, OTLP, nhiều instrumentation), Grafana LGTM |
| Quản lý gói/build | uv, `uv_build` (`module-name = "app"`) |
| Lint/kiểu/test | ruff `>=0.17` (`select = ["E","F","I"]`), pyrefly `>=1.5` (`search-path = ["src","."]`), pytest `>=9.1` + pytest-asyncio (`asyncio_mode = "auto"`), fakeredis, sqlacodegen |

## Frontend

| Mục | Công nghệ |
|---|---|
| Ngôn ngữ/runtime | TypeScript `^6` (strict), Node 24 (CI), pnpm 12 |
| Framework | Next.js `16.5.0` (App Router, Turbopack, `cacheComponents`, `output: "standalone"`), React `19.3.1` |
| UI | Tailwind CSS 4, shadcn/Base UI, Radix, Lucide, Sonner, next-themes, Motion, Recharts, streamdown, shiki, katex |
| Dữ liệu | TanStack Query 5, Zustand 5, Orval 8 (client và Zod từ OpenAPI), zod 4, react-hook-form |
| Agent | `@ag-ui/client`, `@ag-ui/core`, `ai` |
| Kiểm thử | vitest 5, React Testing Library, MSW 3, Playwright 1.65 |
| Lint | ESLint 10 + `eslint-config-next` (`core-web-vitals`, `typescript`); không có Prettier, không có plugin kiểm ranh giới |

## Hạ tầng cục bộ và CI

`compose.yaml`: grafana/otel-lgtm, postgres 18.0, redis 8.2, rustfs, mailpit, gotenberg, searxng, crawl4ai. CI: GitHub Actions (`.github/workflows/ci.yml`) và GitLab (`.gitlab-ci.yml`). Migration: dbmate 2.35.1. Chưa có IaC cloud, Dockerfile, cấu hình reverse proxy mẫu.

## Công cụ có thể dùng cho intent

Không có sẵn `import-linter`, `dependency-cruiser` hay quy tắc `no-restricted-imports` trong manifest nào (đã tìm trong `pyproject.toml`, `package.json`, `eslint.config.mjs`). Công cụ thêm mới cần bổ sung vào nhóm `dev` của `pyproject.toml` hoặc `devDependencies` của `package.json` và vào bước `run` của CI (`ci.yml` jobs `backend`, `frontend`; `.gitlab-ci.yml` tương đương).
