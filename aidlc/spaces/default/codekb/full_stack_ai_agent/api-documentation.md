# API Documentation

Nguồn: các `router.py` trong `backend/src/app/modules/`, `main.py`, `common/dependencies/`. Hợp đồng đầy đủ do FastAPI sinh: `uv run openapi` (xuất ra `frontend/src/generated/api/openapi.json`). Tổng cộng 13 router, 70 endpoint dưới `/api/v1`, cộng `GET /health`.

## Quy ước chung

- Tiền tố `/api/v1` đặt một lần trong `main.py`. Hồ sơ phân trang dùng `page_params` (tối đa 100 mục mỗi trang).
- **Xác thực**: header `Authorization: Bearer <access JWT>` (HTTPBearer). `CurrentUser` bắt buộc, `OptionalUser` cho liên kết chia sẻ, `SuperUser` cho `/admin/llm`. Phiên bị thu hồi (family hoặc người dùng bị khoá) trả 401 `session_revoked`.
- **Workspace**: các route có `{workspace_id}` đi qua `CurrentWorkspace`, kiểm tra thành viên ở mỗi request; route theo `{conversation_id}` suy workspace từ tài nguyên.
- **Lỗi**: `{"error": {"code", "message"?, "details"?, "request_id"}}`; 422 `validation_error`, 409 `data_conflict` cho vi phạm ràng buộc DB, 500 `internal_error`. Mã nghiệp vụ như `authentication_required`, `superuser_required`, `rate_limited` (kèm `Retry-After`), `server_busy` (503), `model_not_configured` (503), `assistant_active` (409), `not_waiting`, `graph_version_changed`, `checkpoint_missing`, `turn_not_found`.
- **Giới hạn tốc độ** (Redis, rơi về bộ nhớ khi Redis hỏng): nhóm `auth` theo IP (`AUTH_RATE_LIMIT`), nhóm `session` 300/phút/IP, `shares` 300/phút/IP, `share-copy`, `invitations`, xuất hội thoại theo người dùng mỗi giờ.
- **Header**: `X-Request-Id` được đọc hoặc sinh và trả về; CORS cho `ALLOWED_ORIGINS` có `allow_credentials`.
- **Phiên cookie**: `refresh_token` và `remember_login`, HttpOnly, SameSite=Strict, đường dẫn `/api/v1/auth`, `Secure` theo `COOKIE_SECURE`; `refresh` và `session` từ chối origin lạ (403 `untrusted_origin`).

## Auth (`/auth`)

| Method | Path | Ghi chú |
|---|---|---|
| POST | `/auth/register` | 201; chỉ khi `REGISTRATION_ENABLED`; gửi thư xác minh nền |
| POST | `/auth/login` | trả token và đặt cookie refresh; `remember` quyết định cookie bền hay phiên |
| POST | `/auth/refresh` | xoay refresh token (cần cookie, kiểm tra origin) |
| POST | `/auth/session` | refresh + hồ sơ + workspace trong một vòng, dùng khi tải trang |
| POST | `/auth/logout`, `/auth/logout-all` | 204, xoá cookie, thu hồi family hoặc tất cả |
| POST | `/auth/email-verification/request`, `/confirm` | 202 và 204; trả lời như nhau dù email có tồn tại |
| POST | `/auth/password-reset/request`, `/confirm` | tương tự |

## Users, Workspaces, Organizations

| Method | Path | Ghi chú |
|---|---|---|
| GET | `/users/me` | hồ sơ, có `is_superuser` |
| GET | `/workspaces`, `/workspaces/{workspace_id}` | danh sách và chi tiết workspace của người dùng |
| POST | `/organizations` | 201, tạo tổ chức (trigger tạo workspace và vai trò mặc định) |
| GET, PATCH | `/organizations/{organization_id}` | xem và sửa |

## Authorization và Members

| Method | Path | Ghi chú |
|---|---|---|
| GET | `/permissions` | danh mục quyền |
| GET, POST | `/organizations/{organization_id}/roles` | danh sách và tạo vai trò |
| PATCH, DELETE | `/organizations/{organization_id}/roles/{role_id}` | sửa, xoá |
| GET | `/organizations/{organization_id}/members` | thành viên |
| PATCH, DELETE | `/organizations/{organization_id}/members/{member_id}` | đổi vai trò, gỡ |
| POST | `/organizations/{organization_id}/leave` | rời tổ chức |
| GET, POST | `/organizations/{organization_id}/invitations` | danh sách và mời |
| DELETE | `/organizations/{organization_id}/invitations/{invitation_id}` | thu hồi lời mời |
| POST | `/invitations/preview`, `/invitations/accept`, `/invitations/register` | dùng token lời mời, giới hạn tốc độ riêng |

## Conversations và Folders

