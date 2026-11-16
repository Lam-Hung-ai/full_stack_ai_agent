# Sprint 14: Làm sạch backend theo AGENTS.md

| | |
| --- | --- |
| Thời gian | 19/11 – 23/11/2026 (dự kiến) |
| Nhánh | `main` (QD-36) |
| Phụ thuộc | S13 |
| Ước lượng | 3 nc |
| Mốc | M-F |
| Use case | Không (chất lượng code, bảo mật) |
| Câu hỏi phải chốt trước | Không |

Nguồn hr-ai: `250e6316` (S15 của hr-ai), `7a7e1bd1` (S17 của hr-ai: tách `conversations/turns.py`).

## Mục tiêu

1. `conversations/service.py` (941 dòng) chỉ còn hội thoại; mọi việc của lượt (gửi, sửa, tạo lại, trả lời, dừng, tiếp tục, dựng input cho runner) ở `conversations/turns.py`.
2. Ghi hội thoại an toàn thêm một lớp: `update`, `soft_delete` của repository lọc cả `owner_user_id`; tải tệp tự kiểm chủ hội thoại trong service.
3. Log có dạng sự kiện `chat.<việc>` với ngữ cảnh trong `extra`, không ghi nội dung chat hay tin nhắn Redis lạ.
4. Việc chạy nền sau commit (đặt tên chat) đi qua một chỗ chung và được chờ khi tắt máy.
5. Tuỳ chọn che nội dung trace Langfuse, chỉ gửi số liệu.

## Không làm

- Đổi hành vi API (trừ log). Route, thân request, mã lỗi giữ nguyên.
- Khung tool (S15).

## Task

| Mã | Việc | Chi tiết | Nc | Nghiệm thu | Trạng thái |
| --- | --- | --- | --- | --- | --- |
| CH-S14-DOC-01 | Bắt đầu sprint | Ghi `BẮT ĐẦU`; rà rủi ro | 0,1 | Dòng thời gian có dòng bắt đầu | ☑ |
| CH-S14-BE-01 | Tách `TurnService` | Chuyển `TurnService` và phần lượt sang `conversations/turns.py` theo hr-ai; router gọi thẳng; `service.py` giữ `ConversationService`, `require_owned` | 1 | Toàn bộ test `conversations`, `ai` xanh, không sửa test ngoài import | ☑ |
| CH-S14-BE-02 | Ghi theo chủ | `ConversationRepository.update`, `soft_delete` nhận `owner_user_id`; `FileService.download` (và URL tệp) gọi `ConversationService.require_owned`, router không tự kiểm | 0,4 | Test: id hội thoại của người khác → 404; tải tệp của hội thoại người khác → 404 | ☑ |
| CH-S14-BE-03 | Log sự kiện | Đổi các dòng log của `ai`, `conversations`, `files`, `shares`, `llm` sang `chat.<việc>` + `extra` (`assistant_id`, `conversation_id`…); `chat.turn_ended` không lồng `fields`; tin nhắn dừng sai định dạng chỉ log tên sự kiện | 0,5 | Test log của `turn_ended`; grep không còn chuỗi log dạng câu | ☑ |
| CH-S14-BE-04 | Việc nền sau commit | `common/background.py`: `spawn(coro)` giữ task, `drain()` chờ khi tắt máy (lifespan, sau runner); `titles.py` dùng nó thay `_pending` riêng | 0,4 | Test: tắt app chờ tên đang đặt; lỗi trong task chỉ log | ☑ |
| CH-S14-BE-05 | Che trace Langfuse | `LANGFUSE_MASK_CONTENT` (mặc định `true`): hook `mask` thay input, output, metadata bằng `[ẩn]`, giữ model, token, thời gian, trạng thái | 0,3 | Unit test `mask_content`; bật, tắt theo cấu hình | ☑ |
| CH-S14-QA-01 | Kiểm toàn bộ backend | `ruff`, `pyrefly`, `pytest` toàn bộ (sprint chạm nhiều module) | 0,2 | Xanh | ☑ |
| CH-S14-DOC-02 | Cập nhật tài liệu | `agent-chat-architecture.md` (vị trí `turns.py`), `van-hanh.md` (log `chat.*`, `LANGFUSE_MASK_CONTENT`) | 0,1 | — | ☑ |

**Migration**: không.

## Kịch bản nghiệm thu

1. **Người dùng A** gọi `PATCH`, `DELETE` hội thoại và tải tệp trong hội thoại của **người dùng B** (cùng workspace tổ chức).
   - 404, không đổi gì.
2. **Vận hành** gửi một câu hỏi rồi đọc log.
   - Có `chat.turn_ended` với `duration_ms`, token; không có nội dung câu hỏi.

## Rủi ro riêng

- Tách file lớn dễ làm sót import vòng. Giảm thiểu: tách nguyên khối, chạy toàn bộ test trước commit.

## Tổng kết

16/11/2026.

**Đã xong**: 7/7 task. Kịch bản 1 là `tests/security/test_conversation_privacy.py` (thành viên khác cùng tổ chức: PATCH, DELETE, tải tệp đều 404; repository từ chối ghi khi sai chủ); kịch bản 2 là `test_each_turn_logs_one_line_without_content` (sự kiện `chat.turn_ended`).

**Kiểm tra**: `ruff check`, `ruff format --check`, `pyrefly check` sạch; `pytest` toàn bộ 171 test xanh (thêm 3).

**Quyết định nhỏ** (QD-41, uỷ quyền): log giữ quy ước `extra={"fields": {...}}` của `app/common/logging.py`, chỉ đổi câu log thành tên sự kiện `chat.<việc>` (hr-ai dùng `extra` phẳng vì formatter của hr-ai khác).

**Thay đổi**: TD-025.

**Dời**: không.
