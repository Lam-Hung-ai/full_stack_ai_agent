# Sprint 1: Tầng chung, xác thực, engine

| | |
| --- | --- |
| Bắt đầu | 27/12/2026 |
| Kết thúc | |
| Nhánh | `refactor-2` |
| Phụ thuộc | S0 |
| Gỡ | H-02, H-03, H-06, H-09, H-10 |
| Câu hỏi | Không |

## Mục tiêu

1. `common` không import gì ngoài thư viện chuẩn và Pydantic; `config` không import `common`.
2. `infrastructure` không import module nghiệp vụ nào.
3. Import một module không tạo kết nối database; tắt app thì pool được đóng.
4. `users` nhập vào `auth`, URL `/users/me` không đổi.

## Không làm

- Tách `files`, `conversations` (S2), `members`, `authorization` (S3).
- Đổi nội dung `generated_tables.py`: chỉ dời, không sửa một ký tự.

## Task

Bốn phần S1a đến S1d, mỗi phần một commit.

| Mã | Phần | Việc | Chi tiết | Nghiệm thu | Trạng thái |
| --- | --- | --- | --- | --- | --- |
| BR-S1-BE-01 | S1a | Dời cơ học `common`, `config`, `database` | Theo bảng ở [03](../03-ban-do-file.md#common-và-config): `git mv`, sửa import bằng script theo bản đồ symbol | `git` nhận ra rename; test xanh, chỉ đổi import | ☑ |
| BR-S1-OPS-01 | S1a | Sửa các chỗ ghi cứng đường dẫn cũ | `extend-exclude` của Ruff, `tools/database.py`, `test_generated_tables.py`, `test_every_operation.py` | `uv run db generate` ghi đúng chỗ mới, không lệch | ☑ |
| BR-S1-BE-02 | S1b | Cổng xác thực | [04](../04-thiet-ke-chi-tiet.md#xác-thực): `infrastructure` khai báo, `auth` hiện thực, `main.py` nối | Luật `common-thuan`, `tang-ung-dung` đạt; `tests/api/auth` xanh | ☑ |
| BR-S1-BE-03 | S1c | Engine tạo trễ, đóng khi tắt | [04](../04-thiet-ke-chi-tiet.md#database-session); `SessionLocal` thành `open_session` | Tắt app không còn cảnh báo kết nối bị bỏ lại | ☐ |
| BR-S1-QA-01 | S1c | Test chạy song song | Lớp bảo vệ ở `tests/fixtures/database.py` dùng `get_engine.cache_info()`; mặc định `PYTEST_WORKERS` trong `gate.sh` thành `auto` | `gate.sh full` xanh hai lần liên tiếp với `-n auto` | ☐ |
| BR-S1-BE-04 | S1d | Gộp `users` vào `auth` | `EmailInput`, `TokenInput` sang `common/schemas.py` | `operationId` không đổi | ☐ |
| BR-S1-QA-02 | | Đo ranh giới | Lệnh ở [11, mục 3](../11-huong-dan-tach-import-linter.md#3-dùng-trong-từng-sprint) | Tach còn khoảng 70 lỗi; 6 luật đạt | ☐ |
| BR-S1-DOC-01 | | Đóng sprint | Tổng kết, bảng theo dõi, rủi ro | Definition of Done | ☐ |

**Migration**: không.

## Kịch bản nghiệm thu

1. **Agent** chạy `env -u DATABASE_URL -u JWT_SECRET uv run pytest tests/unit/test_ask_user.py` khi không có `.env`.
   - Xanh. Trên code gốc lệnh này lỗi thiếu biến (H-09).
2. **Người dùng** đăng nhập, gọi `GET /users/me`, đăng xuất, gọi lại.
   - 200, rồi 401.

## Rủi ro riêng

- 124 file đổi cùng lúc: xung đột với mọi nhánh khác (RR-23).
- `monkeypatch` trỏ module cũ làm test xanh giả (RR-24). Kiểm tra từng đích theo [03](../03-ban-do-file.md#test).

## Tổng kết
