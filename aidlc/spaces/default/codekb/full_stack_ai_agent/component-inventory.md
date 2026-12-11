# Component Inventory

Mỗi mục là một thành phần; tiêu đề `###` được `reverse-engineering-timestamp.md` tham chiếu nguyên văn. "Phụ thuộc" là import chéo thành phần (chi tiết và bằng chứng ở `architecture.md`).

## Backend: module nghiệp vụ

### module-auth
Đăng ký, đăng nhập, phiên, đặt lại mật khẩu, xác minh email. Phụ thuộc: `users`, `workspaces`, `common.dependencies`.

### module-users
Hồ sơ người dùng hiện tại. Phụ thuộc: không.

### module-workspaces
Workspace cá nhân và tổ chức, `WorkspaceContext`, `organization_of`. Phụ thuộc: không.

### module-organizations
Tạo và sửa tổ chức. Phụ thuộc: `authorization`, `workspaces`.

### module-members
Thành viên, lời mời, vai trò gán. Phụ thuộc: `ai`, `auth` (cả repository), `authorization` (cả repository), `conversations.turns`, `workspaces`.

### module-authorization
Catalog quyền, vai trò, `AuthorizationService.require`. Phụ thuộc: `workspaces`.

### module-conversations
Cuộc trò chuyện, lượt hỏi/đáp, nhánh, tìm kiếm, xuất, nối lại, đặt tên. Phụ thuộc: `ai`, `llm`, `files` (chu trình), `folders`, `authorization`, `workspaces`.

### module-folders
Thư mục chứa cuộc trò chuyện. Phụ thuộc: `workspaces`.

### module-files
Tải lên, tải xuống, đưa tệp vào model, tệp do agent sinh, dọn tệp. Phụ thuộc: `conversations` (chu trình, `files/service.py:29`), `authorization`, `workspaces`.

### module-shares
Chia sẻ snapshot, liên kết, sao chép thành cuộc trò chuyện mới. Phụ thuộc: `authorization`, `conversations` (cả repository), `files` (cả repository), `workspaces` (cả repository).

### module-llm
Catalog mô hình, kết nối nhà cung cấp, mã hóa khóa. Phụ thuộc: không.

### module-ai
Agent LangGraph, runtime AG-UI, công cụ, kỹ năng, checkpoint, quan sát. Phụ thuộc: `llm`.

## Backend: nền tảng

### backend-common
`app/common`: dependencies (auth, csrf, organization, workspace, rate_limit, storage), exceptions, schemas, storage S3, redis, email, documents, openapi, logging. Phụ thuộc: `auth.repository` (`dependencies/auth.py:12`), `workspaces` (`dependencies/organization.py`, `workspace.py`).

### backend-config-database
`app/config` (settings, security) và `app/database` (session, `generated_tables.py`). Phụ thuộc: không.

### backend-entrypoint
`app/main.py`: lắp 13 router, AG-UI, vòng đời. Phụ thuộc: mọi module.

### backend-tools
`app/tools`: CLI `db`, `iam`, `openapi`, `storage`, `loadtest`, `chat-eval`. Phụ thuộc: `authorization`, `files`, `shares` (import trì hoãn ở `tools/iam.py:14`, `tools/storage.py:87-88`).

## Frontend

### frontend-app-routes
`frontend/src/app` (route group `(app)`, `(auth)`, `(public)`), `providers.tsx`, `proxy.ts`. Phụ thuộc: mọi feature, 7 import sâu (xem `architecture.md`).

### feature-admin
Màn quản trị LLM. Phụ thuộc: `auth`.

### feature-auth
Form đăng nhập, phiên, `server.ts` đọc phiên ở server. Phụ thuộc: `workspaces` (chỉ kiểu).

### feature-chat
Hội thoại, sidebar, tin nhắn, tải tệp, công cụ, client AG-UI, store. Phụ thuộc: `workspaces`.

### feature-organizations
Tổ chức, lời mời. Phụ thuộc: `auth`, `workspaces`.

### feature-shares
Trang chia sẻ chỉ đọc, "Hỏi tiếp". Phụ thuộc: `auth`, `chat`, `workspaces`.

### feature-workspaces
Chọn workspace hiện tại. Phụ thuộc: không.

### frontend-shared
`components/{ui,ai-elements,layout,shared}`, `lib`, `hooks`, `stores`, `config`. Không import `features/`.

### frontend-generated-client
`src/generated/api`: client và schema Zod do Orval sinh. Không sửa tay.

## Kiểm thử và hạ tầng

### backend-tests
`backend/tests/{api,unit,security,integration,fixtures,support}`: 65 tệp `.py`, 51 tệp `test_*.py`.

### frontend-tests
32 tệp `*.test.{ts,tsx}` (vitest) và `frontend/e2e/*.spec.ts` (Playwright, backend giả).

### db-schema-migrations
`db/migrations/*.sql` (4 tệp), `db/schema/schema.sql`.

### deploy-ci-docs
`compose.yaml`, `deploy/`, `.github/workflows/ci.yml`, `.gitlab-ci.yml`, `docs/`.
