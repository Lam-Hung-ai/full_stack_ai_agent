# Sprint 20: Đánh giá agent và tổng kết đợt

| | |
| --- | --- |
| Thời gian | 15/12 – 16/12/2026 (dự kiến) |
| Nhánh | `main` (QD-36) |
| Phụ thuộc | S16, S17, S19 |
| Ước lượng | 2 nc |
| Mốc | M-H |
| Use case | — (vận hành) |
| Câu hỏi phải chốt trước | Không |

Nguồn hr-ai: `514054e9`, `0dc22db3`; file `app/tools/chat_eval.py`, `chat_eval_questions.json`; số đo ở `hr-ai/docs/chat/06-van-hanh.md` §5.

## Mục tiêu

1. Lệnh `uv run python -m app.tools.chat_eval --base-url … --out …` chạy bộ câu hỏi mẫu trên backend thật với model đang gán: chấm gọi đúng tool, đúng tham số, link bịa, câu trả lời lẫn ngôn ngữ khác, từ chối đúng khi thiếu quyền; ghi token vào/ra, số lần gọi tool, thời gian. `--only` chạy vài câu.
2. Bộ câu hỏi chung cho base (giờ, tạo tệp, đọc PDF/Excel, skill, web, hỏi lại bằng `ask_user`, thiếu quyền), khoảng 20–30 câu.
3. Số đo đầu ghi vào `van-hanh.md`; đo tải lại với `loadtest`.
4. Kiểm toàn bộ backend, frontend, `pnpm build`; tài liệu khớp code; đóng đợt.

## Không làm

- Chấm chất lượng nội dung bằng model khác (LLM judge).

## Task

| Mã | Việc | Chi tiết | Nc | Nghiệm thu | Trạng thái |
| --- | --- | --- | --- | --- | --- |
| CH-S20-DOC-01 | Bắt đầu sprint | Ghi `BẮT ĐẦU`; rà toàn bộ rủi ro của đợt | 0,1 | Dòng thời gian có dòng bắt đầu | ☑ |
| CH-S20-BE-01 | `chat_eval` | `app/tools/chat_eval.py` theo hr-ai, bỏ luật riêng HR; tạo hội thoại dưới tài khoản thử theo vai trò, đọc lượt qua API, chấm bằng luật trong JSON (`expect_tools`, `forbid_tools`, `expect_args`, regex) | 0,6 | Unit test bộ chấm; chạy thật 3 câu | ☑ |
| CH-S20-BE-02 | Bộ câu hỏi | `app/tools/chat_eval_questions.json` + mục `about` mô tả dữ liệu cần có | 0,3 | Chạy đủ bộ với model đang dùng | ☑ |
| CH-S20-QA-01 | Đo và kiểm toàn bộ | `chat_eval` đủ bộ; `loadtest` 20 người × 2 lượt; `ruff`, `pyrefly`, `pytest` toàn bộ; `pnpm lint`, `typecheck`, `test`, `build` | 0,6 | Xanh; số đo ghi lại | ☑ |
| CH-S20-DOC-02 | Đóng đợt | `van-hanh.md` §đo; chấm lại use case D01, D07, T07; lịch sử cập nhật `ke-hoach-nang-cap.md`; rà RR-19 → RR-22 | 0,4 | Tài liệu khớp code | ☑ |

**Migration**: không.

## Kịch bản nghiệm thu

1. **Vận hành** chạy `chat_eval` với model đang gán.
   - Có tệp kết quả JSON và bảng tóm tắt; không câu nào lộ link bịa.
2. **Vận hành** chạy lại với `--only` một câu.
   - Chỉ câu đó chạy.

## Rủi ro riêng

- Model và kết quả web thay đổi theo ngày làm kết quả dao động. Giảm thiểu: ghi model, ngày; câu web đánh dấu cần Internet.

## Tổng kết

16/11/2026.

**Đã xong**: 5/5 task, và các phần chạy tay đã dời từ S13 → S19.

**Chạy thật** trên stack tạm (PostgreSQL dùng một lần cổng 55433 qua `dbmate up`, Redis DB 7, RustFS dev, Gotenberg, SearXNG, crawl4ai, Tavily, Exa của máy; backend 8100, frontend 3100; model `nvidia/nemotron-3.5-lightning:free`):
- `chat-eval` 16 câu: 11/16 rồi 13/16 sau khi sửa prompt (van-hanh.md §7). Lần đầu lộ ra model viết link giả tới tệp vừa tạo: sửa mô tả `create_file` và prompt (TD-031).
- Trình duyệt: đăng nhập, mở hội thoại có tìm web: chip trích dẫn có favicon, thẻ nguồn, "Tham khảo 8 nguồn" đúng. Lớp phủ kéo thả lúc đầu **không có kiểu**: luật CSS viết sau khối `@layer base` cuối `globals.css` không tới trang (L-35); dời lên trước là đúng.
- Đo tải 20 × 2 với model giả: 40/40, không lỗi.
- Model không nhận ảnh làm lượt có PDF lỗi (L-34, đã ghi trong van-hanh.md).

**Kiểm tra**: backend `ruff`, `pyrefly` sạch, `pytest` toàn bộ 274 test xanh (test không còn phụ thuộc `.env` của máy: fixture `pg` bỏ trống dịch vụ ngoài); frontend `pnpm lint`, `pnpm typecheck`, `pnpm test` 119 test, `pnpm build` xanh.

**Còn lại cho người dùng**: `next dev` tự chèn khối `nextjs-agent-rules` vào cuối `frontend/AGENTS.md` (thay đổi chưa commit, không thuộc đợt này); giữ, bỏ, hay đặt `agentRules: false` trong `next.config.ts` là việc người dùng chọn.

**Thay đổi**: TD-031.

**Dời**: không.
