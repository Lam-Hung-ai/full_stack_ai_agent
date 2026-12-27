# 07. Sở hữu dữ liệu

Mỗi bảng có đúng **một** module được ghi. Module khác muốn đổi dữ liệu thì gọi hàm công khai của module sở hữu.

Bảng dưới lấy từ phân tích câu lệnh trong bản thử. Tất cả nằm trong schema `chat_app`.

| Module ghi | Bảng | File ghi |
| --- | --- | --- |
| `auth` | `users`, `user_accounts`, `refresh_tokens`, `verifications` | `repository.py` |
| `authorization` | `permissions` | `repository.py` |
| `organizations` | `organizations` | `repository.py` |
| | `organization_members` | `member_repository.py` |
| | `organization_invitations` | `invitation_repository.py` |
| | `organization_roles`, `role_permissions`, `member_role_assignments` | `role_repository.py` |
| `workspaces` | `workspaces` | Không file nào: trigger tạo cùng tài khoản hoặc tổ chức |
| `llm` | `llm_connections`, `llm_models`, `llm_model_assignments` | `repository.py` |
| `files` | `stored_files` | `repository.py` |
| `folders` | `conversation_folders` | `repository.py` |
| `conversations` | `conversations` | `repository.py` |
| | `turns` | `turn_repository.py` |
| | `turn_files` | `attachment_repository.py` |
| | `conversation_participants` | `participant_repository.py` |
| | `conversation_user_state` | `repository.py`, `participant_repository.py` |
| `shares` | `conversation_shares`, `share_snapshots`, `share_snapshot_turns`, `share_snapshot_files`, `share_snapshot_turn_files`, `conversation_copy_jobs`, `conversation_copy_files` | `repository.py` |

Schema `langgraph_checkpoints` do thư viện LangGraph sở hữu. Chỉ `ai/memory/checkpoints.py` chạm vào, qua API của saver.

## Thay đổi so với hiện tại

| Bảng | Trước | Sau |
| --- | --- | --- |
| `member_role_assignments` | `members` và `authorization` cùng ghi | `organizations` |
| `organization_roles`, `role_permissions` | `authorization` | `organizations` |
| `turn_files` | `files` | `conversations` |
| `users` | `auth` ghi, module `users` chỉ đọc; `members` ghi qua `AuthRepository` | `auth` |

## Ngoại lệ đọc

Đọc bảng của module khác bằng SQL được phép khi cần join hoặc phân trang mà gọi qua service sẽ thành nhiều truy vấn. Điều
kiện: chỉ đọc, giữ điều kiện workspace, nằm trong repository, và có dòng trong bảng này.

| Module đọc | Bảng | Chủ | Để làm gì |
| --- | --- | --- | --- |
| `workspaces` | `organizations`, `organization_members` | `organizations` | Xác định workspace người dùng được vào |
| `authorization` | `organization_roles`, `role_permissions`, `member_role_assignments` | `organizations` | Trả lời một thành viên có quyền gì |
| `organizations` | `permissions` | `authorization` | Hiện và gán quyền của vai trò |
| `organizations` | `users` | `auth` | Tên, email thành viên và người mời |
| `organizations` | `workspaces` | `workspaces` | Workspace của tổ chức |
| `conversations` | `workspaces`, `organization_members` | `workspaces`, `organizations` | Kiểm tra quyền đọc; ứng viên mời vào chat |
| `conversations` | `users` | `auth` | Tên hiển thị |
| `conversations` | `stored_files` | `files` | Thông tin file đính kèm |
| `conversations` | `conversation_copy_jobs` | `shares` | Ẩn bản sao chưa hoàn tất |
| `shares` | `stored_files` | `files` | File trong snapshot và bản sao |
| `files` | `turn_files`, `share_snapshot_files`, `conversation_copy_files` | `conversations`, `shares` | Tìm file không ai dùng để dọn |

`workspaces` và `authorization` đọc bảng của `organizations` trong khi `organizations` gọi hai module này. Đồ thị import
vẫn một chiều; đồ thị dữ liệu thì không, và kit cho phép điều đó. Đổi cấu trúc các bảng vai trò hoặc thành viên phải xem
lại hai truy vấn này.

## Khóa ngoại

Giữ nguyên toàn bộ. Khóa ngoại tới `stored_files` đều là `ON DELETE RESTRICT`, nên lệnh dọn file không thể xóa nhầm file
đang được dùng kể cả khi truy vấn `unattached` thiếu bảng mới. Module mới tham chiếu `stored_files` phải dùng `RESTRICT`.

## Mức bảo vệ thực tế

| Mức | Có không |
| --- | --- |
| Ranh giới import (repository riêng tư) | Có, Tach |
| Chỉ repository được dùng định nghĩa bảng | Có, import-linter |
| Module chỉ ghi bảng của mình; đọc bảng khác phải có tên trong danh sách | Có, `test_data_ownership.py` ([12](12-cong-chat-luong.md)). Không thấy SQL viết bằng `text()` |
| Quyền ở tầng database | Không; mọi module dùng chung một tài khoản |
