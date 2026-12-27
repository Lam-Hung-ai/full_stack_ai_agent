# Sprint 2: File, đính kèm, chia sẻ

| | |
| --- | --- |
| Bắt đầu | 27/12/2026 |
| Kết thúc | 27/12/2026 |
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
| BR-S2-BE-01 | Tách `policy`, `repository` của `files` | Thêm `conversations/attachment_repository.py`; hằng số theo [03](../03-ban-do-file.md#files-và-conversations) | `turn_files` chỉ do `AttachmentRepository` ghi | ☑ |
| BR-S2-BE-02 | Đổi tên phần dựng nội dung | `model_input.py` thành `rendering.py`, `generated.py` thành `generation.py` | `test_rendering.py` xanh | ☑ |
| BR-S2-BE-03 | Bề mặt công khai của `FileService` | `own_uploads`, `by_ids`, `download_link`, `record`, `reserve_copy`, `put_generated`, `discard` ([04](../04-thiet-ke-chi-tiet.md#files)) | Hàm tham gia transaction không commit | ☑ |
| BR-S2-BE-04 | Đính kèm của chat | `conversations/attachments.py`; route tải về chuyển sang, giữ tag `Files` | `operationId` vẫn là `files_download_file` | ☑ |
| BR-S2-BE-05 | `transcripts` | `conversations/transcripts.py`; `WorkspaceService.personal_context` | `start_copy`, `finish_copy` đúng thứ tự trigger `guard_copy_scope` đòi | ☑ |
| BR-S2-BE-06 | `shares` dùng bề mặt công khai | Bảng thay thế ở [04](../04-thiet-ke-chi-tiet.md#shares) | `tests/api/shares` xanh; mã lỗi không đổi | ☑ |
| BR-S2-QA-01 | Đo ranh giới | Thêm luật `khong-vong` | Tach còn khoảng 55 lỗi; 7 luật đạt | ☑ |
| BR-S2-DOC-01 | Đóng sprint | Tổng kết, bảng theo dõi, rủi ro | Definition of Done | ☑ |

**Migration**: không.

## Kịch bản nghiệm thu

1. **Alice** đính kèm file vào câu hỏi rồi tải về; **Bob**, cùng tổ chức nhưng không tham gia chat, gọi cùng địa chỉ.
   - Alice nhận link; Bob nhận 404.
2. **Alice** chia sẻ chat có file; **Bob** sao chép về.
   - Bob có chat và file của riêng mình, mã và object mới.
3. **Agent** tạo file nhưng bước ghi database lỗi.
   - Object đã lưu bị xóa, không còn dòng nào trỏ tới file không tồn tại.

## Rủi ro riêng

Sprint có logic mới duy nhất, cần đọc kỹ khi review (RR-25):

- thứ tự lưu byte rồi mới ghi dòng trong `save_generated`;
- kiểm tra quyền trong `AttachmentService.download`, vì `FileService.download_link` không kiểm tra;
- `CopyService` vẫn commit đúng các điểm cũ.

## Tổng kết

**Đã xong**: 8/8 task. Hết vòng `conversations ↔ files`; `shares` không còn cầm repository của module khác.

| Kiểm tra | Kết quả |
| --- | --- |
| `gate.sh full` trên bản clone | `ĐẠT: commit a062ae1, 0 file chưa commit` |
| Test | 415 xanh. Không sửa assert nào của test cũ |
| OpenAPI | Giống từng byte; `operationId` vẫn là `files_download_file` |
| Tach, import-linter | 55 lỗi; 7/10 luật đạt, đúng mục tiêu |

**Thử phá có chủ đích.** Vì đây là sprint rủi ro nhất, 11 điều kiện về quyền và dữ liệu được lần lượt bỏ đi trên bản sao để xem test có đỏ không. Kết quả
lộ ra ba điều kiện **không test nào canh**, có từ trước refactor (L-51). Đã viết test cho cả ba; giờ bỏ điều kiện nào cũng đỏ.

**Khác biệt hành vi**: chỉ một chỗ, đã ghi ở [04](../04-thiet-ke-chi-tiet.md#khác-biệt-hành-vi): agent tạo tệp mà vừa quá hạn mức vừa sai định dạng thì
nhận câu báo hạn mức trước.

**Commit**: `e5b6d29` (test trước khi sửa), `3054cc7` (S2a), `4bb2823` (S2b), `a062ae1` (hai test còn thiếu).

**Dời**: không.
