## Architecture Analysis

### System Overview

Hai ứng dụng trong một repo: `backend/` (FastAPI, Python 3.14, gói `app` dưới `backend/src/app/`) và `frontend/` (Next.js 16, TypeScript). Trình duyệt gọi `/api/v1` cùng origin; Next `rewrites` chuyển tiếp tới FastAPI (`frontend/next.config.ts`). PostgreSQL là nguồn dữ liệu và nơi lưu checkpoint LangGraph; Redis giữ trạng thái lượt chạy trực tiếp; object storage S3 giữ tệp (`compose.yaml`).

### Architectural Style

Modular Monolith ở backend (12 module dưới `backend/src/app/modules/`, lắp ở `backend/src/app/main.py:92-106`), Feature-Based ở frontend (6 feature dưới `frontend/src/features/`). Tầng chuẩn mỗi module: router -> service -> repository (`backend/AGENTS.md` mục 5 và 8). Bảng SQL dùng chung qua `app.database.generated_tables`, không có ORM model theo module.

### Component Relationships

#### Đồ thị module backend (import giữa module, có bằng chứng)

Mỗi cạnh là "A import B". Chỉ liệt kê cạnh chéo module; import nội bộ module và import từ `app.common`, `app.config`, `app.database` bị lược.

| Từ | Tới | Bằng chứng (tệp:dòng) | Loại import |
|---|---|---|---|
| `auth` | `users` | `auth/schemas.py:4`, `auth/router.py:11`, `auth/service.py:36-37` | schemas, service |
| `auth` | `workspaces` | `auth/schemas.py:5`, `auth/service.py:38` | schemas, service |
| `authorization` | `workspaces` | `authorization/service.py:17-18` | schemas, service |
| `organizations` | `authorization`, `workspaces` | `organizations/service.py:5,12-13` | service, schemas |
| `folders` | `workspaces` | `folders/service.py:17-18` | schemas, service |
| `conversations` | `authorization`, `folders`, `workspaces` | `conversations/service.py:17,38-40` | service |
| `conversations` | `ai` | `conversations/turns.py:22-29`, `conversations/router.py:16`, `conversations/connect.py:27-28`, `conversations/interactions.py:19`, `conversations/titles.py:16` | runtime, tools, agents, models |
| `conversations` | `llm` | `conversations/turns.py:51-52`, `conversations/titles.py:18` | catalog, crypto |
| `conversations` | `files` | `conversations/turns.py:47-50`, `conversations/export.py:25`, `conversations/schemas.py:16` | generated, model_input, **repository**, service, policy |
| `files` | `conversations` | `files/service.py:29` (dùng ở `:184`) | service |
| `files` | `authorization`, `workspaces` | `files/service.py:28,47` | service, schemas |
| `members` | `ai`, `auth`, `authorization`, `conversations`, `workspaces` | `members/service.py:22-27,41-42`, `members/router.py:12-13`, `members/schemas.py:9` | service, **repository** (auth, authorization), `conversations.turns` |
| `shares` | `authorization`, `conversations`, `files`, `workspaces` | `shares/service.py:22-28`, `shares/copies.py:24-35`, `shares/router.py:9` | service, tree, **repository**, policy, schemas |
| `ai` | `llm` | `ai/agents/__init__.py:12`, `ai/runtime/runner.py:48`, `ai/models/__init__.py:17-18` và các tệp khác | catalog |
| `app.common.dependencies` | `auth` | `common/dependencies/auth.py:12` | **repository** |
| `app.common.dependencies` | `workspaces` | `common/dependencies/organization.py:8-9`, `common/dependencies/workspace.py:8-9` | schemas, service |
| `app.main`, `app.tools` | mọi module | `main.py:14-30`, `tools/iam.py:14`, `tools/storage.py:87-88` | router, service (lazy) |

`users`, `workspaces`, `llm` không import module nào khác (ngoài `common`/`config`/`database`).

Sơ đồ (cạnh mũi tên = "import"; nét đứt = import dẫn tới chu trình):

```mermaid
flowchart LR
  members --> auth
  members --> authorization
  members --> conversations
  members --> ai
  shares --> conversations
  shares --> files
  shares --> authorization
  conversations --> files
  files -.chu trình.-> conversations
  conversations --> ai
  conversations --> llm
  conversations --> folders
  conversations --> authorization
  ai --> llm
  auth --> users
  auth --> workspaces
  authorization --> workspaces
  organizations --> authorization
  folders --> workspaces
  common_dependencies --> auth
  common_dependencies --> workspaces
```

