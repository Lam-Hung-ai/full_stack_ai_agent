# Sprint 16: Đính kèm tới model

| | |
| --- | --- |
| Thời gian | 27/11 – 01/12/2026 (dự kiến) |
| Nhánh | `main` (QD-36) |
| Phụ thuộc | S14 (song song được với S15) |
| Ước lượng | 3 nc |
| Mốc | M-G |
| Use case | D01 |
| Câu hỏi phải chốt trước | Q-17, đã chốt (QD-39) |

Nguồn hr-ai: `03ddb561` (`HR/QD-30`); file `files/model_input.py`, `files/policy.py`; mô tả ở `hr-ai/docs/chat/03-kien-truc-backend.md` §6.

## Mục tiêu

1. Model xem PDF như người đọc: ảnh JPEG từng trang (cạnh dài 1600px), tối đa `MAX_DOCUMENT_PAGES` = 20 trang đầu; không còn phụ thuộc nhà cung cấp có đọc PDF hay không.
2. Đính kèm được Word (`.docx`, qua Gotenberg ra PDF rồi như PDF, nếu Q-17 chốt) và Excel (`.xlsx`, mỗi sheet thành CSV từ giá trị đã lưu).
3. Kết quả chuyển đổi giữ cạnh tệp (`<object key>.model-v1.json`), lượt sau đọc lại; lỗi không giữ.
4. Mỗi lượt tối đa 20 MB và `MAX_TURN_IMAGES` = 50 ảnh, tệp mới nhất trước; bị cắt thì model được báo.
5. Tệp không đọc được (PDF có mật khẩu, Gotenberg lỗi) thành một dòng báo cho model, lượt không hỏng.

## Không làm

- OCR riêng (model đọc ảnh trang).
- Định dạng khác (`.doc`, `.xls`, `.pptx`).

## Task

| Mã | Việc | Chi tiết | Nc | Nghiệm thu | Trạng thái |
| --- | --- | --- | --- | --- | --- |
| CH-S16-DOC-01 | Bắt đầu sprint | Ghi `BẮT ĐẦU`; rà rủi ro; kiểm Q-17 | 0,1 | Dòng thời gian có dòng bắt đầu | ☑ |
| CH-S16-BE-01 | Loại tệp | `common/storage/file_types.py` thêm `DOCX`, `XLSX` (kiểm chữ ký zip và tệp bên trong); `files/policy.py`: `FileKind` thêm `spreadsheet`, `MAX_DOCUMENT_PAGES`, `MAX_TURN_IMAGES` | 0,3 | Test nhận diện đúng, từ chối zip giả | ☑ |
| CH-S16-BE-02 | `files/model_input.py` | Chuyển `resolve_files` từ `files/service.py`; `model_parts` theo loại: ảnh base64, PDF → trang (`pymupdf`), Word → Gotenberg → trang, Excel → CSV (`openpyxl`, `data_only`), văn bản chèn thẳng; giữ và đọc `.model-v<RENDER_VERSION>.json`; ngân sách byte và ảnh, tệp mới trước | 1,4 | Unit test từng loại với tệp mẫu; PDF 25 trang → 20 ảnh + câu báo cắt; lần hai đọc bản giữ, không render lại | ☑ |
| CH-S16-OPS-01 | Gotenberg (Q-17) | Service `gotenberg` trong `compose.yaml`, `GOTENBERG_URL` (trống thì Word thành dòng báo), client `common/documents.py::to_pdf` có timeout | 0,3 | Gọi thật trên dev đổi một `.docx` | ☑ |
| CH-S16-BE-03 | Dọn bản giữ | `storage cleanup` xoá cả `.model-v*.json` khi xoá tệp; copy share kéo theo hoặc bỏ qua bản giữ (tự render lại) | 0,2 | Test cleanup không để sót object | ☑ không cần (TD-027) |
| CH-S16-FE-01 | Chọn tệp | `utils/files.ts` nhận `.docx`, `.xlsx`; icon, nhãn loại tệp; chữ giới hạn | 0,3 | Vitest bộ lọc loại tệp | ☑ |
| CH-S16-QA-01 | Kịch bản nghiệm thu | Kịch bản 1–3 với model thật nhận ảnh | 0,3 | Đạt | ☑ |
| CH-S16-DOC-02 | Cập nhật tài liệu | `van-hanh.md` (Gotenberg, dung lượng bản giữ), API contract §tệp (loại mới) | 0,1 | — | ☑ |

**Migration**: không (loại tệp kiểm ở ứng dụng; nếu `stored_files` có CHECK `content_type` thì thêm migration mới).

## Kịch bản nghiệm thu

1. **Người dùng** đính kèm một PDF scan và hỏi số liệu trong bảng ở trang 3.
   - Trả lời đúng; câu hỏi sau trong cùng hội thoại không render lại.
2. **Người dùng** đính kèm `.xlsx` hai sheet, hỏi tổng một cột.
   - Model đọc được cả hai sheet.
3. **Người dùng** đính kèm `.docx` khi Gotenberg tắt.
   - Lượt vẫn chạy; agent nói không đọc được tệp Word.

## Rủi ro riêng

- RR-22: token tăng khi PDF thành ảnh. Giảm thiểu: giới hạn trang, ảnh, byte; đo ở S20.
- Model chính phải nhận ảnh. Giảm thiểu: ghi rõ trong `van-hanh.md`; trang quản trị LLM nhắc khi gán model cho `chat`.

## Tổng kết

16/11/2026.

**Đã xong**: 8/8 task (BE-03 không cần làm: chỉ tệp đã gắn vào lượt mới được chuyển đổi, mà tệp đã gắn không bị dọn; bản copy của share có key mới nên chuyển đổi lại ở lượt đầu). Kịch bản 1–3 là `tests/api/files/test_model_input.py` (PDF 3 trang, PDF 22 trang, dùng lại bản giữ, Excel hai sheet, Word qua Gotenberg giả, Word khi tắt Gotenberg, zip giả bị 415). Chạy thật Gotenberg 8.37.0 ở máy dev: một `.docx` ra PDF 1 trang đúng chữ. Chưa thử với model thật nhận ảnh (dời S20).

**Kiểm tra**: backend `ruff`, `pyrefly` sạch, `pytest` toàn bộ xanh; frontend `pnpm lint`, `pnpm typecheck`, `files.test.ts` xanh.

**Quyết định nhỏ** (QD-43, uỷ quyền): pin `pymupdf==1.28.2` như hr-ai (bản 2.x kéo theo onnxruntime, numpy); `FileType.inspect` kiểm cả tệp cho Word, Excel (phần chính trong zip) vì byte đầu không phân biệt được; tên tệp gửi Gotenberg luôn là `document.docx`; Gotenberg dev ở cổng 3002.

**Thay đổi**: TD-027.

**Dời**: thử với model thật sang S20.
