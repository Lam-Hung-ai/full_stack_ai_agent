# Sprint 2: File, đính kèm, chia sẻ

| | |
| --- | --- |
| Bắt đầu | |
| Kết thúc | |
| Nhánh | `refactor-2` |
| Phụ thuộc | S1 |
| Gỡ | H-01, H-07, phần `files` và `shares` của H-04 |
| Mốc | **M-B: Hết vòng phụ thuộc** |
| Câu hỏi | Không |

## Mục tiêu

1. `files` là kho file dùng chung: không biết chat, lượt hay ai được đọc.
2. `conversations` sở hữu quy tắc đính kèm và bảng `turn_files`.
3. `shares` chỉ gọi bề mặt công khai, không cầm repository của module khác.

## Không làm

- Tách `TurnRepository`, `ParticipantRepository` (S4).
- Sửa giới hạn 5 tệp mỗi lượt có thể bị vượt khi model gọi song song (G-04): lỗi có sẵn, ngoài phạm vi.

## Task

| Mã | Việc | Chi tiết | Nghiệm thu | Trạng thái |
| --- | --- | --- | --- | --- |
| BR-S2-BE-01 | Tách `policy`, `repository` của `files` | Thêm `conversations/attachment_repository.py`; hằng số theo [03](../03-ban-do-file.md#files-và-conversations) | `turn_files` chỉ do `AttachmentRepository` ghi | ☐ |
| BR-S2-BE-02 | Đổi tên phần dựng nội dung | `model_input.py` thành `rendering.py`, `generated.py` thành `generation.py` | `test_rendering.py` xanh | ☐ |
| BR-S2-BE-03 | Bề mặt công khai của `FileService` | `own_uploads`, `by_ids`, `download_link`, `record`, `reserve_copy`, `put_generated`, `discard` ([04](../04-thiet-ke-chi-tiet.md#files)) | Hàm tham gia transaction không commit | ☐ |
| BR-S2-BE-04 | Đính kèm của chat | `conversations/attachments.py`; route tải về chuyển sang, giữ tag `Files` | `operationId` vẫn là `files_download_file` | ☐ |
| BR-S2-BE-05 | `transcripts` | `conversations/transcripts.py`; `WorkspaceService.personal_context` | `start_copy`, `finish_copy` đúng thứ tự trigger `guard_copy_scope` đòi | ☐ |
| BR-S2-BE-06 | `shares` dùng bề mặt công khai | Bảng thay thế ở [04](../04-thiet-ke-chi-tiet.md#shares) | `tests/api/shares` xanh; mã lỗi không đổi | ☐ |
| BR-S2-QA-01 | Đo ranh giới | Thêm luật `khong-vong` | Tach còn khoảng 55 lỗi; 7 luật đạt | ☐ |
| BR-S2-DOC-01 | Đóng sprint | Tổng kết, bảng theo dõi, rủi ro | Definition of Done | ☐ |

**Migration**: không.

## Kịch bản nghiệm thu

1. **Alice** đính kèm file vào câu hỏi rồi tải về; **Bob**, cùng tổ chức nhưng không tham gia chat, gọi cùng địa chỉ.
   - Alice nhận link; Bob nhận 404.
2. **Alice** chia sẻ chat có file; **Bob** sao chép về.
   - Bob có chat và file của riêng mình; xóa bản gốc không ảnh hưởng bản sao.
3. **Agent** tạo file nhưng bước ghi database lỗi.
   - Object đã lưu bị xóa, không còn dòng nào trỏ tới file không tồn tại.

## Rủi ro riêng

Sprint có logic mới duy nhất, cần đọc kỹ khi review (RR-25):

- thứ tự lưu byte rồi mới ghi dòng trong `save_generated`;
- kiểm tra quyền trong `AttachmentService.download`, vì `FileService.download_link` không kiểm tra;
- `CopyService` vẫn commit đúng các điểm cũ.

## Tổng kết
