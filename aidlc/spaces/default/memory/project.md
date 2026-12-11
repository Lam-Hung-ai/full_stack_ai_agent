# Project-Level Rules

> Project-specific specialisation and corrections. Loaded after `org.md` and
> `team.md` as strict-additive guidance.
> Populated by practices-discovery and the self-learning loop.
>
> Use sparingly: most teams don't need a project layer. Reach for it
> only when this specific project needs stable, durable guidance beyond the
> team practice (for example, package-specific release checks or an additional
> regression suite for a legacy component).

## Way of Working

<!-- Project-specific specialisation. Example: -->
<!-- This monorepo requires package-scoped branch names and a package owner -->
<!-- review in addition to the team's normal merge policy. -->
<!-- A project that merges into another branch than team.md names says so on its own line, read before team.md's: -->
<!-- - **Integration branch**: develop -->

## Walking Skeleton

<!-- Project-specific specialisation. Example: -->
<!-- The walking skeleton must exercise the legacy service adapter as well -->
<!-- as the new service boundary. -->

## Testing Posture

<!-- Project-specific specialisation. -->

## Guard Policy

<!-- Project-specific. Mode: strict, relaxed, or off. Strict here holds for every intent, whatever one person asks in chat; relaxed or off here applies to every intent whose policy came from its scope, unless the person sets another; changing this line changes it. A section under the retired Change Control heading, written by an earlier release, is still read. -->

## Deployment

<!-- Project-specific specialisation. -->

## Code Style

<!-- Project-specific specialisation. -->

## Tech Stack

<!-- Technology choices locked for this project. -->

Nguồn: kết quả Reverse Engineering ngày 2026-12-08 (commit 6c3a299), chi tiết tại `aidlc/spaces/default/codekb/full_stack_ai_agent/technology-stack.md`. Đây là hiện trạng quan sát từ manifest, chưa phải quyết định đã được team xác nhận.

- **Quy ước phiên bản**: tài liệu này chỉ ghi tên thư viện, không ghi số phiên bản. Phiên bản cụ thể nằm ở manifest và lockfile (`uv.lock`, `pnpm-lock.yaml`). Các thư viện AI không pin phiên bản, luôn dùng bản stable mới nhất (ràng buộc `>=` kèm lockfile, không dùng `==`).
- **Backend**: Python, FastAPI, Uvicorn, SQLAlchemy async với driver psycopg, Pydantic Settings. Quản lý gói bằng uv, build bằng `uv_build`.
- **Agent/AI**:
  - Backend Python: LangGraph (kèm langgraph-checkpoint và langgraph-checkpoint-postgres để lưu checkpoint trên PostgreSQL), LangChain, langchain-core, langchain-openrouter, langchain-openai (provider OpenRouter và OpenAI), ag-ui-protocol, ag-ui-langgraph, Langfuse, tavily-python, exa-py.
  - Frontend: @ag-ui/client, @ag-ui/core, ai (Vercel AI SDK).
  - Ngoại lệ pin có lý do: `pymupdf` giữ dòng 1.x vì 2.x kéo thêm onnxruntime, numpy và model layout không dùng; `uuid-utils` giới hạn dòng 0.x vì langsmith (qua langchain-core) yêu cầu dưới 1.0.
