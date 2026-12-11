# API Documentation

## API ngoài (REST `/api/v1`)

Lắp ở `backend/src/app/main.py:92-106` (`api_router = APIRouter(prefix="/api/v1")`). Xác thực: cookie HttpOnly `access_token` hoặc `Authorization: Bearer` (`common/dependencies/auth.py`), CSRF kiểm `Origin` cho cookie (`common/dependencies/csrf.py`), giới hạn tốc độ qua `common/dependencies/rate_limit.py`. Tài liệu OpenAPI được in bởi `app.tools.openapi` và là nguồn của client Orval ở frontend.

| Router (tệp) | Tiền tố / tag | Số endpoint | Ví dụ |
|---|---|---|---|
| `auth/router.py` | `/auth` | 10 | `POST /login`, `/refresh`, `/session`, `/logout` |
| `users/router.py` | `/users` | 1 | `GET /me` |
| `workspaces/router.py` | `/workspaces` | 2 | `GET ""`, `GET /{workspace_id}` |
| `authorization/router.py` | (Roles) | 5 | `/permissions`, `/organizations/{id}/roles` |
| `conversations/router.py` | (Conversations) | 14 | `/conversations`, `/conversations/{id}/turns`, các POST lượt chạy, dừng, tiếp tục |
| `folders/router.py` | (Folders) | 4 | `/workspaces/{id}/folders`, `/folders/{id}` |
| `organizations/router.py` | `/organizations` | 3 | `POST`, `GET/PATCH /{id}` |
| `members/router.py` | `/organizations/{id}` | 7 + 3 (`invitations_router`) | `/members`, `/leave`, `/invitations`, `/preview`, `/accept` |
| `files/router.py` | (Files) | 3 | tạo upload, hoàn tất, tải về |
| `shares/router.py` | (Shares) | 3 + 3 (`links_router`) | `/conversations/{id}/share`; xem, tải tệp, sao chép theo token |
| `llm/router.py` | `/admin/llm` | 12 | `/providers`, `/connections`, `/models`, `/assignments` |

Tổng khoảng 70 endpoint. Router chỉ gọi service; không router nào gọi repository trực tiếp (kiểm tra bằng import: `router.py` chỉ import `service`, `schemas`, `common.dependencies`, `ai.dependencies`, `files.schemas`). Router chéo module: `conversations/router.py:16` và `members/router.py:12` import `ai.dependencies.RunnerDep`; `shares/router.py:9` import `files.schemas.DownloadResponse`.

## Hợp đồng nội bộ giữa module (hiện trạng)

Không có hợp đồng công khai khai báo (mọi `__init__.py` rỗng). Các điểm vào nội bộ mà module khác đang dùng:

| Module sở hữu | Ký hiệu bị dùng bởi module khác | Người dùng |
|---|---|---|
| `conversations` | `ConversationService.require_owned/owned` | `files/service.py:184`, `conversations/turns.py:258,268,360`, `shares/service.py:24,49,64,111` |
| `conversations` | `TurnService` | `members/service.py:27,268` |
| `conversations` | `TurnRepository`, `ConversationRepository`, `TurnTree` | `shares/service.py:23,25`, `shares/copies.py:25-28` |
| `files` | `FileService.attachable`, `file_part`, `FileRepository`, `resolve_files`, `save_generated`, `policy.*` | `conversations/turns.py:47-50`, `export.py:25`, `schemas.py:16`, `shares/*` |
| `authorization` | `AuthorizationService.require`, `AuthorizationRepository.roles` | 15 chỗ khởi tạo `AuthorizationService(`, `members/service.py:25` |
| `workspaces` | `WorkspaceService`, `WorkspaceContext`, `organization_of`, `WorkspaceRepository` | nhiều module, `shares/copies.py:34` |
| `auth` | `AuthService.create_account`, `AuthRepository`, schemas `EmailInput`, `TokenInput` | `members/service.py:23-24`, `members/schemas.py:9`, `common/dependencies/auth.py:12` |
| `llm` | `catalog.ModelCatalog/ModelChain`, `crypto.EncryptionUnavailable` | `conversations/turns.py:51-52`, `ai/*` |

## API frontend (client sinh tự động)

`frontend/src/generated/api/hooks/<tag>/*.ts` và `frontend/src/generated/api/model` do Orval sinh từ `openapi.json` (`frontend/orval.config.ts`, `frontend/orval/drop-streams.mjs`); mỗi feature bọc lại ở `features/<f>/api/*.ts`. Một `mutator` duy nhất ở `frontend/src/lib/api/orval-fetch.ts`. Job `contract` của CI kiểm tra client commit đúng với backend.

## Rewrites và backend giả

Trình duyệt gọi `/api/v1/*` trên origin của Next, `rewrites` chuyển tới `BACKEND_URL` (`frontend/next.config.ts`). E2E dùng backend giả `frontend/e2e/mock-backend.mjs`, không phải FastAPI thật.
