# Sprint 19: Trải nghiệm chat

| | |
| --- | --- |
| Thời gian | 10/12 – 14/12/2026 (dự kiến) |
| Nhánh | `main` (QD-36) |
| Phụ thuộc | S15, S18 |
| Ước lượng | 2,5 nc |
| Mốc | M-H |
| Use case | D01, D06 |
| Câu hỏi phải chốt trước | Không |

Nguồn hr-ai: `9f4a3eac`, `bc2bf7c5` (kéo thả), `features/chat/components/chat-link.tsx`, `components/tool-cards/index.ts`, `components/chat-messages.tsx`; mô tả ở `hr-ai/docs/chat/04-frontend.md` §1, §5.

## Mục tiêu

1. Kéo **tệp** vào bất cứ đâu trong cửa sổ chat thì hiện lớp phủ (kính mờ, thẻ tệp, chữ "Thả tệp vào đây", loại tệp và giới hạn); thả là đính kèm qua luồng presigned. Đã đủ số tệp thì báo và không nhận thêm. Kéo chữ không bật lớp phủ.
2. Link tương đối trong câu trả lời (bắt đầu bằng `/`) chuyển trang bằng router, không tải lại; link ngoài giữ hộp xác nhận của streamdown; chip trích dẫn của S18 giữ nguyên.
3. Cơ chế `TOOL_CARDS`: tool có thể khai một thẻ kết quả hiện ngoài phần gập của khối làm việc; dùng thử cho `create_file` (thẻ tệp) nếu hợp.

## Không làm

- Khung chat ghim cạnh trang khác (hr-ai QD-17): base là ứng dụng chat riêng.
- Thẻ nghiệp vụ HR (`CandidateFilterCard`, `DraftCard`).

## Task

| Mã | Việc | Chi tiết | Nc | Nghiệm thu | Trạng thái |
| --- | --- | --- | --- | --- | --- |
| CH-S19-DOC-01 | Bắt đầu sprint | Ghi `BẮT ĐẦU`; rà rủi ro | 0,1 | Dòng thời gian có dòng bắt đầu | ☑ |
| CH-S19-FE-01 | Kéo thả cả cửa sổ | `components/chat-drop-zone.tsx`: `useFileDrop` (chỉ khi `dataTransfer.types` có `Files`, đếm `dragenter`/`dragleave`, tắt khi `drop`, rời vùng, `dragend`), `ChatDropOverlay`; nghe pha capture và chặn `drop`; kiểu `.chat-drop-*` theo màu của base, giảm chuyển động thì đứng yên; gọi từ `ChatComposer` | 1 | Vitest hook (đếm, loại kéo, đủ tệp); thử trình duyệt kéo một và nhiều tệp | ☑ |
| CH-S19-FE-02 | Link trong câu trả lời | `components/chat-link.tsx`, `CHAT_RESPONSE_COMPONENTS` cho `MessageResponse`; link `/…` dùng `router.push`, link ngoài giữ hành vi streamdown, link nguồn web giao cho chip | 0,5 | Vitest phân loại link; thử trình duyệt | ☑ |
| CH-S19-FE-03 | Thẻ kết quả tool | `components/tool-cards/index.ts` (`TOOL_CARDS: Record<tên tool, Component>`), `chat-messages.tsx` hiện thẻ khi bước thành công; kết quả lỗi không có thẻ | 0,5 | Vitest: tool có thẻ hiện thẻ, lỗi không hiện | ☑ |
| CH-S19-QA-01 | Kịch bản nghiệm thu | Kịch bản 1–3; rộng 360px, bàn phím | 0,3 | Đạt | ☑ |
| CH-S19-DOC-02 | Tài liệu | `hien-thi-lam-viec-agent.md` (thẻ kết quả), README frontend nếu có | 0,1 | — | ☑ |

**Migration**: không.

## Kịch bản nghiệm thu

1. **Người dùng** kéo 3 ảnh từ máy vào giữa danh sách tin nhắn.
   - Lớp phủ hiện; thả xong 3 tệp vào ô soạn; trình duyệt không mở ảnh.
2. **Người dùng** kéo một đoạn chữ trong trang.
   - Không có lớp phủ.
3. **Người dùng** nhận câu trả lời có link `/c/<id>` và link ngoài.
   - Link trong chuyển trang không tải lại; link ngoài hỏi trước khi mở.

## Rủi ro riêng

- Lớp phủ chặn `drop` toàn cửa sổ có thể giành tệp của vùng thả khác. Giảm thiểu: chỉ bật trong trang chat.

## Tổng kết

16/11/2026.

**Đã xong**: 6/6 task. FE-02 (`ChatLink`) đã làm ở S18 cùng chip trích dẫn (TD-029); S19 thêm test. Kịch bản 1–3 bằng Vitest: `chat-drop-zone.test.tsx` (thả ở bất cứ đâu, lớp phủ chỉ khi kéo tệp, đếm `dragenter`/`dragleave`, `dragend`, đủ 10 tệp), `chat-link.test.tsx` (link trong app, chip trích dẫn), `work-steps.test.tsx` (`toolCards`). Chưa thử tay trên trình duyệt (dời S20).

**Kiểm tra**: frontend `pnpm lint`, `pnpm typecheck` sạch, `pnpm test` 27 file, 119 test xanh.

**Quyết định nhỏ** (QD-46, uỷ quyền): `TOOL_CARDS` để trống (chưa công cụ nào cần thẻ; tệp `create_file` đã có thẻ tệp riêng); màu nhấn của lớp phủ là biến `--chat-drop-accent` (tím) vì base không có `--auth-accent` của hr-ai; giữ `CHAT_DROP_ZONE` cho trường hợp chat nằm cạnh trang khác.

**Thay đổi**: TD-030.

**Dời**: thử tay trên trình duyệt sang S20.
