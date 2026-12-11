# Đặc tả chức năng: gỡ vòng phụ thuộc và thêm kiểm tra ranh giới

Tài liệu này là nguồn sự thật cho các luồng xử lý và trạng thái sau refactor. `entities.md` là nguồn sự thật cho dữ liệu, `rules.md` cho quy tắc. Không có `stories.md` và không có `unit-of-work-story-map.md` (scope refactor bỏ qua các stage đó), nên các yêu cầu `FR` của `requirements.md` là đầu vào truy vết; bộ tri thức code (`architecture.md`, `code-structure.md`) là thiết kế miền hiện hữu.

## 1. Phạm vi và nguyên tắc

- Không đổi hành vi người dùng thấy, không đổi API, không đổi lược đồ cơ sở dữ liệu (NFR1, NFR2).
- Mỗi lời gọi chéo module đi qua service công khai của module sở hữu dữ liệu (BR2.2); service dùng phiên và giao dịch của nơi gọi (BR2.3).
- Hai kiểm tra tự động bảo vệ kết quả: `uv run lint-imports` (backend) và `pnpm lint` (frontend), chạy trong cả hai pipeline CI.

## 2. Đồ thị module sau refactor

Cạnh `A --> B` nghĩa là A import B (A ở lớp trên B). Cạnh `files --> conversations` đã bị bỏ, đây là cạnh duy nhất tạo chu trình.

```mermaid
flowchart TD
  members --> conversations
  members --> ai
  members --> auth
  members --> authorization
  shares --> conversations
  shares --> files
  shares --> authorization
  conversations --> ai
  conversations --> files
  conversations --> folders
  conversations --> llm
  conversations --> authorization
  ai --> llm
  files --> authorization
  files --> workspaces
  folders --> workspaces
  organizations --> authorization
  organizations --> workspaces
  auth --> users
  auth --> workspaces
  authorization --> workspaces
```

Văn bản thay thế: thứ tự lớp từ trên xuống dưới là `members`, `shares`, `conversations`, `ai`, `files`, `folders`, `organizations`, `auth`, `authorization`, `llm`, `users`, `workspaces`. `members` phụ thuộc `conversations`, `ai`, `auth`, `authorization`; `shares` phụ thuộc `conversations`, `files`, `authorization`; `conversations` phụ thuộc `ai`, `files`, `folders`, `llm`, `authorization`; `ai` phụ thuộc `llm`; `files`, `folders`, `organizations` và `authorization` phụ thuộc `workspaces` (và `files`, `organizations` thêm `authorization`); `auth` phụ thuộc `users` và `workspaces`. Mọi phụ thuộc còn lại tới `workspaces` (ở đáy) từ các module khác không vẽ lại để sơ đồ gọn; đồ thị đầy đủ nằm trong `architecture.md` và được kiểm lại bằng công cụ ở Code Generation (BR4.8).

## 3. Ánh xạ 10 import repository sang thao tác công khai

| # | Tệp:dòng hiện tại | Repository đang import | Thay bằng | Loại |
|---|---|---|---|---|
| 1 | `conversations/export.py:25` | `files.repository.FileRepository` (`links_of`) | F2 `FileService.links_of` | đọc |
| 2 | `conversations/turns.py:49` | `files.repository.FileRepository` (`link`) | F1 `FileService.link_to_turn` | ghi |
| 3 | `members/service.py:23` | `auth.repository.AuthRepository` (`user_by_email`, `mark_email_verified`) | A1 `account_exists`, A2 `mark_email_verified` | đọc, ghi |
| 4 | `members/service.py:25` | `authorization.repository.AuthorizationRepository` (`roles`) | Z1 `permissions_of_roles` | đọc |
| 5 | `shares/service.py:23` | `conversations.repository.TurnRepository` (`tree`) | C1 `ConversationService.turn_tree` | đọc |
| 6 | `shares/service.py:27` | `files.repository.FileRepository` (`by_ids`, `links_of`) | F3 `private_by_ids`, F2 `links_of` | đọc |
| 7 | `shares/copies.py:25-28` | `ConversationRepository` (`create`, `update`), `TurnRepository` (`insert`, `set_status`) | C2 `create_copy_target`, C3 `write_copied_tree` | ghi |
| 8 | `shares/copies.py:30` | `files.repository.FileRepository` (`add`, `link`) | F4 `add_copy_of(CopySource, ...)`; liên kết nằm trong C3 (qua F1) | ghi |
| 9 | `shares/copies.py:34` | `workspaces.repository.WorkspaceRepository` | WS1 `personal_workspace_id`, WS2 `organization_workspace_id` | đọc |
| 10 | `common/dependencies/auth.py:12` | `auth.repository.AuthRepository` (`user_by_id`, `session_is_alive`) | A3 `AuthService.session_principal` | đọc |

