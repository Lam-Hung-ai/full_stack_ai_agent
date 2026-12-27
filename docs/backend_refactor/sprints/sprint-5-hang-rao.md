# Sprint 5: Bật hàng rào trong CI

| | |
| --- | --- |
| Bắt đầu | |
| Kết thúc | |
| Nhánh | `refactor-2` |
| Phụ thuộc | S4 |
| Gỡ | H-13 |
| Mốc | **M-D: Có người gác** |
| Câu hỏi | Không |

## Mục tiêu

1. Vi phạm ranh giới làm `gate.sh`, pre-commit và CI đỏ.
2. Có bằng chứng hàng rào bắt được lỗi, không chỉ đang xanh.

## Không làm

- Thêm công cụ ngoài danh sách ở [12](../12-cong-chat-luong.md).

## Task

| Mã | Việc | Chi tiết | Nghiệm thu | Trạng thái |
| --- | --- | --- | --- | --- |
| BR-S5-QA-01 | Test canh cấu hình | `tests/architecture/test_boundaries.py` trích từ [06](../06-ranh-gioi-va-kiem-soat.md) | Bốn test xanh | ☐ |
| BR-S5-OPS-01 | Đưa vào cổng | Thêm `tach check --exact`, `lint-imports` vào `gate.sh` | `gate.sh` xanh | ☐ |
| BR-S5-QA-02 | Thử cho đỏ | Lần lượt: import repository của module khác; module nghiệp vụ gọi ngược; `common` import `infrastructure`; repository lọt vào bề mặt công khai | Cả bốn đều đỏ, thông báo nêu đúng chỗ | ☐ |
| BR-S5-OPS-02 | Kiểm tra trên máy chủ | Sau khi được phép push: xem CI chạy thật (RR-27); thêm job `dependencies` vào danh sách bắt buộc của `main` | Các job xanh | ☐ |
| BR-S5-DOC-01 | Đóng sprint | Tổng kết, bảng theo dõi, rủi ro | Definition of Done | ☐ |

**Migration**: không.

## Tổng kết