Văn bản thay thế: `members` và `shares` ở trên cùng, phụ thuộc vào `conversations`; `conversations` phụ thuộc `files`, `ai`, `llm`, `folders`, `authorization`; `files` phụ thuộc ngược lại `conversations` (chu trình); `ai` chỉ phụ thuộc `llm`; `auth` phụ thuộc `users`, `workspaces`; `app.common.dependencies` phụ thuộc `auth` và `workspaces`.

#### Chu trình đã xác minh

1. **`conversations` <-> `files`** (duy nhất ở mức module trong `modules/*`):
   - `conversations/turns.py:50` import `files.service.FileService, file_part`; dùng `FileService(...).attachable` ở `turns.py:397`.
   - `files/service.py:29` import `conversations.service.ConversationService`; dùng `require_owned` ở `files/service.py:184` (hàm `download`).
   - Không có chu trình ở mức tệp: `files/*.py` (ngoài `service.py`) không import `conversations`, và `conversations/service.py` chỉ chạm `files` qua `export.py:25` (`files.repository`), mà `files/repository.py` là lá. `files/policy.py` cũng là lá (`conversations/schemas.py:16`, `shares/service.py:26` import nó).
2. **`app.common.dependencies` <-> `auth` và `workspaces`** (chu trình giữa lớp chung và module): `auth/router.py:3-5` import `common.dependencies.auth`, và `common/dependencies/auth.py:12` import `auth.repository`; `workspaces/router.py:5-6` import `common.dependencies.workspace`, và `common/dependencies/workspace.py:8-9` import `workspaces.service`. Trái `backend/AGENTS.md:1087` ("common ... Không import module feature").

Không còn chu trình nào khác giữa các module (đã kiểm tra mọi cạnh trong bảng).

#### Import `repository` của module khác (bằng chứng; tóm tắt ở `code-quality-assessment.md`)

| Tệp:dòng | Repository bị import | Kiểu dùng |
|---|---|---|
| `conversations/export.py:25` (dùng `:80`) | `files.repository.FileRepository` | đọc `links_of` |
| `conversations/turns.py:49` (dùng `:417`) | `files.repository.FileRepository` | **ghi** `link(...)` |
| `members/service.py:23` (dùng `:187,252`) | `auth.repository.AuthRepository` | đọc `user_by_email`, ghi `mark_email_verified` |
| `members/service.py:25` (dùng `:289`) | `authorization.repository.AuthorizationRepository` | đọc `roles` |
| `shares/service.py:23` (dùng `:68`) | `conversations.repository.TurnRepository` | đọc `tree` |
| `shares/service.py:27` (dùng `:157,205`) | `files.repository.FileRepository` | đọc `by_ids`, `links_of` |
| `shares/copies.py:25-28` (dùng `:81,140`) | `conversations.repository.ConversationRepository`, `TurnRepository` | **ghi** `create`, `insert` |
| `shares/copies.py:30` (dùng `:93,141`) | `files.repository.FileRepository` | **ghi** `add` |
| `shares/copies.py:34` (dùng `:208`) | `workspaces.repository.WorkspaceRepository` | đọc |
| `common/dependencies/auth.py:12` | `auth.repository.AuthRepository` | đọc |

#### Hợp đồng công khai của module

Cả 12 `backend/src/app/modules/*/__init__.py` đều rỗng (0 byte). Không module nào export hợp đồng; các module khác import trực tiếp `service`, `schemas`, `policy`, `repository`, `tree`, `turns` của nhau. Chỉ `ai/agents`, `ai/models`, `ai/skills`, `ai/tools` có `__init__.py` có nội dung (999, 2460, 4773, 1792 byte), và `conversations/turns.py:22-29` vẫn import cả tệp con như `ai.runtime.runner`, `ai.tools.registry`.

#### Đồ thị feature frontend

Cạnh chéo feature (đã xác minh bằng grep `@/features/` trong `frontend/src/features` và `frontend/src/app`): `admin -> auth`; `auth -> workspaces` (chỉ kiểu, `features/auth/server.ts:7`); `chat -> workspaces` (5 tệp component); `organizations -> auth, workspaces`; `shares -> auth, chat, workspaces`. `workspaces` không import feature nào. Không có chu trình giữa feature. `components/`, `lib/`, `hooks/`, `stores/`, `config/` không import `features/` (đúng quy tắc `frontend/AGENTS.md:452-476`).

Import bỏ qua `index.ts` của feature (7 dòng, chưa có kiểm tra tự động):