## 4. Luồng xử lý

### W1. Tải tệp của hội thoại (FR1.1, FR1.2, FR1.4; BR1.2 đến BR1.5)

1. Router `files_router` trong `conversations` (tag `Files`, hàm `download_file`) nhận `GET /conversations/{conversation_id}/files/{file_id}` cùng người dùng và phiên.
2. Gọi `ConversationService.require_owned(user, conversation_id)`. Nếu người dùng không sở hữu, trả 404 `conversation_not_found`; kết thúc, không đụng tới tệp.
3. Gọi F5 `FileService(session, storage).conversation_file_link(conversation_id, file_id)`.
4. F5 tìm tệp theo hội thoại (`in_conversation`). Không có hoặc đã xóa thì 404 `file_not_found`.
5. F5 tạo yêu cầu tải từ kho lưu trữ (`inline` khi là ảnh). Lỗi kho lưu trữ thì 503 `storage_unavailable`.
6. Trả `DownloadResponse` gồm `url` và `expires_at` (hết hạn theo `expires_in` của yêu cầu).

Sau thay đổi, `files/router.py` không còn endpoint này, và `main.py` lắp thêm router mới của `conversations`.

### W2. Gửi lượt chat có tệp đính kèm (FR2.2; BR2.2, BR2.3)

1. `TurnService` kiểm tra lượt chưa tồn tại và hội thoại đang rảnh, lấy lịch sử nhánh.
2. Nếu có `file_ids`: gọi `FileService.attachable(user, workspace, ids)` (đã có, không đổi).
3. Chèn lượt người dùng ở trạng thái `pending` nếu có tệp, `completed` nếu không.
4. Nếu có tệp: gọi F1 `FileService.link_to_turn(turn_id, file_ids)` rồi đặt trạng thái `completed` (thay cho `FileRepository.link`).
5. Khởi chạy agent như cũ.

### W3. Xuất hội thoại (FR2.2)

1. `export_zip` mở một phiên cho mỗi hội thoại.
2. Đọc cây lượt bằng `TurnRepository` (cùng module `conversations`, không đổi).
3. Đọc tệp đính kèm bằng F2 `FileService(session).links_of(conversation_id)` (thay cho `FileRepository.links_of`).
4. Ghi `conversation.json` và `conversation.md` như cũ.

### W4. Xuất bản chia sẻ (FR2.2)

1. `ShareService.publish` lấy hội thoại do người dùng sở hữu và kiểm quyền chia sẻ như cũ.
2. Đọc cây lượt bằng C1 `ConversationService.turn_tree(conversation_id)` (thay cho `TurnRepository.tree`). Không có lượt thì 409 `nothing_to_share`; có lượt chưa kết thúc thì 409 `conversation_busy`.
3. Sao nội dung vào snapshot với id mới; đọc liên kết tệp bằng F2 `links_of` (thay cho `FileRepository.links_of`); ghi các bản ghi của `shares` (do `ShareRepository` đảm nhiệm, không đổi).

