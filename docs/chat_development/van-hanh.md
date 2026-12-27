# Vận hành chat

Tài liệu cho người triển khai và vận hành (S9). Biến môi trường đầy đủ ở `backend/.env.example`.

## 1. Dịch vụ cần có

| Dịch vụ | Dùng cho | Dev |
| --- | --- | --- |
| PostgreSQL 18 | Dữ liệu chat, checkpoint khi pause | `compose.yaml` (`postgres`) |
| Redis | Live view lượt đang chạy, stop qua process, rate limit | `compose.yaml` (`redis`) |
| S3-compatible | Tệp đính kèm | `compose.yaml` (`rustfs`) |
| SMTP | Lời mời, xác minh email, đặt lại mật khẩu | `compose.yaml` (`mailpit`, đọc ở :8025) |
| Langfuse (tuỳ chọn) | Trace, token, chi phí từng lượt | Đặt `LANGFUSE_*` |
| Gotenberg (tuỳ chọn) | Tệp Word đính kèm thành PDF cho model (S16) | `compose.yaml` (`gotenberg`, :3002) |
| SearXNG, crawl4ai (tuỳ chọn) | Tìm và đọc trang web (S18); Tavily, Exa dự phòng bằng khoá | `compose.yaml` (`searxng` :8888; `crawl4ai` profile `crawl4ai` :11235) |

## 2. Mỗi lần triển khai

```bash
cd backend
uv run db up                 # migration (dbmate)
uv run db checkpoints        # bảng của saver LangGraph
uv run iam sync-permissions  # danh mục quyền; owner nhận quyền mới (QD-24)
uv run storage setup         # bucket, CORS, hết hạn object tạm (lần đầu mỗi bucket)
```

Chạy hằng ngày (cron hoặc job lịch của nền tảng), mỗi lúc chỉ một bản:

```bash
cd backend && uv run storage cleanup
```

Lệnh xoá tệp đã tải lên nhưng không gắn vào câu hỏi nào sau 1 ngày (dòng `stored_files` trước, object sau), chuyển job copy bỏ dở quá 1 ngày sang `cancelled` và xoá byte của mọi bản copy đã huỷ; dòng của bản copy giữ lại vì turn không bao giờ bị xoá (QD-30, RR-17, RR-18).

Từ S10:
- Migration tìm kiếm tạo extension `pg_trgm` và `unaccent` (gói contrib của PostgreSQL): user chạy `dbmate` phải có quyền `CREATE EXTENSION`, hoặc DBA tạo trước.
- `uv sync` cài thêm `openpyxl` (tool tạo XLSX).
- Sau `iam sync-permissions`, vai trò owner có quyền `tool.create_file`; vai trò khác gán ở màn Vai trò.

Từ S11 (QD-33):
- Migration đổi tên `messages` thành `turns` (và bảng, cột, hàm liên quan) tại chỗ, không chép dữ liệu. Chạy khi không có lượt `running`.
- API đổi đường dẫn (`/conversations/{id}/turns…`) và tên trường (`turn_id`, `parent_turn_id`, `current_turn_id`, event `chat.turn`): triển khai backend và frontend **cùng lúc**, không có route cũ song song.

Từ S12 (QD-34, QD-35):
- Đặt `LLM_ENCRYPTION_KEY` (khoá Fernet, sinh bằng lệnh trong `backend/.env.example`) trước khi lưu API key ở `/admin/llm`. Mọi process dùng cùng một khoá. Mất khoá thì không giải mã được key đã lưu: gửi câu hỏi trả 503 `model_unavailable` cho tới khi nhập lại key ở trang quản trị.
- Đổi khoá bằng tay: đặt khoá mới, rồi nhập lại API key của từng kết nối ở `/admin/llm`.
- Cấp superuser: `UPDATE chat_app.users SET is_superuser = true WHERE email = '…'` (chưa có màn hình cấp quyền này). Mục "Quản trị LLM" hiện trong menu người dùng của superuser.
- Model của mục đích `chat`, `title` lấy từ database. Đổi gán có hiệu lực từ lượt tiếp theo ở mọi process. `AGENT_FAKE_MODEL=true` luôn thắng (load test).

