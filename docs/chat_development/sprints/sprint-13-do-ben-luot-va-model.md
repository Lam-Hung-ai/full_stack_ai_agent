# Sprint 13: Độ bền lượt, model và sửa lỗi đã biết

| | |
| --- | --- |
| Thời gian | 16/11 – 18/11/2026 (dự kiến) |
| Nhánh | `main` (QD-36) |
| Phụ thuộc | S12 |
| Ước lượng | 2,5 nc |
| Mốc | — (M-F sau S14) |
| Use case | C01, C03 (vận hành lượt) |
| Câu hỏi phải chốt trước | Q-15, đã chốt (QD-37) |

Nguồn hr-ai: `241a57a7` (lỗi `HR/L-13`, `HR/L-14`), `727ba47b`, `d0a94369`, `36c38f91` (`HR/QD-31`), `15454400` (`HR/QD-32`), `1f32246f`, `d59bacf1`.

## Mục tiêu

1. Model hay Redis treo không giữ chỗ chạy: cả lượt có trần `TURN_TIMEOUT_SECONDS`, mỗi lần gọi model có `MODEL_TIMEOUT_SECONDS` và không tự thử lại trong client, Redis có timeout kết nối.
2. Model hỏng thì chuyển ngay model dự phòng kế tiếp, và các lần gọi sau trong cùng lượt bỏ qua model đó.
3. Model chỉ cấu hình ở `/admin/llm` (nếu Q-15 chốt như đề xuất); chưa gán model thì gửi câu hỏi trả 503 `model_not_configured`, không lưu gì.
4. Mở app qua HTTP (IP nội bộ): sao chép câu trả lời, chép link chia sẻ, đính kèm tệp đều chạy; Ctrl+K không văng lỗi khi trình duyệt tự điền.

## Không làm

- Tách `TurnService` (S14).
- Đổi khung tool, `get_current_time` (S15).

## Task

| Mã | Việc | Chi tiết | Nc | Nghiệm thu | Trạng thái |
| --- | --- | --- | --- | --- | --- |
| CH-S13-DOC-01 | Bắt đầu sprint | Ghi `BẮT ĐẦU`; rà rủi ro; kiểm Q-15 đã chốt | 0,1 | Dòng thời gian có dòng bắt đầu | ☑ |
| CH-S13-BE-01 | Trần thời gian lượt | `TURN_TIMEOUT_SECONDS` (600) trong `config/settings.py`; `runtime/runner.py` bọc phần chạy bằng `asyncio.timeout` cùng `self._slots`; quá trần thì lượt `failed`, giữ phần đã có, trả chỗ chạy. Redis `socket_connect_timeout` 5 giây (`common/redis.py`) | 0,4 | Test: model giả treo → lượt `failed` sau trần (đặt trần nhỏ trong test), slot được trả | ☑ |
| CH-S13-BE-02 | Timeout model, không retry | `llm/catalog.py::init_model`: `timeout` tính **giây** ở mọi chỗ (`MODEL_TIMEOUT_SECONDS`, mặc định 30, hoặc tham số `timeout` của model ở `/admin/llm`); chỉ ở đây đổi sang mili giây cho OpenRouter; `max_retries=0` mặc định, tham số của model được ưu tiên | 0,3 | Unit test: OpenRouter nhận ms, provider khác nhận giây; `max_retries` mặc định 0, tham số model đè được | ☑ |
| CH-S13-BE-03 | Dự phòng theo lượt | `ai/models/fallback.py::TurnModelFallback` thay `ModelFallbackMiddleware`; `TurnContext.failed_models`; model đã hỏng không được gọi lại trong lượt (trừ model cuối); không nuốt `GraphBubbleUp`; log `chat.model_failed` (vị trí, tên lỗi) | 0,4 | Test: model 1 lỗi ở lần gọi đầu → lần gọi sau tool chạy thẳng model 2; interrupt vẫn đi qua | ☑ |
| CH-S13-BE-04 | Model chỉ trong DB (Q-15) | Bỏ `OPENROUTER_*` khỏi settings, `.env.example`, `ai/models/openrouter.py`; `ModelNotConfigured`, `models.ready(chain)`; gửi, sửa, tạo lại trả 503 `model_not_configured` **trước** khi ghi gì; `AGENT_FAKE_MODEL` vẫn chạy. Model đặt tên: mọi model của mục đích `title` nối bằng `with_fallbacks`, `max_tokens=512` (40 token bị phần suy luận dùng hết); chưa gán thì giữ tên dòng đầu | 0,5 | Test API: chưa gán model → 503, không có dòng `turns` mới; gán xong chạy được; tên chat khi chưa gán `title` | ☑ |
| CH-S13-FE-01 | Mã lỗi mới | Thông báo tiếng Việt cho `model_not_configured` (gợi ý superuser vào Quản trị LLM) | 0,1 | Vitest bảng mã lỗi | ☑ |
| CH-S13-FE-02 | Chạy được qua HTTP | `lib/clipboard.ts::copyText` (`navigator.clipboard` khi secure context, không thì `execCommand` trên textarea trong dialog đang mở) cho `copy-action.tsx`, `share-dialog.tsx`, code block; `newRequestId()` thay `crypto.randomUUID` ở `use-attachments.ts`; ESLint `no-restricted-properties` chặn `crypto.randomUUID`, `navigator.clipboard` (trừ `lib/clipboard.ts`) | 0,3 | Vitest `copyText` hai nhánh; `pnpm lint` chặn khi thêm lại | ☑ |
| CH-S13-FE-03 | Ctrl+K khi tự điền | `utils/sidebar.ts::isSearchShortcut` kiểm `key` là chuỗi | 0,1 | Vitest sự kiện không có `key` | ☑ |
| CH-S13-QA-01 | Kịch bản nghiệm thu | Chạy kịch bản 1–4 | 0,2 | Đạt | ☑ bằng test tự động; chạy tay trên trình duyệt dời S20 (TD-024) |
| CH-S13-DOC-02 | Cập nhật tài liệu | `van-hanh.md` (biến mới, bỏ `OPENROUTER_*`, cách gán model trước lần đầu), API contract (503 `model_not_configured`) | 0,1 | — | ☑ |

