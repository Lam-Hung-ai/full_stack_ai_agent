# Component Inventory

31 thành phần. Mỗi mục nêu trách nhiệm, vị trí và phụ thuộc chính. Phụ thuộc đi theo hướng: frontend phụ thuộc API backend qua HTTP, không import mã backend.

## Backend

### Backend App Entry
- Vị trí: `backend/src/app/main.py`, `backend/src/app/__init__.py`.
- Trách nhiệm: tạo ứng dụng FastAPI, `lifespan` (tạo Redis, `Runner`, tác vụ nghe lệnh dừng; khi tắt chờ lượt chạy, rút `background`, flush trace Langfuse), middleware (CORS, `RequestIdMiddleware`, xử lý lỗi), gắn 13 router dưới `/api/v1`, `/health`.
- Phụ thuộc: mọi module, `common`, `config`.

### Auth Module
- Vị trí: `modules/auth/` (router, service, repository, schemas, letters).
- Trách nhiệm: đăng ký, đăng nhập, refresh token xoay vòng theo family có thời gian ân hạn, đăng xuất, xác minh email, đặt lại mật khẩu; cookie phiên.
- Phụ thuộc: `config/security.py`, `common/email`, `common/dependencies/rate_limit`, bảng `refresh_tokens`, `verifications`, `user_accounts`.

### Users Module
- Vị trí: `modules/users/`. Trách nhiệm: hồ sơ người dùng hiện tại (`GET /users/me`). Phụ thuộc: bảng `users`.

### Workspaces Module
- Vị trí: `modules/workspaces/`. Trách nhiệm: liệt kê workspace, giải `WorkspaceContext` và kiểm tra thành viên mỗi request. Phụ thuộc: `organizations`, `members` qua bảng.

### Authorization Module
- Vị trí: `modules/authorization/` (catalog, service, repository, router).
- Trách nhiệm: danh mục quyền trong mã, vai trò theo tổ chức, kiểm tra `require(workspace, resource, action)`, quyền mặc định của workspace cá nhân (`PERSONAL_ALLOWED`).
- Phụ thuộc: bảng `permissions`, `organization_roles`, `role_permissions`, `member_role_assignments`.

### Organizations Module
- Vị trí: `modules/organizations/`. Trách nhiệm: tạo, xem, sửa tổ chức. Phụ thuộc: `authorization`, `workspaces`; trigger DB tạo workspace và vai trò.

### Members Module
- Vị trí: `modules/members/` (router, service, repository, letters).
- Trách nhiệm: thành viên, gán vai trò, lời mời bằng email, rời tổ chức; bảo vệ "luôn còn chủ sở hữu" và "không cấp quá quyền mình có".
- Phụ thuộc: `authorization`, `common/email`, `conversations` (dừng lượt của người rời đi).

### Conversations Module
- Vị trí: `modules/conversations/`.
- Trách nhiệm: CRUD hội thoại, lịch sử theo nhánh, `TurnService` (gửi, sửa, tạo lại, resume, dừng, xoá), `ConnectService`, `interactions` (câu hỏi tạm dừng), `titles` (đặt tên nền), `search`, `export`, `tree`, `context`.
- Phụ thuộc: `ai/runtime`, `ai/memory`, `ai/tools`, `llm/catalog`, `files`, `authorization`, `workspaces`, `common/background`.

### Folders Module
- Vị trí: `modules/folders/`. Trách nhiệm: thư mục gom hội thoại theo workspace. Phụ thuộc: bảng `conversation_folders`.

### Files Module
- Vị trí: `modules/files/` (service, repository, policy, generated, model_input, cleanup, router).
- Trách nhiệm: tải lên bằng URL ký sẵn, ghi nhận tệp, chính sách loại tệp, render tệp do agent tạo (CSV, Markdown, TXT, XLSX, chặn công thức), đổi tệp thành phần mô hình đọc được (ảnh, trang PDF, Word qua Gotenberg, Excel thành CSV, văn bản), dọn tệp mồ côi.
- Phụ thuộc: `common/storage`, `common/documents`, bảng `stored_files`, `turn_files`.

### Shares Module
- Vị trí: `modules/shares/` (service, copies, links, repository, router).
- Trách nhiệm: xuất bản bản chụp cả cây, token liên kết (HMAC, DB chỉ giữ SHA-256), xem công khai hoặc nội bộ, thu hồi, sao chép thành chat riêng dưới lease.
- Phụ thuộc: `files`, `common/storage`, bảng `share_snapshot_*`, `conversation_copy_*`.

