# Sprint 5: Bật hàng rào trong CI

| | |
| --- | --- |
| Bắt đầu | 27/12/2026 |
| Kết thúc | 27/12/2026 |
| Nhánh | `refactor-2` |
| Phụ thuộc | S4 |
| Gỡ | H-13 |
| Mốc | **M-D: Có người gác** |
| Câu hỏi | Q-22 |

## Mục tiêu

1. Vi phạm ranh giới làm `gate.sh`, pre-commit và CI đỏ.
2. Có bằng chứng hàng rào bắt được lỗi, không chỉ đang xanh.

## Không làm

- Thêm công cụ ngoài danh sách ở [12](../12-cong-chat-luong.md).

## Task

| Mã | Việc | Chi tiết | Nghiệm thu | Trạng thái |
| --- | --- | --- | --- | --- |
| BR-S5-QA-01 | Test canh cấu hình | `tests/architecture/test_boundaries.py` trích từ [06](../06-ranh-gioi-va-kiem-soat.md) | Bốn test xanh | ☑ |
| BR-S5-OPS-01 | Đưa vào cổng | Thêm `tach check --exact`, `lint-imports` vào `gate.sh` | `gate.sh` xanh | ☑ |
| BR-S5-QA-02 | Thử cho đỏ | Lần lượt: import repository của module khác; module nghiệp vụ gọi ngược; `common` import `infrastructure`; repository lọt vào bề mặt công khai | Cả bốn đều đỏ, thông báo nêu đúng chỗ | ☑ |
| BR-S5-OPS-02 | Kiểm tra trên máy chủ | Sau khi được phép push: xem CI chạy thật (RR-27); thêm job `dependencies` vào danh sách bắt buộc của `main` | Các job xanh | ☑ |
| BR-S5-DOC-01 | Đóng sprint | Tổng kết, bảng theo dõi, rủi ro | Definition of Done | ☑ |

**Migration**: không.

## Tổng kết

**Đã xong**: 5/5 task. Mốc **M-D** đạt: vi phạm ranh giới làm `gate.sh` đỏ; pre-commit và CI gọi đúng file này.

| Kiểm tra | Kết quả |
| --- | --- |
| `gate.sh full` trên bản clone | `ĐẠT: commit de72740, 0 file chưa commit` |
| Test | 432 xanh, thêm 4 test canh cấu hình |
| Phần tĩnh của cổng | Khoảng 5 giây, đã gồm hai công cụ ranh giới |

**Thử cho đỏ**: 11 vi phạm, chạy qua chính `gate.sh`, cả 11 bị bắt với thông báo nêu đúng file.

| Vi phạm | Ai bắt |
| --- | --- |
| Import repository của module khác; gọi ngược tầng; `common` gọi `infrastructure`; `infrastructure` gọi module | Tach |
| Import trễ trong hàm; import dưới `TYPE_CHECKING` | Tach |
| Service dùng định nghĩa bảng; service dùng FastAPI | import-linter |
| Repository bị công khai; thư mục module chưa khai báo; chú thích `# tach-ignore` | `test_boundaries.py` |

**Khác kế hoạch**: bỏ một dòng cấu hình coverage làm test chậm (TD-040).

**Trên máy chủ GitHub**: log CI của PR #11 có đủ Tach, import-linter và dòng `ĐẠT`. Job `dependencies` đã vào danh sách bắt buộc của `main` sau khi người
dùng đồng ý (Q-22). GitLab chưa chạy lần nào (RR-27).

**Commit**: `de72740`.
