# Kế hoạch: cookie phiên do backend giữ, Server Component và Orval

Trạng thái: **kế hoạch, chưa thực hiện**. Cập nhật: 2026-12-08.
Thay thế `docs/frontend-bff-migration-plan.md` (đã xóa, vì quyết định BFF thật bị bỏ).
Quyết định nằm trong `aidlc/spaces/default/memory/project.md` (Tech Stack, Decided, Mandated).

Nguồn của kế hoạch: ba tư vấn độc lập về phương án BFF (architect, devsecops, architecture reviewer), tư vấn của architect về phương án A (khuyến nghị **A**, kèm các điều kiện đã đưa vào dưới đây), và đọc lại code.

## 0. Quyết định

| # | Quyết định |
|---|---|
| 1 | **Không dùng BFF.** FastAPI giữ phiên bằng cookie HttpOnly, kể cả access token. Trình duyệt vẫn gọi `/api/v1` cùng origin qua `rewrites` của Next nên cookie tự đi theo. Next không giữ phiên, không có Redis và không có proxy riêng. |
| 2 | **Orval thay hẳn `openapi-typescript`**, sinh client, hook TanStack Query và schema Zod. |
| 3 | `features/chat` giữ lõi tương tác là Client Component. Khung, kiểm tra phiên và dữ liệu ban đầu chuyển lên server. |

## 1. Hiện trạng (đã kiểm tra trong code)

| Chủ đề | Hiện tại | Nguồn |
|---|---|---|
| Client Component | 121 trong 174 file `.tsx` có `"use client"`. | `frontend/src` |
| Cổng đăng nhập | `AuthGate` là Client Component bọc layout `(app)`. | `features/auth/components/auth-gate.tsx` |
| Access token | JWT, giữ trong bộ nhớ JS. `login`, `refresh`, `session` trả `access_token` trong JSON. Backend đọc token từ header `Authorization: Bearer` (`HTTPBearer`). | `lib/auth/session.ts`, `common/dependencies/auth.py`, `modules/auth/schemas.py` |
| Refresh token | Cookie HttpOnly `refresh_token` + `remember_login`, `SameSite=Strict`, **path `/api/v1/auth`**. Xoay mỗi lần refresh; dùng lại token đã tiêu thụ quá `refresh_reuse_grace_seconds` (mặc định 10 giây) thì thu hồi cả họ phiên. | `modules/auth/router.py`, `service.py`, `settings.py` |
| Khi tải trang | Client gọi `POST /api/v1/auth/session` (refresh + hồ sơ + workspaces). | `router.py` |
| Gọi API | Trình duyệt gọi `/api/v1/*` trên origin của Next, Next chuyển tiếp bằng `rewrites`. Chưa có Route Handler hay `proxy.ts`. | `next.config.ts` |
| Chat | `ChatAgent` kế thừa `HttpAgent` của `@ag-ui/client`, truyền `fetch: authorizedFetch` (gắn Bearer từ bộ nhớ). 5 endpoint SSE. `compress: false`. | `features/chat/agent/chat-agent.ts` |
| Upload, download | Presigned PUT thẳng lên object storage (`credentials: "omit"`); download trả link ngắn hạn. Không có multipart qua API. | `lib/storage/upload.ts`, `backend/.../files/router.py` |
| CSRF | Chỉ `refresh` và `session` gọi `_require_trusted_origin`; nó cho qua khi thiếu `Origin`. Các endpoint khác dựa vào việc Bearer không tự đính kèm. | `router.py` |
| CORS | `allow_credentials=True`, `allow_methods` và `allow_headers` là `*`. | `main.py` |
| Hợp đồng API | `openapi-typescript`. 8 file import kiểu sinh sẵn, 9 file `features/*/api/*.ts`, 12 file dùng hook TanStack Query, 4 file `*.schema.ts` Zod viết tay. Backend chưa đặt `generate_unique_id_function`. | `frontend/package.json`, `backend/src/app/main.py` |
| Cấu hình Next | `strict: true`; `cacheComponents` và `partialPrefetching` bật; chưa có `output: "standalone"`, CSP hay header bảo mật. | `tsconfig.json`, `next.config.ts` |
| Hạ tầng kiểm thử | Vitest có. Chưa có Playwright, MSW, CI. | `package.json` |