### LLM Module
- Vị trí: `modules/llm/` (catalog, crypto, service, repository, router).
- Trách nhiệm: kết nối nhà cung cấp, mô hình, phân công theo mục đích; `ModelCatalog.chain(purpose)` giải thành `ModelChain`; mã hoá khoá bằng Fernet; kiểm tra gói nhà cung cấp đã cài.
- Phụ thuộc: `langchain` (`init_chat_model`), `config/settings`, bảng `llm_*`.

### AI Runtime
- Vị trí: `modules/ai/runtime/` (runner, agui, live, stream, bundle, lifecycle), `ai/memory/checkpoints.py`, `ai/observability/tracing.py`, `ai/dependencies.py`.
- Trách nhiệm: `Runner` chạy lượt trong asyncio task, hàng đợi và slot, timeout, dừng nội bộ hoặc qua Redis, shutdown êm; `TurnAgent` bọc `LangGraphAgent`; `LiveStore` (Redis Streams, view, owner, pub/sub dừng); `BundleBuilder` thu thập tin nhắn AG-UI; `OpenSpans` đóng span dở; `TurnSaver` và `durable_saver` cho checkpoint khi tạm dừng; tracing Langfuse có che nội dung.
- Phụ thuộc: `ag_ui`, `langgraph`, `redis`, `ai/agents`, `ai/tools`, `llm/catalog`.

### AI Agents and Tools
- Vị trí: `modules/ai/agents/`, `ai/tools/`, `ai/models/`, `ai/skills/`, `ai/prompts/`.
- Trách nhiệm: agent `chat` (`create_agent` với middleware quyền công cụ và dự phòng mô hình); công cụ `get_current_time`, `create_file`, `read_skill`, `search_web`, `read_web_page`, `ask_user`; `ToolSpec` và quyền hai lớp; SSRF guard `public_url`; nhà cung cấp web theo thứ tự có dự phòng; mô hình giả cho tải thử; skill `spreadsheet-report`; prompt `chat.md`.
- Phụ thuộc: `langchain`, `httpx`, `tavily`, `exa`, `ai/runtime`, `files/generated`.

### Common Infrastructure
- Vị trí: `backend/src/app/common/`, `backend/src/app/config/`.
- Trách nhiệm: xác thực và workspace dependency, giới hạn tốc độ, xử lý lỗi, request id, log JSON, Redis client, tác vụ nền, email SMTP, Gotenberg, adapter S3, nhận diện loại tệp, phân trang, cấu hình `Settings`, băm mật khẩu và JWT.
- Phụ thuộc: boto3, redis, httpx, pydantic-settings, pyjwt, argon2.

### Database Layer
- Vị trí: `backend/src/app/database/`. Trách nhiệm: engine async psycopg với `search_path=chat_app,public`, `SessionLocal`, `get_session`, bảng sinh tự động (không sửa tay). Phụ thuộc: SQLAlchemy.

### Backend CLI Tools
- Vị trí: `backend/src/app/tools/` (database, iam, openapi, storage, loadtest, chat_eval, clean_schema; `chat_eval_files/`, `chat_eval_questions.json`).
- Trách nhiệm: xuất schema, sinh bảng, tạo bảng checkpoint, đồng bộ quyền, in OpenAPI, tạo bucket và dọn tệp, kiểm thử tải, chấm câu hỏi mẫu.
- Phụ thuộc: ứng dụng `app`, dbmate ngoài, `pg_dump`.

### Backend Test Suite
- Vị trí: `backend/tests/` (api, unit, integration, security, fixtures, support).
- Trách nhiệm: kiểm thử API với PostgreSQL tạm thời, thay mô hình bằng `ScriptedModel`, Redis giả, lưu trữ giả, thư giả; kiểm cô lập workspace, tổ chức, quyền riêng tư chat; `test_migrations.py` phát lại migration và so với `schema.sql`.
- Phụ thuộc: pytest, pytest-asyncio, fakeredis, `initdb`/`pg_ctl`/`pg_dump`.

## Frontend

### Frontend App Shell
- Vị trí: `frontend/src/app/`, `components/layout/`, `components/shared/`, `config/env.ts`.
- Trách nhiệm: nhóm route `(app)`, `(auth)`, `(public)`; `AppProviders` (QueryClient, theme, tooltip, toaster); `AppShell` có sidebar; cấu hình `next.config.ts` (rewrite `/api/v1`, `compress: false`).
- Phụ thuộc: tất cả feature.