### W5. Liên kết tải tệp của một chia sẻ (FR2.2)

1. `ShareService.file_link` đọc chia sẻ và kiểm tra khả năng đọc tệp như cũ (404 `file_not_found` khi không đọc được).
2. Lấy dòng tệp bằng F3 `FileService.private_by_ids([file_id])` (thay cho `FileRepository.by_ids`).
3. Tạo yêu cầu tải từ kho lưu trữ như cũ.

### W6. Sao chép chia sẻ thành hội thoại của người đọc (FR2.2, FR2.3; BR2.5 đến BR2.8)

Thứ tự bắt buộc, trong một giao dịch `_prepare`:

1. `ShareService.readable` xác định chia sẻ; nếu đã có job cho cùng `client_request_id` thì dùng lại (không đổi).
2. Chọn không gian đích (chính sách của shares): chia sẻ công khai gọi WS1 `personal_workspace_id(user_id)`; chia sẻ tổ chức gọi WS2 `organization_workspace_id(user_id, organization_id)`, rỗng thì 404 `share_not_found`.
3. `WorkspaceService.context` rồi `AuthorizationService.require(workspace, "conversation", "create")` (không đổi, vẫn ở shares).
4. Gọi C2 `create_copy_target(workspace_id, owner_user_id, title)` tạo hội thoại đích rỗng.
5. Thêm bản ghi job (`ShareRepository.add_job`) trước mọi dữ liệu (guard_copy_scope).
6. Với mỗi tệp trong snapshot (khử trùng theo id): dựng `CopySource` từ dòng snapshot rồi gọi F4 `add_copy_of(source, workspace_id, uploaded_by)` để tạo tệp mới; ghi cặp (tệp cũ, tệp mới) vào bản ghi sao chép (`ShareRepository.add_copy_files`).
7. Dựng danh sách `CopiedTurn` từ snapshot: id mới cho mỗi lượt, id cha mới, vai trò, trạng thái gốc, nội dung đã remap (`remap_bundle`), tệp đính kèm của lượt (id tệp mới). Thứ tự cha trước con.
8. Gọi C3 `write_copied_tree(conversation_id, owner_user_id, turns, current_turn_id)`. Với mỗi lượt: lượt có tệp thì chèn `pending`, liên kết bằng F1, đặt trạng thái gốc; lượt không có tệp thì chèn thẳng với trạng thái gốc. Sau cùng đặt lượt hiện tại của hội thoại.
9. `commit`. Sau đó `_copy_bytes` sao chép byte dưới lease và đánh dấu job (do `ShareRepository` và `ObjectStorage`, không đổi).

Lỗi giữa chừng ở bước 2 đến 8 làm rollback toàn bộ; bước 9 giữ cơ chế lease và hoàn tất như hiện nay.

### W7. Xem trước và chấp nhận lời mời tổ chức (FR2.2; BR2.9, BR2.10)

- Xem trước: `MemberService.preview` đọc lời mời của `members`, rồi dùng A1 `AuthService.account_exists(email)` để biết tài khoản đã tồn tại (thay cho `AuthRepository.user_by_email`).
- Chấp nhận: `MemberService.accept` kiểm tra lời mời, thêm hoặc kích hoạt lại thành viên, gán vai trò, gọi A2 `AuthService.mark_email_verified(user_id)` (không commit), đánh dấu lời mời, rồi `commit` một lần như cũ.
- Kiểm tra quyền của vai trò khi thêm hoặc sửa thành viên: gọi Z1 `AuthorizationService.permissions_of_roles(organization_id, role_ids)` (thay cho `_permissions_of_roles` dùng `AuthorizationRepository.roles`).

### W8. Xác thực một yêu cầu (FR3.1, FR3.2; BR3.1 đến BR3.3)

