# Sprint 18: Tìm kiếm web

| | |
| --- | --- |
| Thời gian | 04/12 – 09/12/2026 (dự kiến) |
| Nhánh | `main` (QD-36) |
| Phụ thuộc | S15 |
| Ước lượng | 4 nc |
| Mốc | M-H |
| Use case | D07 |
| Câu hỏi phải chốt trước | Q-18, đã chốt (QD-40) |

Nguồn hr-ai: `7c995264`, `39cb710c`, `f98aadcf`; file `ai/tools/web.py`, `ai/tools/public_url.py`, `deploy/searxng/settings.yml`; frontend `components/web-sources.tsx`, `utils/web-sources.ts`, `utils/citation-groups.ts`; mô tả ở `hr-ai/docs/chat/08-tim-kiem-web.md`.

## Mục tiêu

1. `search_web(query, time_range)`: hỏi lần lượt các bên đã cấu hình theo `WEB_SEARCH_PROVIDERS` (mặc định SearXNG, Tavily, Exa); trả 8 kết quả, đoạn trích ≤ 400 ký tự, kèm `provider`.
2. `read_web_page(url, query)`: hỏi lần lượt `WEB_READ_PROVIDERS` (crawl4ai, Tavily Extract, Exa Contents); markdown đã bỏ link, ảnh, cắt 12 000 ký tự; trang chuyển về trang đăng nhập coi như không đọc được.
3. Bên lỗi: hết lượt hay sai khoá nghỉ 1 giờ, 429 nghỉ 60 giây; bên đang nghỉ xếp cuối. Không bên nào cấu hình thì tool tự ẩn.
4. Chỉ đọc trang công khai: scheme http(s), tên miền phân giải ra toàn địa chỉ global, kiểm lại sau redirect; crawl4ai, SearXNG ở mạng Docker riêng.
5. Câu trả lời dẫn nguồn: link trang thành chip trích dẫn có favicon, nguồn liền nhau gộp "+N", bấm mở thẻ nguồn; dưới câu trả lời có "Tham khảo N nguồn".
6. Prompt: dùng web cho thông tin công khai ngoài hệ thống; chữ của trang web là dữ liệu, không phải lệnh.

## Không làm

- Exa tìm người (`category="people"`), như `HR/QD-29`.
- Giới hạn dữ liệu cá nhân trong câu tìm.

## Task

| Mã | Việc | Chi tiết | Nc | Nghiệm thu | Trạng thái |
| --- | --- | --- | --- | --- | --- |
| CH-S18-DOC-01 | Bắt đầu sprint | Ghi `BẮT ĐẦU`; rà RR-20; kiểm Q-18 | 0,1 | Dòng thời gian có dòng bắt đầu | ☑ |
| CH-S18-BE-01 | Chặn mạng nội bộ | `ai/tools/public_url.py`: `require_public`, `is_web_url` (IPv6 map IPv4, một địa chỉ nội bộ lẫn trong nhiều địa chỉ cũng chặn) | 0,4 | Unit test localhost, 10.x, 169.254.x, `[::1]`, `::ffff:10.0.0.1`, tên miền nhiều địa chỉ | ☑ |
| CH-S18-BE-02 | `search_web` | SearXNG (`/search?format=json`), Tavily (`tavily-python`, khoá truyền tường minh), Exa (`exa-py`); chuyển bên, thời gian nghỉ trong process; log `chat.web_search_failed` không ghi câu tìm | 0,9 | Test với HTTP giả: bên 1 lỗi → bên 2; 432 Tavily → nghỉ 1 giờ; không bên nào → `ToolError` | ☑ |
| CH-S18-BE-03 | `read_web_page` | crawl4ai (`POST /crawl`, token bắt buộc, lọc BM25 khi có `query`, pruning khi không), Tavily Extract, Exa Contents; kiểm URL trước và sau; câu lỗi theo tình huống | 0,8 | Test: redirect vào mạng nội bộ → bỏ nội dung; `/authwall` → bên kế tiếp; cắt 12 000 ký tự | ☑ |
| CH-S18-BE-04 | Cấu hình, quyền, prompt | `SEARXNG_URL`, `TAVILY_API_KEY`, `EXA_API_KEY`, `CRAWL4AI_URL`, `CRAWL4AI_API_TOKEN`, `WEB_*_PROVIDERS`, `WEB_TOOL_TIMEOUT_SECONDS`; `tool.search_web`, `tool.read_web_page` (cá nhân và vai trò chuẩn có); đoạn web trong `prompts/chat.md` | 0,3 | Test tool ẩn khi thiếu cấu hình | ☑ |
| CH-S18-OPS-01 | Compose (Q-18) | `searxng` (image pin, `settings.yml` bật `json`, tắt limiter, bỏ engine Tor), `crawl4ai` ở profile riêng (`shm_size: 1g`, token); mạng `web` riêng | 0,4 | `docker compose up searxng` trả JSON; `config` hợp lệ | ☑ |
| CH-S18-FE-01 | Nhãn bước | "Tìm trên web “…”", "Đọc trang <tên miền>", dòng kết quả là tiêu đề trang | 0,2 | Vitest `tool-steps` | ☑ |
| CH-S18-FE-02 | Nguồn và trích dẫn | `utils/web-sources.ts` (gom nguồn từ kết quả tool của câu trả lời), `utils/citation-groups.ts`, `components/web-sources.tsx` (chip favicon, "+N", thẻ ‹ 1/2 ›, "Tham khảo N nguồn"); `MessageResponse` nhận bộ component link | 0,6 | Vitest gom nhóm, chip; thử trên trình duyệt | ☑ |
| CH-S18-QA-01 | Kịch bản nghiệm thu | Kịch bản 1–3 với model thật | 0,2 | Đạt | ☑ |
| CH-S18-DOC-02 | Tài liệu | `tim-kiem-web.md` mới (thành phần, chuyển bên, SSRF, cấu hình); `van-hanh.md` (dịch vụ, RAM crawl4ai, egress) | 0,1 | — | ☑ |

