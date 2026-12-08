# Business Overview

Nguồn: quét lại toàn bộ repo `full_stack_ai_agent` ngày 2026-12-08 (commit gốc 6c3a2992bcd95591db06b6ef71965dcad6a0d366, cộng thay đổi chưa commit). Tất cả mô tả dưới đây suy ra từ mã nguồn, README, `AGENTS.md` và `docs/chat_development/`.

## Business Domain

Sản phẩm là một **ứng dụng chat với trợ lý AI** (tên hiển thị "Agent Chat"). Người dùng trò chuyện với một agent do LangGraph điều khiển, nhận câu trả lời dạng luồng (streaming), thấy phần "suy nghĩ" và các bước dùng công cụ của agent, đính kèm tệp (PDF, Word, Excel, ảnh, văn bản) và nhận về tệp do agent tạo ra. Ứng dụng đa tenant: mỗi người dùng có workspace cá nhân và có thể tham gia workspace của tổ chức với vai trò và quyền riêng.

Repo là phần "chat" của một template full-stack AI agent (xem `docs/architecture/`). Các thuật ngữ nghiệp vụ như "turn", "workspace", "share", "skill" là khái niệm chính của miền này.

## Purpose

- Cung cấp một trợ lý hội thoại dùng mô hình ngôn ngữ do quản trị viên hệ thống cấu hình (không gắn cứng nhà cung cấp).
- Giữ lịch sử hội thoại dạng cây để sửa câu hỏi hoặc tạo lại câu trả lời mà không mất bản cũ.
- Cho phép làm việc nhóm trong tổ chức (thành viên, vai trò, lời mời) nhưng giữ chat riêng tư theo chủ sở hữu.
- Cho phép chia sẻ chat dưới dạng bản chụp (snapshot) và tiếp tục chat đó thành bản sao riêng.

## Key Functionality

| Nhóm | Chức năng | Vị trí chính |
|---|---|---|
| Tài khoản | Đăng ký (tuỳ cấu hình), đăng nhập, làm mới phiên bằng refresh token xoay vòng, xác minh email, đặt lại mật khẩu, đăng xuất một hoặc mọi phiên | `backend/src/app/modules/auth/`, `frontend/src/features/auth/` |
| Workspace | Workspace cá nhân tự tạo khi có người dùng; chọn workspace đang làm việc | `modules/workspaces/`, `features/workspaces/` |
| Tổ chức | Tạo tổ chức, mời thành viên bằng email, gán vai trò, rời tổ chức, quản lý vai trò tuỳ chỉnh | `modules/organizations/`, `members/`, `authorization/`, `features/organizations/` |
| Hội thoại | Tạo, đổi tên, ghim, lưu trữ, xoá, gom vào thư mục, tìm kiếm không dấu, xuất zip | `modules/conversations/`, `folders/`, `features/chat/` |
| Lượt trả lời | Gửi, sửa câu hỏi (nhánh mới), tạo lại câu trả lời, dừng, tạm dừng để hỏi người dùng hoặc xin duyệt công cụ rồi tiếp tục, kết nối lại để xem lượt đang chạy | `modules/conversations/turns.py`, `connect.py`, `modules/ai/runtime/` |
| Công cụ của agent | Xem giờ hiện tại, tạo tệp (CSV, Markdown, TXT, XLSX), đọc "skill" hướng dẫn, tìm kiếm web, đọc trang web, hỏi lại người dùng (`ask_user`) | `modules/ai/tools/`, `modules/ai/skills/` |
| Tệp đính kèm | Tải lên bằng URL ký sẵn, kiểm tra loại tệp theo byte đầu, chuyển Word thành PDF, đưa trang PDF, bảng Excel, ảnh vào cho mô hình | `modules/files/`, `common/storage/` |
| Chia sẻ | Xuất bản bản chụp cả cây hội thoại, liên kết công khai hoặc nội bộ tổ chức, thu hồi, sao chép thành chat riêng | `modules/shares/`, `features/shares/` |
| Quản trị LLM | Superuser quản lý kết nối nhà cung cấp, mô hình, thứ tự dự phòng theo mục đích (`chat`, `title`); khoá API được mã hoá trong DB | `modules/llm/`, `features/admin/` |
| Vận hành | Giới hạn tốc độ, log JSON, trace Langfuse (che nội dung), telemetry OpenTelemetry, dashboard Grafana, kiểm thử tải, đánh giá câu hỏi mẫu | `common/`, `tools/`, `deploy/grafana/` |

## Actors

- **Người dùng thường**: chat trong workspace cá nhân và workspace tổ chức mình thuộc về.
- **Chủ sở hữu hoặc quản trị tổ chức**: quản lý thành viên, vai trò, lời mời; không tự đọc chat riêng của người khác.
- **Superuser hệ thống**: cấu hình kết nối và mô hình LLM tại `/admin/llm`.
- **Khách ẩn danh**: xem bản chụp chia sẻ công khai qua liên kết.
- **Agent AI**: thực thể chạy lượt trả lời và gọi công cụ thay mặt người dùng, bị giới hạn bởi quyền của người dùng đó.

## Business Rules nổi bật (suy ra từ mã)

- Dữ liệu chat cô lập theo `workspace_id`; quyền vào workspace tổ chức kiểm tra thành viên đang hoạt động ở mỗi request.
- Chat riêng tư theo `owner_user_id`; quyền `organization.manage` không cấp quyền đọc chat riêng.
- Mỗi hội thoại chỉ có một lượt trợ lý đang hoạt động tại một thời điểm (ràng buộc ở DB và kiểm tra ở service).
- Một công cụ chỉ được đưa cho mô hình khi người dùng có quyền `tool.<tên>` và các quyền phụ thuộc, và dịch vụ phía sau đã cấu hình.
- Bản chụp chia sẻ là bất biến; xuất bản lại tạo phiên bản mới sau cùng một liên kết.
- Một tổ chức luôn còn ít nhất một chủ sở hữu (trigger ở DB và kiểm tra ở service).
- Không có lượt nào được xoá khỏi bảng `turns` (trigger chặn xoá).

## Phạm vi chưa thuộc sản phẩm

- Nhật ký thao tác (`activity_logs`) và Celery chưa áp dụng cho dự án chat (ghi trong `backend/AGENTS.md`, phần "Ghi đè cho dự án chat").
- Hạ tầng triển khai, CI/CD và E2E chưa có trong repo.

Xem thêm: [architecture.md](architecture.md), [component-inventory.md](component-inventory.md), [api-documentation.md](api-documentation.md).
