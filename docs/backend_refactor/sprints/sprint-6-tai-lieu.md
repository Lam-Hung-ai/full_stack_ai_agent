# Sprint 6: Tài liệu

| | |
| --- | --- |
| Bắt đầu | 27/12/2026 |
| Kết thúc | 27/12/2026 |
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
| BR-S6-DOC-01 | `backend/AGENTS.md` §1, §2, §4, §6 đến §10, §12, §14, §15 | Danh sách module, cây thư mục, quy ước tên file, ví dụ import, `open_session`. Bỏ mâu thuẫn có sẵn: §14 cấm `common` import module, còn §4 đặt `dependencies/auth.py` ở đó | ☑ |
| BR-S6-DOC-02 | `backend/AGENTS.md` §17, §18, §20, §29, §32 đến §34 | Đường dẫn mới; thay danh sách lệnh bằng `scripts/gate.sh`; Definition of Done theo [12, mục 5](../12-cong-chat-luong.md#5-quy-tắc-cho-agent) | ☑ |
| BR-S6-DOC-03 | `AGENTS.md` gốc, `backend/README.md`, `frontend/AGENTS.md` | Bản đồ thư mục, danh sách module, thời gian chạy test, đường dẫn `generated_tables.py` | ☑ |
| BR-S6-DOC-04 | `docs/chat_development/hien-thi-lam-viec-agent.md` | Đường dẫn `ai/tools/catalog.py`, hàm dựng thẻ file | ☑ |
| BR-S6-DOC-05 | Chú thích trong code | `auth/router.py`, `authorization/catalog.py`, `tests/fixtures/client.py`, `tests/unit/test_ask_user.py` còn nhắc đường dẫn cũ | ☑ |
| BR-S6-DOC-06 | Đóng sprint | Tổng kết, bảng theo dõi, rủi ro | ☑ |

## Kịch bản nghiệm thu

1. Tìm `app.common.`, `app.database`, `modules/members`, `modules/users`, `SessionLocal` trong các file trên.
   - Không còn chỗ nào mô tả code cũ như code hiện tại.
2. Mọi đường dẫn file nhắc trong `backend/AGENTS.md` đều tồn tại.

## Tổng kết

**Đã xong**: 6/6 task.

| Kiểm tra | Kết quả |
| --- | --- |
| `gate.sh full` trên bản clone | `ĐẠT: commit daee55b, 0 file chưa commit`; 432 test |
| Kịch bản 1: tìm tên cũ | Không còn chỗ nào trong các file đã nêu, code, test và tài liệu chat còn dùng |
| Kịch bản 2: đường dẫn trong `backend/AGENTS.md` | Mọi đường dẫn đều tồn tại, trừ `.env` và các tên nêu làm ví dụ bị cấm |

**Thử mục tiêu:** một agent chưa biết gì về repository chỉ đọc `AGENTS.md`, trả lời tám câu "đặt code ở đâu", rồi đối chiếu tài liệu với code. Tám câu
đều trả lời được; bốn câu tài liệu nói chưa đủ rõ nên đã viết thêm. Nó cũng chỉ ra các chỗ tài liệu sai, phần lớn **có từ trước refactor** (L-55).
Từng chỗ đã đối chiếu lại với code; hai lệnh thì chạy thử thật trước và sau khi sửa.

**Khác kế hoạch**: bỏ bản chép cấu hình trong [06](../06-ranh-gioi-va-kiem-soat.md), và sửa quy tắc "router được viết SQL khi quá phức tạp" vì trái với
luật chỉ repository chạm bảng (TD-041).

**Commit**: `daee55b`.

**Dời**: không.
