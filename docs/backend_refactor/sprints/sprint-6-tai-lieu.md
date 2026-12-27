# Sprint 6: Tài liệu

| | |
| --- | --- |
| Bắt đầu | |
| Kết thúc | |
| Nhánh | `refactor-2` |
| Phụ thuộc | S5 |
| Gỡ | G-02 |
| Câu hỏi | Không |

## Mục tiêu

Agent mở repository lần đầu, chỉ đọc `AGENTS.md`, là đặt code đúng chỗ và biết chạy lệnh nào.

## Không làm

- Sửa tài liệu sprint và nhật ký cũ của dự án chat: chúng ghi lại lịch sử.

## Task

| Mã | File | Sửa | Trạng thái |
| --- | --- | --- | --- |
| BR-S6-DOC-01 | `backend/AGENTS.md` §1, §2, §4, §6 đến §10, §12, §14, §15 | Danh sách module, cây thư mục, quy ước tên file, ví dụ import, `open_session`. Bỏ mâu thuẫn có sẵn: §14 cấm `common` import module, còn §4 đặt `dependencies/auth.py` ở đó | ☐ |
| BR-S6-DOC-02 | `backend/AGENTS.md` §17, §18, §20, §29, §32 đến §34 | Đường dẫn mới; thay danh sách lệnh bằng `scripts/gate.sh`; Definition of Done theo [12, mục 5](../12-cong-chat-luong.md#5-quy-tắc-cho-agent) | ☐ |
| BR-S6-DOC-03 | `AGENTS.md` gốc, `backend/README.md`, `frontend/AGENTS.md` | Bản đồ thư mục, danh sách module, thời gian chạy test, đường dẫn `generated_tables.py` | ☐ |
| BR-S6-DOC-04 | `docs/chat_development/hien-thi-lam-viec-agent.md` | Đường dẫn `ai/tools/catalog.py`, hàm dựng thẻ file | ☐ |
| BR-S6-DOC-05 | Chú thích trong code | `auth/router.py`, `authorization/catalog.py`, `tests/fixtures/client.py`, `tests/unit/test_ask_user.py` còn nhắc đường dẫn cũ | ☐ |
| BR-S6-DOC-06 | Đóng sprint | Tổng kết, bảng theo dõi, rủi ro | ☐ |

## Kịch bản nghiệm thu

1. Tìm `app.common.`, `app.database`, `modules/members`, `modules/users`, `SessionLocal` trong các file trên.
   - Không còn chỗ nào mô tả code cũ như code hiện tại.
2. Mọi đường dẫn file nhắc trong `backend/AGENTS.md` đều tồn tại.

## Tổng kết