## 2. Thiết kế phương án A

### 2.1 Cookie
- **Cookie access mới** (ví dụ `access_token`): HttpOnly, `Secure` theo `cookie_secure`, `SameSite=Lax`, `Path=/`.
  - `Lax` chứ không phải `Strict`, để link vào từ email (đặt lại mật khẩu, lời mời, `/s/[token]`) vẫn mang cookie.
  - `Path=/` để Next đọc được khi render trang. Tên có tiền tố `__Host-` chỉ dùng được khi chạy HTTPS (không dùng ở dev HTTP).
  - Thời hạn cookie bằng thời hạn phiên refresh, **dài hơn JWT bên trong** (JWT sống 15 phút). Nhờ vậy server nhìn thấy "có phiên" ngay cả khi JWT đã hết hạn.
- Cookie refresh giữ nguyên (path `/api/v1/auth`, `SameSite=Strict`). Vì path hẹp nên **server render không thấy nó**; đó là lý do cần cookie access sống lâu.
- **Quyết định mở (chọn ở G3):** để server phân biệt "JWT hết hạn" với "chưa đăng nhập" có hai cách. (1) Cookie access sống bằng phiên refresh như trên, server coi mọi cookie còn đó là "có phiên"; ít cookie hơn, nhưng cookie chứa JWT hết hạn nằm lại tới 30 ngày (vô hại, vì backend từ chối). (2) Cookie access sống bằng đúng JWT (trình duyệt tự bỏ khi hết hạn) và thêm cookie `session_hint` không bí mật, `Path=/`, sống bằng phiên refresh, đặt và xóa cùng cookie refresh. Cách (2) là đề xuất của architect; cách (1) là mặc định của kế hoạch này vì ít thành phần hơn. Cả hai cho cùng hành vi cho người dùng.

### 2.2 Backend nhận token
- `current_user` và `optional_user` đọc token từ `Authorization: Bearer` trước, nếu không có thì từ cookie access. Header thắng khi có cả hai. Client không phải trình duyệt (loadtest, `chat_eval`, test) vẫn dùng Bearer, không đổi.
- `optional_user` hiện coi token gửi lên mà sai là lỗi 401. Với cookie, người đã đăng nhập mở trang công khai `/s/[token]` khi JWT hết hạn sẽ bị 401. **Token lấy từ cookie mà hết hạn hoặc không hợp lệ phải được coi là ẩn danh.**

### 2.3 Chế độ trình duyệt và JSON
- `login`, `refresh`, `session` đặt cookie access. Với yêu cầu mang header `X-Session-Mode: cookie` (frontend luôn gửi), backend **bỏ `access_token` khỏi JSON**; yêu cầu không có header giữ hành vi cũ. Đây là điều kiện để "không có token trong JS" thành hiện thực.

### 2.4 CSRF
Cookie access tự đính kèm nên mọi endpoint thay đổi dữ liệu phải chống CSRF, **chỉ khi token đến từ cookie** (Bearer thì miễn):
- Từ chối nếu `Sec-Fetch-Site` có mặt mà không phải `same-origin`.
- Nếu có `Origin`: phải nằm trong `allowed_origins`, so khớp chính xác; từ chối `Origin: null`.
- Nếu thiếu cả hai header trên một request thay đổi dữ liệu: từ chối.
- Triển khai thành một dependency dùng chung (không sửa từng router), có test theo ma trận.

### 2.5 Đăng xuất
Backend `logout` hiện cần access token còn hạn (`CurrentUser`); nếu token đã hết hạn thì refresh token sống tiếp 30 ngày. Phải cho `logout` và `logout-all` chạy được bằng refresh cookie, và xóa cả hai cookie.