| Tệp:dòng | Import |
|---|---|
| `frontend/src/app/(app)/layout.tsx:7` | `@/features/auth/server` |
| `frontend/src/app/(app)/layout.tsx:8` | `@/features/auth/utils/session-key` |
| `frontend/src/app/(app)/layout.tsx:12` | `@/features/workspaces/utils/workspace-keys` |
| `frontend/src/app/(app)/c/[conversationId]/page.tsx:5` | `@/features/chat/utils/chat-keys` |
| `frontend/src/app/(public)/s/[token]/page.tsx:6` | `@/features/shares/api/shares-api` |
| `frontend/src/app/(public)/s/[token]/page.tsx:7` | `@/features/shares/utils/share-key` |
| `frontend/src/features/auth/server.ts:7` | `@/features/workspaces/types/workspace.types` |

(`@/features/auth/server` có lý do rõ: tệp có `import "server-only"` nên không thể nằm trong barrel `index.ts` dùng cho client. `features/workspaces/index.ts` đã export `workspaceKeys`, nên `layout.tsx:12` có thể dùng barrel; `chatKeys`, `sessionKey`, `shareKey` và `getSharedConversation` chưa được export từ `index.ts` tương ứng.)

### Data Flow

Request -> router (`Depends`: xác thực cookie hoặc Bearer, CSRF, workspace) -> service (kiểm quyền, giao dịch) -> repository (SQLAlchemy Core trên `generated_tables`) -> PostgreSQL. Lượt chat: `conversations/turns.py` tạo hàng lượt, gọi `ai.runtime.runner.Runner`, ghi kết quả, tệp sinh ra qua `files.generated.save_generated`. Frontend đọc dữ liệu qua client Orval (`frontend/src/generated/api`) và TanStack Query.

### Key Design Decisions

- Phiên bằng cookie HttpOnly do backend giữ, không BFF (`aidlc/spaces/default/memory/project.md`, mục Decided).
- Bảng SQL là nguồn sự thật: `db/migrations` (dbmate) -> `db/schema/schema.sql` -> `database/generated_tables.py` (`backend/AGENTS.md` mục 9).
- Quy tắc ranh giới đã viết thành văn bản (`backend/AGENTS.md:377-388`) nhưng chưa có công cụ ép buộc.

### Improvement Opportunities

- Bỏ chu trình `conversations` <-> `files` (ví dụ `files.download` không gọi `ConversationService`, hoặc `conversations` gọi `files` qua một cổng một chiều).
- Thay 10 câu import repository chéo module (6 tệp) bằng service công khai; xử lý riêng `shares/copies.py` vì nó ghi dữ liệu của `conversations` và `files`.
- Quyết định chỗ đặt `Principal` để `common.dependencies` không import `auth.repository`.
- Thêm kiểm tra tự động: import-linter (backend) và `no-restricted-imports` (frontend); xem `code-quality-assessment.md`.

## Interaction Diagrams

### Gửi một lượt chat có tệp đính kèm (nơi chu trình xuất hiện)

```mermaid
sequenceDiagram
  participant R as conversations.router
  participant T as conversations.turns.TurnService
  participant FS as files.service.FileService
  participant CS as conversations.service.ConversationService
  participant FR as files.repository.FileRepository
  participant A as ai.runtime.Runner
  R->>T: send(turn, file_ids)
  T->>FS: attachable(user, workspace, ids)
  T->>FR: link(turn_id, file_ids)
  T->>A: chạy agent trên nhánh
  Note over FS,CS: files.service.download gọi ConversationService.require_owned (files/service.py:184), tạo cạnh ngược files -> conversations
```

Văn bản thay thế: router gọi `TurnService`; `TurnService` hỏi `FileService.attachable`, rồi ghi liên kết bằng `FileRepository.link` (import repository chéo module), rồi chạy `Runner`. Cạnh ngược nằm ở `FileService.download`, gọi `ConversationService.require_owned`.

### Sao chép một cuộc chia sẻ (`shares/copies.py`)

```mermaid
sequenceDiagram
  participant R as shares.router
  participant C as shares.copies
  participant CR as conversations.repository
  participant FR as files.repository
  participant WS as workspaces.service
  R->>C: copy(token, workspace)
  C->>WS: kiểm tra workspace đích
  C->>CR: ConversationRepository.create, TurnRepository.insert
  C->>FR: FileRepository.add (tệp mới)
```

Văn bản thay thế: `shares.copies` ghi trực tiếp vào repository của `conversations` và `files`, không đi qua service của hai module đó.