- **Dữ liệu và hạ tầng**: PostgreSQL, Redis, object storage tương thích S3 (RustFS khi chạy local, truy cập qua boto3), migration bằng dbmate.
- **Frontend** (stack đích do team chọn, kiến trúc Feature-Based trên App Router):
  - Lõi: TypeScript (strict mode), Next.js (bản stable, tránh canary), React, App Router, Turbopack, pnpm, ESLint + Prettier. Mặc định dùng React Server Components, chỉ chuyển sang Client Component khi cần tương tác, browser API hoặc hook.
  - UI: Tailwind CSS, shadcn/ui trên nền Base UI, Lucide React, clsx + tailwind-merge, class-variance-authority, Sonner, next-themes, Motion, TanStack Table, Recharts.
  - Dữ liệu: Native Fetch ở Server Component; TanStack Query cho phía client (query, mutation, cache); Zustand chỉ cho UI state; nuqs cho state trên URL; hợp đồng API qua OpenAPI (Pydantic) và sinh client, hook TanStack Query và schema Zod bằng Orval (thay openapi-typescript).
  - Form: React Hook Form, Zod, @hookform/resolvers, shadcn/ui Field, React DayPicker, date-fns.
  - Xác thực: FastAPI sở hữu authN/authZ (OAuth2/JWT, RBAC); backend giữ phiên bằng cookie Secure + HttpOnly, không có token trong JavaScript và không lưu token trong `localStorage`; Next.js không giữ phiên và không có BFF. Trình duyệt gọi `/api/v1` cùng origin qua `rewrites` nên cookie tự đi theo. Server Component đọc access token từ `cookies()` rồi gọi FastAPI bằng `Authorization: Bearer`, không chuyển tiếp cookie và không refresh token ở phía server. Next.js chỉ kiểm tra phiên ở mức UX (`proxy.ts`, server-side checks) và FastAPI vẫn kiểm quyền ở từng API.
  - Kiểm thử: Vitest, React Testing Library, Playwright (E2E), MSW, Husky + lint-staged, Storybook (tùy chọn).
  - Triển khai và giám sát: Docker (`output: "standalone"`), Traefik hoặc Nginx, GitHub Actions, Node.js LTS, Sentry, PostHog (tùy chọn), Vercel là phương án hosting thay thế.
  - Đã có từ 2026-12-08 (theo kế hoạch `docs/frontend-session-cookie-plan.md`, G0–G6): Orval (thay openapi-typescript), Playwright, MSW, GitHub Actions, `output: "standalone"`, `proxy.ts`, cookie phiên HttpOnly do backend giữ, Server Component cho trang chia sẻ công khai, khung app và trang hội thoại. Chưa có: nuqs, TanStack Table, Husky, Storybook, Prettier, Sentry, PostHog, Traefik/Nginx, `script-src` trong CSP (cần nonce hoặc SRI). Phần lớn component vẫn là Client Component; `features/chat` giữ phần tương tác ở client theo quyết định.
- **Observability**: OpenTelemetry (OTLP), Grafana LGTM, Langfuse (tùy chọn).
- **Công cụ phát triển**: Docker Compose, ruff, pyrefly, pytest, vitest, ESLint.
- **Chưa có trong code hiện tại**: IaC cloud, Dockerfile và cấu hình reverse proxy mẫu; test E2E chạy trên backend thật (E2E hiện dùng backend giả `frontend/e2e/mock-backend.mjs`).

## Decided

<!-- Decisions made in earlier stages that should not be re-asked. -->
<!-- Format: DECIDED: [decision] (Stage [slug], [date]) -->

- DECIDED: Frontend dùng Next.js (App Router, bản stable, không dùng canary) với TypeScript, Tailwind CSS, shadcn/ui, TanStack Query (User decision, 2026-12-08)
- DECIDED: Frontend theo kiến trúc Feature-Based (`src/features/<module>/{components,hooks,schemas,types}`), tương ứng với Modular Monolith ở backend (User decision, 2026-12-08)
- DECIDED: Backend là Python FastAPI Modular Monolith; FastAPI sở hữu toàn bộ business rules, database và authorization (User decision, 2026-12-08)
- DECIDED: Giao tiếp frontend và backend bằng REST API với hợp đồng OpenAPI (Pydantic), TypeScript client sinh tự động bằng Orval (User decision, 2026-12-08)
- DECIDED: Xác thực do FastAPI Auth API (OAuth2/JWT, access và refresh token) đảm nhiệm, phiên truyền bằng cookie Secure + HttpOnly; phân quyền theo RBAC từ backend (User decision, 2026-12-08)
- DECIDED: Không dùng BFF. Backend FastAPI giữ phiên bằng cookie HttpOnly (kể cả access token) để trình duyệt không giữ token trong JavaScript; trình duyệt gọi `/api/v1` cùng origin qua `rewrites` của Next; Server Component đọc access token từ `cookies()` và gọi FastAPI bằng Bearer, không refresh ở phía server. Thay quyết định BFF thật cùng ngày (User decision, 2026-12-08: người dùng chọn phương án A sau khi hỏi ý kiến kiến trúc sư)
- DECIDED: Dùng Orval thay hẳn openapi-typescript để sinh client, hook TanStack Query và schema Zod từ OpenAPI; một `mutator` duy nhất là điểm đổi transport (User decision, 2026-12-08)
- DECIDED: `features/chat` giữ lõi tương tác (luồng AG-UI, soạn tin, upload, phê duyệt công cụ) là Client Component; khung, kiểm tra phiên và dữ liệu ban đầu chuyển lên server. Kế hoạch: `docs/frontend-session-cookie-plan.md` (User decision, 2026-12-08)
- DECIDED: Zustand quản lý UI state phía client, TanStack Query quản lý server state, nuqs quản lý state trên URL (User decision, 2026-12-08)
- DECIDED: Form dùng React Hook Form với Zod; kiểm thử dùng Vitest, React Testing Library, Playwright và MSW; CI/CD dùng GitHub Actions (User decision, 2026-12-08)