### 2.6 Server Component
- Server đọc access token từ `cookies()` rồi gọi FastAPI bằng `Authorization: Bearer` và `BACKEND_URL` tuyệt đối (biến chỉ có ở server). **Không chuyển tiếp cookie**: request server-to-server đi theo nhánh Bearer, không dính quy tắc CSRF của nhánh cookie.
- **Server không refresh token.** Gặp 401 thì bỏ qua prefetch, render khung, để trình duyệt refresh rồi lấy dữ liệu. Nhờ đó tránh lỗi thu hồi phiên do refresh song song.
- Cổng đăng nhập ở layout `(app)`: không có cookie phiên thì chuyển tới `/login`; có cookie (kể cả JWT đã hết hạn) thì render khung.
- Trải nghiệm khi để tab rảnh quá 15 phút: có một nhịp skeleton rồi dữ liệu hiện ra sau khi trình duyệt refresh. Không tệ hơn hiện tại (hôm nay mọi lần tải trang đều gọi `/auth/session` trước). Skeleton phải khớp khung thật để không bị layout shift.
- Tùy chọn về sau: nếu nhịp skeleton gây phiền, cho `proxy.ts` refresh trước khi render. Việc đó đòi hỏi cookie refresh có mặt ở path `/` và dựa vào grace 10 giây khi nhiều request song song; chưa làm ngay.

### 2.7 Transport phía trình duyệt
- Một `mutator` Orval hai biến thể: trình duyệt (`/api/v1` cùng origin, header `X-Session-Mode`, gặp 401 thì refresh một lần dùng chung rồi thử lại) và server (`BACKEND_URL`, gắn Bearer lấy từ cookie, không refresh).
- `chat-agent.ts` và 5 endpoint SSE **nằm ngoài Orval** (OpenAPI không mô tả được luồng sự kiện). `ChatAgent` dùng `fetch` thường, cookie tự đi theo, giữ logic refresh-thử-lại.
- Upload vẫn là presigned PUT trực tiếp, không đi qua mutator.

### 2.8 Zod
- Orval chỉ sinh Zod cho **body request**. Zod viết tay của form (`*.schema.ts`) giữ lại khi có thông báo lỗi tiếng Việt hay ràng buộc UX; có thể mở rộng bằng schema sinh ra (`.extend`/`.refine`).

## 3. Các giai đoạn

Mỗi giai đoạn có thể dừng độc lập. Sau mỗi giai đoạn chạy `pnpm typecheck`, `pnpm lint`, `pnpm test`, `pnpm build` ở frontend và `ruff check`, `pyrefly check`, `pytest` ở backend.

### G0. Nền tảng (rủi ro thấp, làm song song được)
Ba việc đầu **không phụ thuộc phương án A**, làm trước (ý kiến architect):
- Backend: xác minh `request.client.host` thật sau `rewrites` và cấu hình uvicorn `--forwarded-allow-ips`. Nếu sai, mọi người dùng đang chung một bucket rate limit `auth` và `session`, bất kể phương án nào.
- Backend: thêm `generate_unique_id_function` (tên `<tag>_<name>`) kèm test rằng `operationId` duy nhất và ổn định. Làm **trước** G1.
- Backend: nới `_require_trusted_origin` thành quy tắc ở mục 2.4 (hiện chỉ từ chối `cross-site`, chỉ áp cho `refresh` và `session`, cho qua khi thiếu `Origin`).
- Frontend: `output: "standalone"`; thêm Playwright và MSW; thêm workflow CI cơ bản (lint, typecheck, test, build cho cả hai phía).
- Thử nghiệm Orval trên một tag nhỏ: hook TanStack Query, schema Zod 4, lọc bỏ endpoint SSE, đặt tên hook, `mutator`. Việc này **phải xong trước G1**, vì chưa đọc được tài liệu Orval khi lập kế hoạch (công cụ tra tài liệu lỗi).
- Thử nghiệm `cacheComponents`: layout server đọc `cookies()` trong `Suspense` và chuyển cookie sang backend; xác nhận `pnpm build`.