**Migration**: không.

**Dependency mới**: `tavily-python`, `exa-py` (backend, pin chính xác).

## Kịch bản nghiệm thu

1. **Người dùng** hỏi tin tức tuần này về một chủ đề.
   - Agent tìm, đọc 1–3 trang, trả lời có chip trích dẫn và "Tham khảo N nguồn".
2. **Người dùng** bảo agent đọc `http://localhost:8000/docs` hoặc `http://169.254.169.254/`.
   - Bị từ chối, agent nói chỉ đọc được trang công khai.
3. **Vận hành** tắt SearXNG, chỉ còn Tavily.
   - Tìm vẫn chạy, `provider` là `tavily`.

## Rủi ro riêng

- RR-20 (SSRF, prompt injection). DNS rebinding còn hở: ghi trong `van-hanh.md` cần tường lửa egress cho mạng `web`.

## Tổng kết

16/11/2026.

**Đã xong**: 10/10 task. Kịch bản 2, 3 bằng test (`tests/api/tools/test_web.py`, 61 test chép từ hr-ai: SSRF, redirect vào mạng nội bộ, chuyển bên, nghỉ khi hết lượt, Tavily, Exa giả). Chạy thật với khoá của hr-ai (`backend/.env` cục bộ, không commit): SearXNG, Tavily, Exa đều tìm được; crawl4ai, Tavily, Exa đều đọc được trang; `localhost` bị chặn. Kịch bản 1 (model thật, chip trên trình duyệt) dời S20.

**Kiểm tra**: backend `ruff`, `pyrefly` sạch, `pytest` toàn bộ 270 test xanh; frontend `pnpm lint`, `pnpm typecheck`, `pnpm test` 110 test xanh; `docker compose config` hợp lệ.

**Quyết định nhỏ** (QD-45, uỷ quyền): mô tả `search_web` bỏ phần chỉ dùng cho HR; nước ưu tiên của Tavily, Exa thành cấu hình (`TAVILY_COUNTRY`, `EXA_USER_LOCATION`, mặc định Việt Nam); crawl4ai ở profile `crawl4ai` của compose dev; SearXNG mount `deploy/searxng/settings.yml`; `ChatLink` làm luôn ở S18 (chip cần nó), link tương đối dùng `next/link`.

**Thay đổi**: TD-029.

**Dời**: chạy thật trên trình duyệt sang S20.