1. `current_user` đọc token (header Bearer thắng cookie `access_token`); không có token thì 401 `authentication_required`.
2. Nếu token đến từ cookie và phương thức không phải GET, HEAD, OPTIONS: `require_same_origin` (CSRF).
3. Giải mã token ra `user_id` và `family_id`.
4. Gọi A3 `AuthService(session).session_principal(user_id, family_id)`. Rỗng (người dùng không có, không hoạt động, hoặc phiên không còn sống) thì 401 `session_revoked`.
5. Trả `Principal` từ `app/common/principal.py`. `optional_user` giữ cách xử lý cookie hết hạn (coi như chưa đăng nhập).

### W9. Chạy kiểm tra ranh giới (FR4.2, FR5.3; BR4.3, BR5.5)

1. Nhà phát triển hoặc CI chạy `uv run lint-imports` (backend) và `pnpm lint` (frontend).
2. Backend: công cụ đọc contract trong `pyproject.toml` (contract `layers` trên `app.modules.*`; contract cấm import trực tiếp repository, mỗi contract cho một trong 11 module có repository; contract cho `app.common`), áp danh sách ngoại lệ chính thức (BR3.4, BR4.6).
3. Đạt thì thoát 0; vi phạm thì thoát khác 0 và in tên contract cùng chuỗi import (tệp, dòng).
4. Frontend: ESLint áp `no-restricted-imports` cho `src/**` (trừ `src/generated`); đường dẫn sâu ngoài `index.ts` (trừ `@/features/auth/server`) báo lỗi nêu tệp và dòng.
5. Cả hai pipeline CI làm job đỏ khi có lỗi (BR4.5, BR5.6).

## 5. Máy trạng thái của lượt khi sao chép (BR2.6)

```mermaid
stateDiagram-v2
  [*] --> Inserted: lượt không có tệp, chèn với trạng thái gốc
  [*] --> Pending: lượt có tệp, chèn pending
  Pending --> Linked: FileService.link_to_turn
  Linked --> Inserted: đặt trạng thái gốc
  Inserted --> [*]
```

Văn bản thay thế: lượt không có tệp được chèn thẳng với trạng thái gốc; lượt có tệp được chèn `pending`, liên kết tệp, rồi đặt trạng thái gốc. Cơ sở dữ liệu từ chối liên kết tệp vào lượt đã hoàn tất, nên không có đường tắt.

## 6. Biểu đồ thực thể (suy ra từ entities.md)

```mermaid
erDiagram
  MODULE ||--o{ PUBLIC_OPERATION : owns
  MODULE }o--o{ BOUNDARY_CONTRACT : checked_by
  BOUNDARY_CONTRACT ||--o{ BOUNDARY_EXCEPTION : carries
  COPIED_TURN |o--o| COPIED_TURN : parent
  FRONTEND_BOUNDARY_RULE ||--|{ BARREL_EXPORT : requires
```

Văn bản thay thế: một module sở hữu nhiều thao tác công khai; nhiều contract kiểm tra nhiều module; contract có thể mang các ngoại lệ chính thức; mỗi lượt sao chép có tối đa một lượt cha; quy tắc frontend yêu cầu một hoặc nhiều export qua `index.ts`. `Principal` là giá trị độc lập, không có quan hệ.

## 7. Tóm tắt quy tắc (suy ra từ rules.md)

| Nhóm | Quy tắc | Điểm chính |
|---|---|---|
| Tải tệp | BR1.1 đến BR1.5 | `files` không import `conversations`; endpoint ở router `Files` của `conversations`; kiểm quyền rồi mới tải; OpenAPI không đổi |
| Import repository | BR2.1 đến BR2.10 | Thay bằng 14 thao tác công khai; cùng phiên; luồng sao chép giữ thứ tự và luật lượt tạm |
| Principal | BR3.1 đến BR3.4 | Kiểu ở `app/common/principal.py`; dựng qua `AuthService`; ngoại lệ lớp lắp ghép |
| Kiểm tra backend | BR4.1 đến BR4.9 | `layers`, cấm import repository trực tiếp (11 module có repository), contract cho `app.common`, một lệnh, cả hai CI, ngoại lệ chính thức duy nhất |
| Kiểm tra frontend | BR5.1 đến BR5.6 | `no-restricted-imports`; export qua `index.ts`; sửa 6 dòng |
| An toàn refactor | BR6.1 đến BR6.3 | Mốc test cùng môi trường; không làm yếu test |
| Tài liệu | BR7.1 | Cập nhật `AGENTS.md` cho khớp |

