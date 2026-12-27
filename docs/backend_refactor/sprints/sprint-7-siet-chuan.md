# Sprint 7: Siết chuẩn và đóng dự án

| | |
| --- | --- |
| Bắt đầu | 27/12/2026 |
| Kết thúc | 27/12/2026 |
| Nhánh | `refactor-2` |
| Phụ thuộc | S6 |
| Gỡ | G-03 và các việc dọn ở [12, mục 4](../12-cong-chat-luong.md#4-việc-dọn-một-lần) |
| Mốc | **M-E: Đóng dự án** |
| Câu hỏi | Q-21 (license, không chặn) |

## Mục tiêu

1. Ruff và Pyrefly ở mức đích.
2. Hết code chết và phụ thuộc quên khai báo trong backend.
3. Không còn mục `H-xx` nào mở.

## Không làm

- Dọn component và gói thừa ở frontend, 224 đường dẫn `/home/...` trong tài liệu cũ: đợt riêng.

## Task

Mỗi task một commit.

| Mã | Việc | Chi tiết | Nghiệm thu | Trạng thái |
| --- | --- | --- | --- | --- |
| BR-S7-BE-01 | Ruff 11 nhóm luật | Theo cấu hình đích ở [12](../12-cong-chat-luong.md): khoảng 10 chỗ tự sửa, 16 chỗ sửa tay | `ruff check` sạch; chỗ tắt luật có lý do | ☑ |
| BR-S7-BE-02 | Pyrefly `implicit-any-parameter` | Cùng file cấu hình | 0 lỗi | ☑ |
| BR-S7-BE-03 | Xóa 7 đoạn code chết | `optional_uuid_arg`, `pick`, `single`, `fold`, `KINDS`, `GeneratedFormat`, `read_prefix` | Test xanh | ☑ |
| BR-S7-BE-04 | Khai báo phụ thuộc đang dùng | `pydantic`, `starlette`, `botocore` | Lockfile không đổi phiên bản gói nào | ☑ |
| BR-S7-QA-01 | Test chống SSRF còn thiếu | Nhánh "không đọc được địa chỉ" trong `ai/tools/public_url.py` | Đổi `return False` thành `return True` thì đỏ | ☑ |
| BR-S7-QA-02 | Hồi quy toàn bộ | `gate.sh full`; lint, kiểu, test, build của frontend | Tất cả xanh | ☑ |
| BR-S7-QA-03 | Chạy thật | Danh sách ở [05, mục 9](../05-ke-hoach-sprint.md#9-sau-khi-triển-khai), trên môi trường dev | Ghi từng mục đạt hay chưa | ☑ |
| BR-S7-DOC-01 | Đóng dự án | Tổng kết, bảng theo dõi, so [01](../01-hien-trang.md) với hiện tại | Không còn mục H-xx mở | ☑ |

**Migration**: không.

## Tổng kết

**Đã xong**: 8/8 task. Mốc **M-E** đạt.

| Kiểm tra | Kết quả |
| --- | --- |
| `gate.sh full` ở cấu hình đích | `ĐẠT: commit fb48441, 0 file chưa commit`; độ phủ dòng vừa đổi 97% |
| Test backend | 446 xanh |
| Frontend | Lint, kiểu, build sạch; 166 test xanh |
| OpenAPI | Giống từng byte bản gốc `70e40c4` |
| Lockfile | Khai báo thêm ba gói, không đổi phiên bản gói nào |

**Cổng đã đỏ một lần và chặn đúng:** thêm lý do vào các dòng `except Exception` làm lộ ra sáu nhánh lỗi không có test nào. Viết test cho chúng thì
thấy **hai lỗi có sẵn** (L-56, L-57): Redis nhận kết nối nhưng không trả lời thì đăng nhập treo mãi; Redis chết thì mở chat đang chạy trả 500. Đã sửa cả
hai. Phá thử 9 chỗ dự phòng: lần đầu 2 chỗ không test nào canh, đã siết test; giờ cả 9 đều bị bắt.

**Cổng đỏ lần nữa, 137 lỗi, vì chính bộ test** (L-58): các tiến trình test chạy song song giành cổng PostgreSQL của nhau. Đã viết test tái hiện rồi sửa
ở fixture, không chạy lại cho tới khi xanh. Lần đỏ ở Sprint 4 từng quy cho ổ `/tmp` đầy; có thể cũng do lỗi này, giờ không còn log để biết chắc.

**Test cũ bị sửa:** chỉ bỏ ba dòng assert gọi chính các hàm đã xóa (`pick`, `optional_uuid_arg`, `fold`).

### Chạy thật (BR-S7-QA-03)

Backend, frontend bản build, PostgreSQL, Redis, RustFS, Gotenberg, Mailpit thật, trong môi trường tạm dựng riêng. Model là máy chủ giả theo API của
OpenAI, cấu hình qua `/admin/llm` như model thật.

| Mục | Kết quả |
| --- | --- |
| 1. Đăng nhập bằng trình duyệt, token hết hạn sau 1 phút | Đạt: trang tự làm mới phiên rồi hỏi tiếp được |
| 2. Đóng tab giữa chừng, mở lại | Đạt: thấy ngay phần đã sinh, đủ 80 từ, không lặp |
| 3. PDF, Word, Excel; tải về | Đạt: đúng từng byte |
| 4. Agent tạo file, chia sẻ, tài khoản khác sao chép | Đạt: bản sao có file riêng |
| 5. Mời qua thư, đổi vai trò, cho rời khi đang có lượt chạy | Đạt: lượt dừng ngay, người đã rời nhận 404 |
| 6. `iam sync-permissions`, `storage cleanup` | Đạt |
| 7. Tắt app khi đang có lượt chạy | Đạt: lượt được viết nốt và lưu, không còn kết nối database |
| Thêm: Redis im lặng, Redis chết | Đạt: chat mở lại được, đăng nhập được, lượt lưu đủ |

**Chưa kiểm**: model của nhà cung cấp thật; tải và hiệu năng (`loadtest`); CI trên GitLab (RR-27).

### Đối chiếu [01](../01-hien-trang.md)

| Mục | Đóng bằng | Quay lại thì ai bắt |
| --- | --- | --- |
| H-01, H-04 | S2, S3: `files` không còn biết chat; không ai dùng repository của module khác | Tach |
| H-02, H-03 | S1: `common` không phụ thuộc gì | import-linter |
| H-05 | S3: mỗi bảng một module ghi | `test_data_ownership.py` |
| H-06, H-08 | S1, S3: `users` vào `auth`; `members`, vai trò vào `organizations` | `test_data_ownership.py` |
| H-07 | S2: đính kèm của chat về `conversations` | Tach |
| H-09, H-10 | S1: engine tạo khi dùng, đóng khi tắt app | Fixture `pg`, `test_shutdown.py` |
| H-11 | S4: `__init__.py` rỗng | `test_boundaries.py` |
| H-12 | S1: `open_session` thay `SessionLocal` | Không cần: tên cũ không còn |
| H-13 | S5: hàng rào nằm trong cổng | Bảo vệ nhánh `main` |

G-01, G-02, G-03 đã đóng. G-04 (giới hạn 5 tệp bị vượt khi model gọi song song) ngoài phạm vi, còn mở ở tài liệu chat.

**Dời**: không.