### Frontend Chat Feature
- Vị trí: `frontend/src/features/chat/`.
- Trách nhiệm: `ChatAgent` (kế thừa `HttpAgent`, thao tác send, edit, resume, regenerate, attach), `useConversationChat` (nhánh, live turn, poll, gộp cập nhật theo rAF), sidebar hội thoại, composer, tin nhắn, bước làm việc của agent, thẻ câu hỏi tạm dừng, nguồn web, chuyển nhánh, thư mục, tìm kiếm, chia sẻ, xuất, tệp đính kèm, `pending-message-store`, `sidebar-store`, tiện ích (`history`, `interactions`, `files`, `tool-steps`, `web-sources`...).
- Phụ thuộc: `lib/api`, `@ag-ui/client`, TanStack Query, UI library.

### Frontend Auth Feature
- Vị trí: `frontend/src/features/auth/`. Trách nhiệm: form đăng nhập, đăng ký, quên và đặt lại mật khẩu, xác minh email, `AuthGate`, `useSession`, `safe-next` (chống open redirect), schema Zod. Phụ thuộc: `lib/auth/session`, `lib/api`.

### Frontend Organizations Feature
- Vị trí: `frontend/src/features/organizations/`. Trách nhiệm: tạo tổ chức, thành viên, vai trò, lời mời, cài đặt, hàm kiểm quyền để ẩn hiện UI. Phụ thuộc: `lib/api`, workspaces.

### Frontend Admin Feature
- Vị trí: `frontend/src/features/admin/`. Trách nhiệm: màn hình `/admin/llm` quản lý kết nối, mô hình, phân công. Phụ thuộc: `lib/api`, schema Zod.

### Frontend Shares Feature
- Vị trí: `frontend/src/features/shares/`. Trách nhiệm: xem bản chụp chia sẻ theo token, chọn nhánh, tiếp tục thành bản sao. Phụ thuộc: `lib/api`, chat components.

### Frontend Workspaces Feature
- Vị trí: `frontend/src/features/workspaces/` và `frontend/src/stores/workspace-store.ts`. Trách nhiệm: danh sách và chọn workspace, lưu id đã chọn bằng Zustand persist, `pick-workspace`. Phụ thuộc: `lib/api`.

### Frontend UI Library
- Vị trí: `frontend/src/components/ui/` (shadcn/ui), `components/ai-elements/` (AI Elements), `components.json`, `frontend/src/hooks/`, `lib/utils.ts`.
- Trách nhiệm: thành phần giao diện dùng chung (mã vendor sinh bằng CLI shadcn), hook tiện ích, `cn()`. Phụ thuộc: `@base-ui/react`, `radix-ui`, Tailwind, lucide.

### Frontend API Layer
- Vị trí: `frontend/src/lib/api/` (client, api-error, pages), `lib/auth/session.ts`, `lib/storage/upload.ts`, `frontend/src/generated/api/`.
- Trách nhiệm: `apiClient`, `authorizedFetch` (gắn Bearer, làm mới một lần khi 401, chia sẻ một lần refresh cho nhiều 401), `ApiError`, phân trang, tải lên URL ký sẵn, kiểu OpenAPI sinh tự động. Phụ thuộc: backend `/api/v1`.

## Hạ tầng và tài liệu

### Database Migrations
- Vị trí: `db/migrations/`, `db/schema/schema.sql`. Trách nhiệm: SQL thuần chạy bằng dbmate; nguồn sự thật của schema. Phụ thuộc: PostgreSQL.

### Local Dev Services
- Vị trí: `compose.yaml`, `deploy/searxng/settings.yml`. Trách nhiệm: PostgreSQL, Redis, RustFS, Mailpit, Gotenberg, SearXNG; profile tuỳ chọn `observability` (LGTM) và `crawl4ai`. Chỉ dành cho phát triển cục bộ.

### Grafana Dashboards
- Vị trí: `deploy/grafana/` (provider.yaml, 7 dashboard JSON, backend.env.example, README). Trách nhiệm: dashboard "Agent Backend · Operations" cho dịch vụ, API, AI, dữ liệu, sự cố, telemetry; backend chạy với `opentelemetry-instrument` xuất OTLP.

### Project Documentation
- Vị trí: `README.md`, `AGENTS.md`, `backend/AGENTS.md`, `frontend/AGENTS.md`, `docs/`. Trách nhiệm: quy chuẩn làm việc, thiết kế kiến trúc (HLD, LLD), nhật ký quyết định QD, rủi ro RR, kế hoạch sprint S0 đến S20, nghiên cứu cơ sở dữ liệu, thí nghiệm checkpoint LangGraph.