**Migration**: không.

## Kịch bản nghiệm thu

1. **Superuser** gán cho `chat` hai model: model 1 có `base_url` trỏ tới cổng không trả lời.
   - Câu hỏi được trả lời bằng model 2 sau khoảng `MODEL_TIMEOUT_SECONDS`; lượt có tool chỉ chờ model 1 một lần.
2. **Superuser** gỡ hết model của `chat`; **người dùng** gửi câu hỏi.
   - Báo chưa cấu hình model; không có lượt treo trong lịch sử.
3. **Người dùng** mở app qua `http://<IP máy>:3000`, sao chép câu trả lời, chép link chia sẻ, đính kèm tệp.
   - Cả ba chạy.
4. **Người dùng** ở `/admin/llm` để trình duyệt tự điền ô API key.
   - Console không có lỗi.

## Rủi ro riêng

- Bỏ `OPENROUTER_*` làm môi trường đang chạy mất model nếu chưa gán trong DB. Giảm thiểu: ghi bước gán model vào `van-hanh.md`, 503 nói rõ lý do.

## Tổng kết

16/11/2026.

**Đã xong**: 10/10 task. Kịch bản 1, 2 kiểm bằng test API (`test_model_fallback.py`, `test_runtime.py`), kịch bản 3, 4 bằng Vitest (`clipboard.test.ts`, `random-id.test.ts`, `sidebar.test.ts`) và luật ESLint; chưa chạy tay trên trình duyệt (dời S20).

**Kiểm tra**: backend `ruff check`, `ruff format --check`, `pyrefly check` sạch, `pytest` toàn bộ 168 test xanh (thêm 5); frontend `pnpm lint`, `pnpm typecheck`, `pnpm test` 23 file xanh.

**Ghi chú**:
- Chạy `pytest` với file trong `tests/unit` đứng **trước** `tests/api` trong cùng process thì fixture `pg` báo lỗi (`app.database.session` đã được nạp); có từ trước S13, thứ tự mặc định không gặp. Ghi L-33.
- Môi trường dev đang dùng `OPENROUTER_*` trong `backend/.env`: từ S13 phải gán model ở `/admin/llm` thì chat mới trả lời.

**Thay đổi**: TD-024.

**Dời**: chạy tay kịch bản trên trình duyệt sang S20.