Từ S13 (QD-37):
- Không còn `OPENROUTER_*`: model **chỉ** cấu hình ở `/admin/llm`. Trước lần đầu dùng (và khi nâng cấp từ bản cũ): tạo kết nối, model, rồi gán cho "Trả lời trong chat" (và "Đặt tên chat mới" nếu muốn tự đặt tên). Chưa gán model cho chat thì gửi, sửa, tạo lại trả 503 `model_not_configured`, không lưu gì; chưa gán model đặt tên thì tên chat giữ dòng đầu câu hỏi.
- `MODEL_TIMEOUT_SECONDS` (30): chờ tối đa khi kết nối và giữa hai phần stream của mọi lần gọi model, không tự thử lại trong client (`max_retries=0`). Tham số `timeout` (giây, mọi provider) và `max_retries` của model ở `/admin/llm` được ưu tiên.
- Từ S18: tìm kiếm web cần SearXNG và/hoặc khoá Tavily, Exa; đọc trang cần crawl4ai (≥ 4 GB RAM) và/hoặc Tavily, Exa ([tim-kiem-web.md](tim-kiem-web.md)). Chạy `iam sync-permissions` để có `tool.search_web`, `tool.read_web_page`. Câu tìm đi tới máy tìm kiếm, nội dung trang tới nhà cung cấp model.
- Từ S17: chạy `uv run iam sync-permissions` để có quyền `tool.read_skill` (owner nhận tự động). Skill nằm trong code ([skill.md](skill.md)); sửa skill thì khởi động lại backend.
- `APP_TIMEZONE` (`Asia/Ho_Chi_Minh`, từ S15): múi giờ của mọi ngày giờ công cụ đưa cho model (`get_current_time` trả `now`, `day_label`).
- `TURN_TIMEOUT_SECONDS` (600): trần một lượt (mọi lần gọi model, tool); quá thì lượt `failed` và trả chỗ chạy. Redis có `socket_connect_timeout` 5 giây.

## 3. Proxy trước backend (RR-13)

Stream SSE phải đi qua không bị gom. Backend đã gửi `Cache-Control: no-cache` và `X-Accel-Buffering: no`; proxy vẫn cần tắt buffer và nén cho đường dẫn API, và đặt timeout đọc dài hơn một lượt:

```nginx
location /api/v1/ {
    proxy_pass http://backend:8000;
    proxy_http_version 1.1;
    proxy_buffering off;
    proxy_cache off;
    gzip off;
    proxy_read_timeout 3600s;
    proxy_set_header Connection "";
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
}
```

Frontend Next đã tắt nén (L-05).

Phiên của trình duyệt là hai cookie HttpOnly (`access_token` `SameSite=Lax` `Path=/`, `refresh_token` `SameSite=Strict` `Path=/api/v1/auth`), nên:

- Trang và API phải cùng site: trình duyệt gọi `/api/v1` trên origin của Next (hoặc của reverse proxy đứng trước cả hai). Để `NEXT_PUBLIC_API_URL` trống. Gọi thẳng sang origin của site khác thì cookie không đi theo và không ai đăng nhập được.
- Chạy ở HTTPS thì đặt `COOKIE_SECURE=true` (mặc định); chỉ tắt khi chạy cục bộ qua HTTP.
- `ALLOWED_ORIGINS` phải chứa đúng origin của trang (ví dụ `https://chat.example.com`): các endpoint đổi dữ liệu xác thực bằng cookie từ chối request có `Origin` khác hoặc thiếu (`infrastructure/http/csrf.py`). Sau reverse proxy, proxy phải chuyển nguyên `Origin` và `Sec-Fetch-Site` của trình duyệt.
- Backend không nên mở ra Internet: chỉ reverse proxy và server Next gọi được tới nó (security group, network policy hoặc chỉ lắng nghe trên mạng nội bộ). Nếu để lộ, kẻ tấn công vẫn gọi trực tiếp được các endpoint đó, bỏ qua mọi kiểm soát ở lớp proxy.
- Server Next đặt các header bảo mật (`next.config.ts`): `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Strict-Transport-Security`, `Permissions-Policy`, `Cross-Origin-Opener-Policy` và một CSP chỉ gồm `frame-ancestors`, `base-uri`, `object-src`, `form-action`. Chưa có `script-src`: CSP theo nonce buộc mọi trang render theo từng request (Next chỉ áp nonce lúc render), nên bỏ các khung prerender; hướng tương thích với trang tĩnh là SRI (`experimental.sri`), chưa thử. Reverse proxy không nên ghi đè các header này.

Rate limit đếm theo IP client mà uvicorn đưa vào `request.client`. Sau proxy, chạy uvicorn với địa chỉ của máy gọi trực tiếp vào nó (server Next khi rewrite `/api/v1`) để nó lấy IP thật từ `X-Forwarded-For`; không đặt `*` vì client sẽ tự khai IP:

```bash
uv run uvicorn app.main:app --proxy-headers --forwarded-allow-ips=10.0.0.5
```

Đã kiểm chứng (Next 16, `rewrites` tới backend): server Next **không tự thêm** `X-Forwarded-For`, nó chỉ chuyển tiếp nguyên văn giá trị nhận được (và đặt `X-Forwarded-Host`). Hệ quả:

- Phải có reverse proxy đáng tin (nginx, Traefik...) đứng trước Next, **ghi đè** `X-Forwarded-For` bằng IP thật của client (`proxy_set_header X-Forwarded-For $remote_addr;`, không dùng `$proxy_add_x_forwarded_for` nếu client có thể tự gửi header này). Thiếu proxy này thì mọi người dùng cùng một IP (của Next) và dùng chung một bucket `auth`/`session`; và nếu Next lộ thẳng ra Internet, client tự khai IP được.
- Header `Set-Cookie` (nhiều cookie, kể cả `Path=/` và `Path=/api/v1/auth`), `Cookie` và `Origin` đi qua `rewrites` nguyên vẹn.
- Đích của `rewrites` (`BACKEND_URL`) được đọc **lúc build**, không phải lúc chạy: đổi `BACKEND_URL` sau khi build không có tác dụng.

### Kiểm tra sức khỏe

Hai địa chỉ, gọi thẳng vào backend (không qua Next, không cần đăng nhập):

| Địa chỉ | Trả lời | Dùng để |
| --- | --- | --- |
| `GET /health` | 200 khi process còn sống; không hỏi gì bên ngoài | Quyết định **khởi động lại** (liveness) |
| `GET /health/ready` | 200 `ok`; 200 `degraded` khi mất Redis; 503 `unavailable` khi mất PostgreSQL | Quyết định **gửi request tới** hay không (readiness) |

`/health/ready` trả `{"status", "database", "redis"}`, hỏi hai nơi cùng lúc, mỗi nơi chờ tối đa 2 giây. Với PostgreSQL, mỗi lần hỏi mở một kết nối riêng rồi đóng ngay, nên tính thêm một kết nối cho mỗi process. Lý do lỗi chỉ có trong log (`health.dependency_down`).

- Đừng dùng `/health/ready` để khởi động lại: database chết thì khởi động lại không cứu được gì mà còn cắt các lượt đang chạy.
- Mất Redis vẫn là 200 vì ứng dụng vẫn phục vụ được, chỉ không xem trực tiếp lượt đang chạy từ process khác. Nên đặt cảnh báo khi `status` khác `ok`.

## 4. Sức chứa và backpressure

- Mỗi process chạy tối đa `MAX_CONCURRENT_TURNS` lượt cùng lúc; tối đa `MAX_QUEUED_TURNS` lượt chờ slot. Quá đó, gửi/sửa/tạo lại/trả lời nhận 503 `server_busy` kèm `Retry-After: 5`, không ghi gì vào database (QD-29).
- PostgreSQL lỗi hoặc hết kết nối đúng lúc lưu câu trả lời: thử lại 3 lần, chờ tổng cộng 7,5 giây (log `chat.turn_save_retried`). Vẫn lỗi thì ghi `chat.turn_save_failed`, client nhận `persist_failed`, và lượt nằm `running` tới khi người dùng bấm dừng.
- Một truy vấn chạy tối đa `DB_STATEMENT_TIMEOUT_SECONDS` (30), tính cả lúc chờ khóa; quá thì PostgreSQL hủy và request nhận 500. Mỗi lần mở kết nối tối đa 5 giây. Migration chạy bằng dbmate nên không bị giới hạn này. Lệnh cần lâu hơn thì đặt riêng cho lệnh đó: `DB_STATEMENT_TIMEOUT_SECONDS=600 uv run storage cleanup`.
- Rate limit đếm chung qua Redis (Redis lỗi thì mỗi process tự đếm trong bộ nhớ), cửa sổ cố định (QD-30):
  - `auth`: đăng ký, đăng nhập, xác minh email, đặt lại mật khẩu, nhận lời mời; `AUTH_RATE_LIMIT`/phút mỗi IP.
  - `session`: refresh, session, đăng xuất; 300/phút mỗi IP.
  - `shares`: xem share và tệp của share; 300/phút mỗi IP. Copy share dùng bucket `share-copy` theo `AUTH_RATE_LIMIT`.
  - Gửi lời mời: 50 thư/giờ mỗi người gửi, bất kể IP.