| Method | Path | Ghi chú |
|---|---|---|
| POST, GET | `/workspaces/{workspace_id}/conversations` | tạo (201); liệt kê có lọc `archived`, `folder_id`, `unfiled`, `pinned`, `sort` |
| GET | `/workspaces/{workspace_id}/conversations/search?q=` | tìm theo tiêu đề và nội dung turn, không dấu, từ 2 đến 200 ký tự |
| GET | `/workspaces/{workspace_id}/export` | zip JSON + Markdown, streaming, giới hạn theo giờ |
| GET, PATCH, DELETE | `/conversations/{conversation_id}` | xem, đổi tên/ghim/lưu trữ/thư mục, xoá (dừng lượt đang chạy trước) |
| GET | `/conversations/{conversation_id}/turns?from_turn_id=` | lịch sử một nhánh |
| POST, GET | `/workspaces/{workspace_id}/folders` | tạo và liệt kê thư mục |
| PATCH, DELETE | `/folders/{folder_id}` | sửa, xoá |

### Các route phát sự kiện AG-UI (`text/event-stream`)

| Method | Path | Ý nghĩa |
|---|---|---|
| POST | `/conversations/{id}/turns` | gửi câu hỏi (`parent_turn_id`, `turn{id,text,file_ids}`) |
| POST | `/conversations/{id}/turns/{turn_id}/edit` | phiên bản mới của câu hỏi, giữ nhánh cũ |
| POST | `/conversations/{id}/turns/{turn_id}/regenerate` | câu trả lời mới bên cạnh câu cũ |
| POST | `/conversations/{id}/turns/{turn_id}/resume` | trả lời điều agent đang chờ rồi chạy tiếp |
| POST | `/conversations/{id}/connect` | snapshot trạng thái mới nhất, rồi lượt đang chạy; chỉ đọc |
| POST | `/conversations/{id}/turns/{turn_id}/stop` | JSON `StopResponse`; dừng lượt, giữ phần đã có |

Lỗi trước khi lượt bắt đầu là JSON (401, 403, 404, 409, 422, 503); sau khi stream mở, lỗi là sự kiện `RUN_ERROR`. Sự kiện tuỳ biến `chat.turn` gắn luồng giao thức với hàng SQL (`conversationId`, `userTurnId`, `assistantTurnId`, `status`). Header trả về `Cache-Control: no-cache`, `X-Accel-Buffering: no`.

## Files

| Method | Path | Ghi chú |
|---|---|---|
| POST | `/workspaces/{workspace_id}/uploads` | 201; trả `file_id` và URL PUT ký sẵn |
| POST | `/workspaces/{workspace_id}/uploads/{file_id}/complete` | 201; kiểm tra kích thước, loại theo byte đầu, ghi nhận tệp |
| GET | `/conversations/{conversation_id}/files/{file_id}` | liên kết tải ngắn hạn |

## Shares

| Method | Path | Ghi chú |
|---|---|---|
| GET, POST, DELETE | `/conversations/{conversation_id}/share` | xem, xuất bản (bản chụp cả cây), thu hồi |
| GET | `/shares/{token}` | công khai cho ai cũng xem; liên kết tổ chức cần thành viên hoạt động, còn lại 404 |
| GET | `/shares/{token}/files/{file_id}` | liên kết tải tệp của bản chụp |
| POST | `/shares/{token}/copy` | tiếp tục chat thành bản sao riêng, idempotent theo `client_request_id` |

## LLM administration (`/admin/llm`, superuser)

| Method | Path |
|---|---|
| GET | `/admin/llm/providers` |
| GET, POST | `/admin/llm/connections` |
| PATCH, DELETE | `/admin/llm/connections/{connection_id}` |
| GET, POST | `/admin/llm/models` |
| PATCH, DELETE | `/admin/llm/models/{model_id}` |
| POST | `/admin/llm/models/{model_id}/test` |
| GET | `/admin/llm/assignments` |
| PUT | `/admin/llm/assignments/{purpose}` (`chat`, `title`) |

Khoá API không bao giờ được trả về (chỉ `has_api_key`, `api_key_hint`); cài đặt chứa bí mật bị từ chối (`secret_in_settings`).

## Health và CLI

- `GET /health` (không nằm dưới `/api/v1`): `{"status": "ok"}`.
- CLI (`project.scripts`): `db export|generate|checkpoints`, `iam sync-permissions`, `openapi`, `storage setup|cleanup`, `loadtest`, `chat-eval`.

## Giao diện nội bộ đáng chú ý

- `ObjectStorage` (Protocol) trong `common/storage/client.py` tách boto3 khỏi miền.
- `Runner.start(...)`, `Finalizer`, `AgentFactory` trong `ai/runtime/runner.py`: hợp đồng giữa service và runtime.
- `ToolSpec`, `offered`, `usable` trong `ai/tools/registry.py`: quyết định công cụ nào được đưa cho một lượt.
