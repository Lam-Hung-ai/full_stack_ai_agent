# Refactor backend theo kiến trúc modular monolith

Ngày lập: **27/12/2026** · Trạng thái: **đã xong** S0 đến S7 (27/12/2026), còn hai câu hỏi chờ chủ repository: Q-21, Q-22. Xem [bảng theo dõi](05-ke-hoach-sprint.md#1-bảng-theo-dõi).

Tài liệu này mô tả cách đưa `backend/` về đúng bộ thiết kế ở `/home/lamhung/code/backend_design` (Architecture Kit
v2.5, dưới đây gọi là **kit**): chia lại module, đổi tên và dời file, gỡ phụ thuộc vòng, rồi dựng hàng rào tự động để
kiến trúc không trôi lại.

## Tóm tắt

| | Trước | Sau refactor |
| --- | --- | --- |
| Module nghiệp vụ | 12 | 10 |
| Vòng phụ thuộc giữa các module | `conversations ↔ files` | Không |
| Vòng giữa tầng chung và module | `common ↔ auth, workspaces`; `common ↔ config` | Không |
| File dùng repository của module khác | 6 | 0 |
| Bảng có hai module cùng ghi | 1 (`member_role_assignments`) | 0 |
| Kiểm tra ranh giới trong CI | Không có | Tach, import-linter, test kiến trúc |
| Cổng chất lượng | Ruff 3 nhóm luật, Pyrefly mặc định, pytest | Một lệnh `gate.sh` ([12](12-cong-chat-luong.md)) |
| API, database, frontend | | **Không đổi**, trừ các lỗi có sẵn đã sửa ([nhật ký lỗi](nhat-ky/loi.md)) |

Bốn thay đổi chính:

1. Tách `common` thành `common` (thuần, không phụ thuộc gì) và `infrastructure` (database, HTTP, storage, Redis, email).
2. Cắt `files`: phần đính kèm của chat về `conversations`, `files` chỉ còn là kho file dùng chung.
3. Gộp `organizations`, `members` và quản trị vai trò thành một module; `authorization` chỉ còn kiểm tra quyền.
4. Gộp `users` vào `auth`.

## Mức độ chắc chắn

Kế hoạch đã được **làm thử trọn vẹn trên một bản sao trong `/tmp`** của commit `70e40c4`, không phải chỉ suy luận:

| Kiểm tra | Bản gốc | Bản thử sau refactor |
| --- | --- | --- |
| `pytest` | 401 xanh | 401 xanh (cùng test, chỉ đổi đường dẫn import) |
| `pyrefly check` | 0 lỗi | 0 lỗi |
| `ruff check` | sạch | sạch |
| OpenAPI (`uv run openapi`) | 58 path, 76 operation | **giống từng byte** |
| `tach check --exact` | | hợp lệ |
| `lint-imports` | | 10 luật giữ, 0 vỡ |
| Test mới | | 15 xanh; đỏ đúng khi cố ý vi phạm |

Bảng trên là của bản thử, trước khi làm. Kết quả thật ở [Sprint 7](sprints/sprint-7-siet-chuan.md#tổng-kết): đã chạy thật với Redis, S3 và trình
duyệt; còn thiếu model của nhà cung cấp thật và đo tải.

## Đọc theo thứ tự

| File | Nội dung |
| --- | --- |
| [01-hien-trang.md](01-hien-trang.md) | Các điểm lệch đã đo được, kèm vị trí trong code |
| [02-kien-truc-dich.md](02-kien-truc-dich.md) | Tầng, module, đồ thị phụ thuộc, cây thư mục đích, quy ước tên file |
| [03-ban-do-file.md](03-ban-do-file.md) | Từng file cũ đi đâu, từng symbol dời đi đâu |
| [04-thiet-ke-chi-tiet.md](04-thiet-ke-chi-tiet.md) | Thiết kế các chỗ phải viết lại, không chỉ dời |
| [05-ke-hoach-sprint.md](05-ke-hoach-sprint.md) | **Bảng theo dõi**, lộ trình S0 đến S7, mốc, Definition of Done, bẫy đã gặp, cách quay lui |
| [sprints/](sprints/) | Mỗi sprint một file: mục tiêu, không làm, task, kịch bản nghiệm thu, tổng kết |
| [nhat-ky/](nhat-ky/README.md) | Dòng thời gian, thay đổi, lỗi, quyết định và câu hỏi, rủi ro |
| [06-ranh-gioi-va-kiem-soat.md](06-ranh-gioi-va-kiem-soat.md) | `tach.toml`, `importlinter.toml`, test kiến trúc, CI |
| [07-so-huu-du-lieu.md](07-so-huu-du-lieu.md) | Module nào sở hữu bảng nào, ngoại lệ được đọc |
| [08-doi-chieu-adr.md](08-doi-chieu-adr.md) | Đối chiếu từng quy tắc A01–A19 của kit, chỗ cố ý khác |
| [09-them-module-moi.md](09-them-module-moi.md) | Quy trình thêm module sau refactor |
| [10-quyet-dinh-can-duyet.md](10-quyet-dinh-can-duyet.md) | Năm quyết định đã chốt, kèm bối cảnh và lý do |
| [11-huong-dan-tach-import-linter.md](11-huong-dan-tach-import-linter.md) | Cách dùng Tach và import-linter: lệnh, đọc lỗi, sửa cấu hình, bẫy |
| [12-cong-chat-luong.md](12-cong-chat-luong.md) | Format, lint, kiểu, test, pre-commit, CI: dùng gì, đã thử gì và vì sao loại |

Muốn biết đang tới đâu thì mở [05](05-ke-hoach-sprint.md). **Agent thực hiện refactor** đọc [05](05-ke-hoach-sprint.md), file của sprint
đang làm, [11](11-huong-dan-tach-import-linter.md) và [12](12-cong-chat-luong.md) trước khi sửa dòng nào.

## Phạm vi

**Làm:** cấu trúc module, vị trí và tên file, ranh giới import, quyền ghi bảng, đóng engine khi tắt app, hàng rào CI,
cập nhật `AGENTS.md`.

**Không làm:** đổi API, đổi schema database, thêm tính năng, đổi thư viện nền, sửa frontend, chuyển sang Alembic hay ORM
model. Các khoảng trống vận hành phát hiện thêm được ghi ở [08](08-doi-chieu-adr.md#khoảng-trống-ngoài-phạm-vi), không
gộp vào đợt này.