### G1. Chuyển sang Orval (hành vi chưa đổi)
- `orval.config.ts`: input là `openapi.json` do backend sinh, output chia theo tag, client `react-query`, Zod cho body request, `mutator` hai biến thể (biến thể trình duyệt vẫn dùng Bearer trong bộ nhớ như hiện tại).
- Chuyển từng feature (auth, workspaces, organizations, chat/folders, chat/conversations, chat/files, shares, admin), mỗi feature một lần. Bảng ánh xạ tag của OpenAPI sang feature phải lập trước.
- Cuối giai đoạn: gỡ `openapi-typescript`, `src/generated/api/schema.ts` và script `generate:api` cũ; script mới chạy Orval; CI kiểm tra mã sinh khớp OpenAPI.
- Tiêu chí: không còn import từ `generated/api/schema`; test và build qua.

### G2. Server Component cho trang không cần đăng nhập
- `app/(public)/s/[token]` và các trang `(auth)`: lấy dữ liệu ở server bằng biến thể server của `mutator`, chỉ form là Client Component; thêm `metadata` đúng.
- Tiêu chí: trang chia sẻ có nội dung trong HTML đầu tiên.

### G3. Backend: cookie phiên (cộng thêm, tương thích ngược)
- Cookie access, đọc cookie hoặc Bearer ở `current_user` và `optional_user`, `X-Session-Mode`, dependency CSRF, `logout` bằng refresh cookie.
- Mặc định hành vi cũ giữ nguyên, nên có thể phát hành trước khi frontend đổi; chế độ cookie chỉ bật khi client gửi `X-Session-Mode`. Có thể thêm một cờ cấu hình, mặc định tắt, nếu muốn chủ động bật ở production.
- Việc phải rà: không có `GET` nào có tác dụng phụ (chưa audit hết các router), vì `GET` không bị kiểm CSRF.
- Test (pytest, đặt `refresh_reuse_grace_seconds=0` ở test về refresh): ma trận CSRF; `optional_user` với cookie hết hạn trả ẩn danh; `logout` khi access token đã hết hạn vẫn thu hồi họ phiên; Bearer vẫn chạy; ở chế độ cookie JSON không chứa `access_token`.

### G4. Frontend chuyển sang cookie
- Bỏ lưu token trong `lib/auth/session.ts`; `mutator` trình duyệt gửi `X-Session-Mode: cookie`, gặp 401 thì gọi refresh một lần dùng chung rồi thử lại; `ChatAgent` dùng `fetch` thường.
- Thay `AuthGate` client bằng cổng ở layout server (mục 2.6).
- Tiêu chí (kiểm bằng Playwright): sau đăng nhập, không có chuỗi token trong `document.cookie`, `localStorage`, `sessionStorage`, DOM; tải lại trang `(app)` khi có cookie không nháy màn hình đăng nhập; access token hết hạn giữa chừng thì request tiếp theo tự refresh và thành công; luồng chat (gửi, dừng, kết nối lại) chạy.
- Chuyển đổi: lần triển khai đầu, người dùng cũ chưa có cookie access nên bị chuyển tới `/login` **một lần** (cookie refresh cũ vẫn còn nhưng server không nhìn thấy). Đây là giả định cần xác nhận.
- Rollback: hoàn tác frontend; backend vẫn hỗ trợ Bearer nên không phải đổi gì.

### G5. Dữ liệu ban đầu từ server
- Layout và trang `(app)` nạp trước workspace, danh sách hội thoại và lịch sử bằng hàm query do Orval sinh, truyền qua `HydrationBoundary`; một `QueryClient` mới cho mỗi request; mọi chỗ gọi `cookies()` nằm trong `Suspense`.
- Gặp 401 thì bỏ prefetch (mục 2.6).