- Mỗi lượt gửi cho model tối đa 20 MB tệp đính kèm và 50 ảnh (ảnh và trang tài liệu), ưu tiên câu hỏi mới nhất; tệp cũ hơn chỉ được nêu tên. PDF, Word tới model là ảnh từng trang (tối đa 20 trang đầu), Excel là CSV từng sheet: model chính phải nhận ảnh. Kết quả chuyển đổi giữ cạnh tệp (`…/files/{id}.model-v1.json`, tối đa 64 MB) cho lượt sau.
- Gotenberg (từ S16, QD-39): đặt `GOTENBERG_URL` (dev: `docker compose up -d gotenberg`, cổng 3002). Thiếu hay lỗi thì tệp Word tới model chỉ là dòng "không đọc được"; PDF, Excel, ảnh không cần Gotenberg.

- Mỗi chat mới gọi model thêm một lần để đặt tên (tối đa 512 token, để model có suy luận vẫn còn chỗ cho tên); log `Conversation title suggested` ghi số token. Các model của mục đích `title` thử lần lượt.
- Model dự phòng: các model sau của mục đích `chat` ở `/admin/llm`. Khi lời gọi model lỗi (provider lỗi, 429, quá `MODEL_TIMEOUT_SECONDS`), agent thử model kế tiếp (`ai/models/fallback.py::TurnModelFallback`); model đã lỗi bị bỏ qua ở các lần gọi sau **trong cùng lượt** (sau mỗi lần gọi tool), lượt mới lại thử từ model đầu. Tất cả lỗi thì lượt `failed`. Lỗi giữa chừng khi đã stream vài chữ: người xem thấy tạm phần chữ dở nối với câu trả lời dự phòng cho tới `MESSAGES_SNAPSHOT` cuối lượt; nội dung lưu chỉ có câu trả lời dự phòng. Không áp dụng cho lời gọi đặt tên chat.

## 5. Log và trace

- `LOG_FORMAT=json`: mỗi dòng một JSON có `request_id`. Dòng log của chat là tên sự kiện `chat.<việc>` (`chat.turn_ended`, `chat.turn_failed`, `chat.model_failed`, `chat.title_failed`, `chat.object_delete_failed`…), ngữ cảnh trong `fields`. Mỗi lượt có một dòng `chat.turn_ended` với `assistant_id`, `conversation_id`, `workspace_id`, `user_id`, `status`, `resumed`, `duration_ms`, `input_tokens`, `output_tokens`, `models`. Không ghi nội dung chat.
- Langfuse: đặt `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_HOST`. Session là conversation, user là người hỏi. Mặc định `LANGFUSE_MASK_CONTENT=true`: input, output, metadata bị thay bằng `[ẩn]` trước khi gửi (`ai/observability/tracing.py::mask_content`), trace chỉ còn model, token, thời gian, trạng thái. Đặt `false` chỉ với instance được phép giữ nội dung chat.
- Việc chạy nền sau commit (đặt tên chat) đi qua `app.infrastructure.background.spawn`; khi tắt máy, sau khi runner xong, app chờ thêm tối đa 5 giây (`background.drain`).

## 6. Load test

Chạy backend với model giả rồi chạy công cụ:

```bash
AGENT_FAKE_MODEL=true REGISTRATION_ENABLED=true AUTH_RATE_LIMIT=100000 \
  uv run uvicorn app.main:app --port 8002
uv run loadtest --base-url http://localhost:8002 --users 30 --turns 3
```

Kết quả 30/10/2026, một process, `MAX_CONCURRENT_TURNS=10`, `MAX_QUEUED_TURNS=20`, model giả 60 từ × 20 ms (~1,2 s mỗi câu trả lời), PostgreSQL và Redis local:

| Kịch bản | Lượt xong | Token đầu p50 / p95 | Cả lượt p50 / p95 | Connect p95 | History p95 | Lỗi |
| --- | --- | --- | --- | --- | --- | --- |
| 10 người × 5 lượt (vừa đủ slot) | 50/50, 5,6 lượt/s | 205 / 328 ms | 1 551 / 1 761 ms | 29 ms | 23 ms | 0 |
| 30 người × 3 lượt (đủ slot + hàng đợi) | 90/90, 5,2 lượt/s | 2 985 / 3 673 ms | 4 418 / 5 121 ms | 41 ms | 38 ms | 0 |
| 60 người × 1 lượt (vượt trần 30) | 33/60 | 2 409 / 4 718 ms | 3 871 / 5 954 ms | 300 ms | 84 ms | 27 × 503 `server_busy` |

