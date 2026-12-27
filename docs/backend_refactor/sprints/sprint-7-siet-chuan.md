# Sprint 7: Siết chuẩn và đóng dự án

| | |
| --- | --- |
| Bắt đầu | |
| Kết thúc | |
| Nhánh | `refactor-2` |
| Phụ thuộc | S6 |
| Gỡ | G-03 và các việc dọn ở [12, mục 4](../12-cong-chat-luong.md#4-việc-dọn-một-lần) |
| Mốc | **M-E: Đóng dự án** |
| Câu hỏi | Q-21 (license, không chặn) |

## Mục tiêu

1. Ruff và Pyrefly ở mức đích.
2. Hết code chết và phụ thuộc quên khai báo trong backend.
3. Nhánh sẵn sàng để bạn quyết định mở PR.

## Không làm

- Dọn component và gói thừa ở frontend, 224 đường dẫn `/home/...` trong tài liệu cũ: đợt riêng.

## Task

Mỗi task một commit.

| Mã | Việc | Chi tiết | Nghiệm thu | Trạng thái |
| --- | --- | --- | --- | --- |
| BR-S7-BE-01 | Ruff 11 nhóm luật | Theo `mau/backend/pyproject.quality.toml`: khoảng 10 chỗ tự sửa, 16 chỗ sửa tay | `ruff check` sạch; chỗ tắt luật có lý do | ☐ |
| BR-S7-BE-02 | Pyrefly `implicit-any-parameter` | Cùng file cấu hình | 0 lỗi | ☐ |
| BR-S7-BE-03 | Xóa 7 đoạn code chết | `optional_uuid_arg`, `pick`, `single`, `fold`, `KINDS`, `GeneratedFormat`, `read_prefix` | Test xanh | ☐ |
| BR-S7-BE-04 | Khai báo phụ thuộc đang dùng | `pydantic`, `starlette`, `botocore` | Lockfile không đổi phiên bản gói nào | ☐ |
| BR-S7-QA-01 | Test chống SSRF còn thiếu | Nhánh "không đọc được địa chỉ" trong `ai/tools/public_url.py` | Đổi `return False` thành `return True` thì đỏ | ☐ |
| BR-S7-QA-02 | Hồi quy toàn bộ | `gate.sh full`; lint, kiểu, test, build của frontend | Tất cả xanh | ☐ |
| BR-S7-QA-03 | Chạy thật | Danh sách ở [05, mục 9](../05-ke-hoach-sprint.md#9-sau-khi-triển-khai), trên môi trường dev | Ghi từng mục đạt hay chưa | ☐ |
| BR-S7-DOC-01 | Đóng dự án | Tổng kết, bảng theo dõi, so [01](../01-hien-trang.md) với hiện tại; hỏi về PR | Không còn mục H-xx mở | ☐ |

**Migration**: không.

## Tổng kết