### G6. Siết an toàn
- CSP với nonce (chạy chế độ báo cáo trước, rồi bật thật), HSTS, `nosniff`, `Referrer-Policy`, `frame-ancestors 'none'`; trang `/s/[token]` dùng `Referrer-Policy: no-referrer`.
- Bề mặt XSS của dự án lớn hơn bình thường: chat hiển thị Markdown do mô hình sinh và nội dung chia sẻ qua `/s/[token]`. Cần rà việc làm sạch Markdown cùng với CSP; đây là lý do cookie HttpOnly có giá trị thật.
- Thu hẹp CORS (`allow_methods`, `allow_headers`, `allowed_origins` chỉ còn origin của Next) khi không còn gọi chéo origin.
- Backend không được truy cập trực tiếp từ Internet nếu có thể.
- Kiểm tra topology triển khai: `request.client.host` và `--forwarded-allow-ips` cho rate limit theo IP (xem mục 4).

## 4. Điểm cần kiểm chứng (chưa xác minh được ở bước lập kế hoạch)

- Nhiều header `Set-Cookie` riêng rẽ (access, refresh, remember, và `session_hint` nếu chọn cách 2) đi đúng qua `rewrites` của Next 16.5. Cookie refresh hiện đã đi qua rewrites nên khả năng cao đúng, nhưng chưa thử với cookie `Path=/` và với nhiều cookie.
- `Secure` trên `http://localhost` (Safari); tiền tố `__Host-` chỉ dùng được khi `cookie_secure` bật.
- Đăng xuất xóa đủ mọi cookie đúng path và thuộc tính (lệch là cookie còn sót).
- `partialPrefetching` có gây prefetch kèm cookie hết hạn bất ngờ hay không.
- Hành vi `cacheComponents` với `cookies()` trong `Suspense`, và prefetch RSC không kích hoạt refresh.
- Orval 8.52: sinh Zod 4, lọc endpoint, đặt tên hook, `mutator` (G0).
- Rate limit theo IP: Next có chuyển `X-Forwarded-For` qua `rewrites` hay không, và cấu hình `--forwarded-allow-ips` của uvicorn trong môi trường chạy thật. Tình hình này giống hiện tại, không xấu đi.
- Chưa audit hết các router để xác nhận không có `GET` nào có tác dụng phụ.
- Cả architect và kế hoạch này đều chỉ dựa trên đọc code, chưa chạy thử.

## 5. ADR: cookie phiên do backend giữ thay vì BFF

- **Context.** Mục tiêu là trình duyệt không giữ token trong JS. Backend đã hoàn chỉnh về xác thực, phân quyền, rate limit, thu hồi phiên và SSE. Phương án BFF thật bị ba tư vấn chỉ ra chi phí cao: kho phiên Redis phía Next, khóa refresh (backend thu hồi cả phiên khi dùng lại refresh token), proxy catch-all cho SSE, CSRF và open proxy phải tự chống, rate limit theo IP bị gom, sửa backend để Next nhận được refresh token.
- **Decision.** Backend đặt access token trong cookie HttpOnly. Trình duyệt gọi qua `rewrites` cùng origin. Server Component chuyển cookie sang backend và không refresh.
- **Consequences.** Tốt: không có kho phiên, khóa hay proxy mới; SSE chat giữ nguyên đường đi; refresh luôn do trình duyệt thực hiện nên không có đua refresh phía server; phát hành từng bước, tương thích ngược; Server Component dùng được ngay. Xấu: mọi endpoint ghi dữ liệu phải chống CSRF (rủi ro mới, thay cho việc Bearer không tự đính kèm); XSS vẫn gọi được API thay người dùng (mức bảo vệ tương đương BFF); lần chuyển đổi đầu người dùng phải đăng nhập lại; cần sửa backend và test.
- **Alternatives rejected.** (C) BFF thật: chi phí và rủi ro nêu trên. (B) giữ nguyên, access token trong bộ nhớ JS: đơn giản nhất nhưng bỏ mục tiêu "không token trong JS" và không cho Server Component biết người dùng. Backend đọc cookie cho SSE riêng, hay gateway chèn bearer: thêm một thành phần mà không có lợi so với A.