Đọc số liệu:
- Phần của hệ thống trước token đầu khoảng 200–330 ms khi còn slot; khi xếp hàng, token đầu gồm cả thời gian chờ slot.
- Thông lượng bị chặn bởi số slot × độ dài câu trả lời, đúng thiết kế; tăng `MAX_CONCURRENT_TURNS` hoặc số process (Redis đã cho connect/stop qua process, S5) để tăng.
- Vượt trần thì lượt thừa bị từ chối ngay, lượt đã nhận vẫn chạy hết.

Load test tạo tài khoản `load-<run>-<n>@example.com` trong database đang trỏ tới; chạy trên database thử.

Đo lại 30/10/2026 sau S10 (index tìm kiếm trên `messages`, đặt tên chat mới), 10 người × 5 lượt: 50/50, token đầu p50 247–264 / p95 370–399 ms qua hai lần đo (lần đầu khi còn nguội p95 879 ms), cả lượt p95 ~1,7 s, không lỗi. So với S9 chậm thêm khoảng 50 ms ở token đầu.

Đo lại 16/11/2026 sau đợt nâng cấp S13 → S20 (timeout lượt, khung tool, skill, web; PostgreSQL tạm, Redis local, model giả): 20 người × 2 lượt: 40/40, 4,1 lượt/s, token đầu p50 / p95 1 703 / 2 984 ms (gồm chờ slot), cả lượt p50 / p95 3 101 / 4 542 ms, connect p95 120 ms, history p95 65 ms, không lỗi.

## 7. Bộ câu hỏi mẫu (`chat-eval`, S20)

Chạy với model đang gán cho `chat`, trên tài khoản và database thử (hội thoại được giữ lại):

```bash
uv run chat-eval --base-url http://localhost:8000 --email <tài khoản thử> --password <mật khẩu> --out chat-eval.json
uv run chat-eval --base-url … --only F01 W02   # vài câu
```

16 câu ở `backend/src/app/tools/chat_eval_questions.json` (giờ, câu không cần công cụ, tạo tệp, skill, đính kèm PDF/Excel từ `chat_eval_files/`, tìm và đọc web, chặn `localhost`, hỏi lại). Chấm: gọi đúng công cụ và tham số, câu trả lời khớp regex, không có link mà công cụ không đưa; ghi chữ Hán hay tên trường lẫn vào câu trả lời. Câu `W*` cần Internet và dịch vụ tìm kiếm, kết quả đổi theo ngày.

Đo 16/11/2026, model `nvidia/nemotron-3.5-lightning:free` (OpenRouter), SearXNG, crawl4ai, Tavily, Exa của máy dev, 3 câu cùng lúc:

| Lần | Đúng | Gọi công cụ mỗi câu | Thời gian p50 / max | Token vào / ra mỗi câu | Ghi chú |
| --- | --- | --- | --- | --- | --- |
| 1 | 11/16 | 1,19 | 3,6 / 20,3 s | 6 463 / 561 | F01, F02, S01 viết link giả tới tệp vừa tạo; A01 lỗi; S01 không đọc skill |
| 2 (sau khi dặn không link tệp, TD-031) | 13/16 | 1,44 | 4,9 / 30,6 s | 9 406 / 771 | A01 lỗi; A02 tạo thêm tệp không cần; S01 lần này đọc skill nhưng vẫn một link giả |

- **A01 luôn lỗi với model này**: PDF tới model là ảnh trang (QD-39) mà model không nhận ảnh (`No endpoints found that support image input`), lượt `failed` (L-34). Gán cho `chat` một model nhận ảnh, hoặc đặt model nhận ảnh làm model sau trong chuỗi.
- Model miễn phí dao động giữa các lần chạy; chạy lại `chat-eval` khi đổi prompt, công cụ hay model.

## 8. Còn theo dõi

- RR-01, RR-10: process chết giữa lượt thì lượt đó không khôi phục; worker riêng chưa cần theo số liệu trên.
- RR-17: đã có `storage cleanup` (QD-30); mỗi lượt vẫn đọc lại tệp (tối đa 20 MB).
- RR-18: copy chạy trong request; dòng của bản copy huỷ chưa purge.
