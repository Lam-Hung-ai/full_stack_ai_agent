# Sprint 4: Bên trong `ai` và `conversations`

| | |
| --- | --- |
| Bắt đầu | |
| Kết thúc | |
| Nhánh | `refactor-2` |
| Phụ thuộc | S2, S3 |
| Gỡ | H-11 |
| Mốc | **M-C: Đúng kiến trúc đích** |
| Câu hỏi | Không |

## Mục tiêu

1. Không còn logic trong `__init__.py`.
2. File trong `conversations` chia theo việc: hội thoại, lượt, người tham gia.
3. Mọi luật ranh giới đều đạt.

## Không làm

- Đổi hành vi agent, tool, prompt.

## Task

| Mã | Việc | Chi tiết | Nghiệm thu | Trạng thái |
| --- | --- | --- | --- | --- |
| BR-S4-BE-01 | Bốn `__init__.py` của `ai` | Sang `agents/registry.py`, `models/factory.py`, `tools/catalog.py`, `skills/loader.py` | `__init__.py` rỗng; `tests/api/tools`, `tests/api/agent`, `tests/api/llm` xanh | ☐ |
| BR-S4-BE-02 | Tách repository của `conversations` | `turn_repository.py`, `participant_repository.py` | Không đổi câu truy vấn nào | ☐ |
| BR-S4-BE-03 | Tách `ParticipantService` | `conversations/participants.py` | `test_participants.py` xanh | ☐ |
| BR-S4-QA-01 | Đo ranh giới | `tach check --exact` và toàn bộ luật, không chọn `--contract` nữa | Tach 0 lỗi; 10/10 luật đạt | ☐ |
| BR-S4-DOC-01 | Đóng sprint | Tổng kết, bảng theo dõi, rủi ro | Definition of Done | ☐ |

**Migration**: không.

## Kịch bản nghiệm thu

1. **Người dùng** gửi câu hỏi, dừng giữa chừng, sửa câu hỏi, tạo lại câu trả lời.
   - Cây lượt đúng như trước refactor.

## Rủi ro riêng

- Vòng import khi module `ai` không còn nạp sẵn qua `__init__.py`. Luật `khong-vong` bắt được.

## Tổng kết
