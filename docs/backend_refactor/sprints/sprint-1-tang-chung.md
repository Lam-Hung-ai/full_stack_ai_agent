# Sprint 1: Tầng chung, xác thực, engine

| | |
| --- | --- |
| Bắt đầu | 27/12/2026 |
| Kết thúc | 27/12/2026 |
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
| BR-S1-BE-03 | S1c | Engine tạo trễ, đóng khi tắt | [04](../04-thiet-ke-chi-tiet.md#database-session); `SessionLocal` thành `open_session` | Tắt app không còn cảnh báo kết nối bị bỏ lại | ☑ |
| BR-S1-QA-01 | S1c | Test chạy song song | Lớp bảo vệ ở `tests/fixtures/database.py` dùng `get_engine.cache_info()`; mặc định `PYTEST_WORKERS` trong `gate.sh` thành `auto` | `gate.sh full` xanh hai lần liên tiếp với `-n auto` | ☑ |
| BR-S1-BE-04 | S1d | Gộp `users` vào `auth` | `EmailInput`, `TokenInput` sang `common/schemas.py` | `operationId` không đổi | ☑ |
| BR-S1-QA-02 | | Đo ranh giới | Lệnh ở [11, mục 3](../11-huong-dan-tach-import-linter.md#3-dùng-trong-từng-sprint) | Tach còn khoảng 70 lỗi; 6 luật đạt | ☑ |
| BR-S1-DOC-01 | | Đóng sprint | Tổng kết, bảng theo dõi, rủi ro | Definition of Done | ☑ |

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

**Đã xong**: 8/8 task. Còn 11 module; `common`, `config`, `infrastructure` không import module nghiệp vụ nào.

| Kiểm tra | Kết quả |
| --- | --- |
| `gate.sh full`, chạy trên bản clone của từng commit | S1c: `ĐẠT: commit ce9e5de, 0 file chưa commit`; S1d: `ĐẠT: commit c0e59ca, 0 file chưa commit`, độ phủ dòng mới 97% |
| Test | 412 xanh, chạy song song. Không sửa assert nào, trừ lớp bảo vệ của fixture database như kế hoạch |
| OpenAPI | Giống từng byte |
| Tach | 167 → 86 (S1a) → 82 (S1b, S1c) → **70** (S1d), đúng mục tiêu |
| import-linter | 6/10 luật đạt, đúng mục tiêu, từ S1b |
| Đối chiếu với bản thử | `src` chỉ khác ở chỗ cố ý: sửa lỗi 500, chú thích |

- Kịch bản 1 đạt: `test_ask_user.py` chạy được khi không có `DATABASE_URL`, `JWT_SECRET` (dùng `--noconftest` để chắc fixture không điền giúp).
- Kịch bản 2 là `test_logout_ends_only_the_current_session` có sẵn.
- Test mới `tests/api/test_shutdown.py` giữ việc đóng pool; bỏ dòng `dispose_engine()` thì đỏ.
- Cổng báo `tools/iam.py`, `tools/storage.py` không có test nào chạm tới. Đã chạy tay `iam sync-permissions` hai lần và `storage cleanup` trên database
  tạm: đúng, không để hở kết nối (RR-28).

**Commit**

| Commit | Phần |
| --- | --- |
| `4c92466` | S1a |
| `4249722` | S1b |
| `ce9e5de` | S1c |
| `c0e59ca` | S1d |

**Khác kế hoạch**: `AuthService.account_exists`, `mark_email_verified` có trong bản thử nhưng chưa ai gọi, nên để S3 thêm cùng lúc với nơi dùng.

**Dời**: không.