## 8. Thứ tự thực hiện đề xuất (để suite xanh sau mỗi bước)

1. Lấy mốc test trước khi đổi mã (BR6.1).
2. Chuyển `Principal` sang `app/common/principal.py`, đổi import ở các tệp trong `modules/` (BR3.1); thêm A3 và đổi `common/dependencies/auth.py` (BR3.2).
3. Thêm F1 đến F4, rồi đổi từng nơi gọi: `conversations/turns.py`, `conversations/export.py`, `shares/service.py`.
4. Thêm WS1, WS2, C1 đến C3, rồi đổi `shares/copies.py`; thêm A1, A2, Z1 và đổi `members/service.py`.
5. Thêm F5 và dời endpoint sang `conversations`; xóa `ConversationService` khỏi `files/service.py` (BR1.1 đến BR1.5); chạy `pnpm generate:api` kiểm tra không đổi.
6. Thêm `import-linter`, cấu hình contract, chạy lần đầu, xử lý phát hiện (BR4.8), thử vi phạm (BR4.4); thêm bước vào cả hai CI (BR4.5).
7. Frontend: thêm export vào `index.ts`, đổi 6 dòng import, thêm rule ESLint, thử vi phạm (BR5.1 đến BR5.5).
8. Cập nhật `backend/AGENTS.md` mục 6 và `frontend/AGENTS.md` mục 7 (BR7.1); chạy lại toàn bộ test và so với mốc.

## 9. Điểm cần chú ý và rủi ro

- **Gán tag của endpoint khi dời.** Tag đầu tiên của route quyết định `operationId` (`<tag>_<tên hàm>` ở `common/openapi.py`). Gộp router mới vào router `Conversations` sẽ làm tag đầu thành `Conversations` và đổi tên hàm trong client sinh tự động; vì vậy dùng một router riêng có tag `Files` lắp ở `main.py` (BR1.2).
- **Chu trình gián tiếp qua `common`.** Hiện `workspaces.router` đi qua `common.dependencies.auth` rồi tới `auth`, và `auth.service` import `workspaces.service`; nên với contract `layers` (kiểm cả import gián tiếp), các cạnh từ `common.dependencies` tới module phải được bỏ qua bằng danh sách ngoại lệ chính thức (BR3.4, BR4.6). Việc này không phải ngoại lệ tạm.
- **Hành vi chọn không gian cá nhân.** Mã hiện lấy danh sách không gian của người dùng với `limit=1` rồi lọc loại cá nhân; WS1 giữ nguyên ngữ nghĩa truy vấn đó, không sửa trong refactor này (BR2.8). Nếu thấy cần sửa, nên là một thay đổi riêng.
- **Phụ thuộc vòng ở mức import khi `common` gọi `auth.service`.** `AuthService` kéo `users.service` và `workspaces.service`; cần xác nhận không tạo chu trình import ở thời điểm tải module khi chạy `pytest` và `pyrefly`.
- **Khả năng của import-linter.** Loại contract, ký tự đại diện trong `ignore_imports` và việc kiểm cả import gián tiếp của `layers` là giả định A1; kiểm ở bước 6 (BR4.8).
- **Barrel frontend.** Export `chatKeys`, `sessionKey`, `shareKey`, `getSharedConversation` qua `index.ts` có kéo theo graph của barrel khi server component import; cần `pnpm build` và `pnpm e2e` xác nhận (BR5.5).