## Scope Overrides

<!-- Custom scope rules for this project. -->

## Forbidden

<!-- Populated by practices-discovery affirmation gate. -->
<!-- Format: - NEVER [behavior] (affirmed [date]) -->
<!-- Example: - NEVER throw exceptions across service layer boundaries (affirmed 2026-05-17) -->

## Mandated

<!-- Populated by practices-discovery affirmation gate. -->
<!-- Format: - ALWAYS [behavior] (affirmed [date]) -->
<!-- Example: - ALWAYS use Result<T,E> for fallible operations in service layer (affirmed 2026-05-17) -->

- ALWAYS kiểm tra quyền ở từng API của FastAPI (qua `Depends`); phân quyền ở Next.js chỉ phục vụ UX và không được coi là lớp bảo vệ (affirmed 2026-12-08)
- ALWAYS truyền phiên bằng cookie HttpOnly và Secure, không lưu access token hay refresh token trong `localStorage` (affirmed 2026-12-08)
- ALWAYS dùng React Server Components theo mặc định cho trang và layout mới, và chỉ chuyển sang Client Component khi cần tương tác, browser API hoặc hook (phần tương tác của `features/chat` là ngoại lệ có chủ đích); code cũ chuyển dần theo `docs/frontend-session-cookie-plan.md` (affirmed 2026-12-08)
- ALWAYS sinh kiểu và client TypeScript từ OpenAPI schema của FastAPI thay vì tự định nghĩa DTO ở frontend (affirmed 2026-12-08)
- ALWAYS giữ dữ liệu từ backend trong TanStack Query và không sao chép vào Zustand để tránh hai nguồn dữ liệu (affirmed 2026-12-08)
- ALWAYS để backend sở hữu phiên: Next.js không giữ token, không refresh token ở phía server và không thêm lớp proxy hay BFF giữ phiên; mọi endpoint của backend dùng xác thực bằng cookie phải chống CSRF (kiểm `Origin` và `Sec-Fetch-Site`, `SameSite`) (affirmed 2026-12-08)
- ALWAYS validate dữ liệu vào ở frontend bằng Zod, và backend vẫn validate lại bằng Pydantic (affirmed 2026-12-08)

## Corrections

<!-- Project-specific corrections from human feedback. -->
<!-- Format: NEVER/ALWAYS [behavior] (learned [date]) -->
- Với câu hỏi lựa chọn, đưa khuyến nghị kèm lý do và tự đề xuất đáp án thay vì bắt người dùng chọn từng câu; phê duyệt, xác nhận tóm tắt và các điểm dừng của người dùng vẫn do người dùng quyết định. (learned 2026-12-11) <!-- cid:261211-module-boundary-refactor:functional-design:884beae4e7d00299e4c8302ba3a5a95799f561497477ee5409a7d9692ee16616 -->
