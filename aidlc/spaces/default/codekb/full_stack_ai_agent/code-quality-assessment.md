# Code Quality Assessment

Đánh giá dựa trên đọc mã và cấu hình ngày 2026-12-08; không chạy test, build hay chương trình nào. Số lượng test lấy từ đếm tĩnh và từ số liệu bản quét giao (khoảng 295 backend, 137 frontend).

## Tóm tắt

| Tiêu chí | Backend | Frontend |
|---|---|---|
| Đặt tên | tốt | tốt |
| Kích thước hàm và file | khá (vài file lớn) | khá |
| Xử lý lỗi | tốt | tốt |
| Có test cho đường chính | tốt | trung bình |
| Trùng lặp | tốt | khá |
| Mã chết, TODO | tốt (không có TODO/FIXME/HACK) | tốt |
| CI/CD | chưa có | chưa có |
| E2E | chưa có | chưa có |

## Kiểm thử

### Backend
- **Khung**: pytest, pytest-asyncio (`asyncio_mode = auto`), fakeredis. Cấu hình ở `backend/pyproject.toml`.
- **Quy mô**: khoảng 295 test (đếm tĩnh hàm `test_` khoảng 270 trên 60 file; phần còn lại do tham số hoá). Mã test khoảng 7.5 nghìn dòng so với 14.3 nghìn dòng mã nguồn.
- **Cấu trúc**: `tests/api` (theo module: agent, auth, conversations, files, folders, llm, organizations, shares, tools, workspaces, errors), `tests/unit` (tree, bundle, lifecycle, live, interactions, skills, tool catalog/results, documents, file types, context, model catalog, tracing, chat_eval, ask_user), `tests/integration/test_migrations.py` (phát lại mọi migration và so `schema.sql`), `tests/security` (cô lập workspace, cô lập tổ chức, quyền riêng tư chat), `tests/fixtures` và `tests/support`.
- **Hạ tầng test**: mỗi phiên test dựng một cụm PostgreSQL tạm bằng `initdb`/`pg_ctl` và nạp `db/schema/schema.sql`; bảng được TRUNCATE giữa các test; mô hình chat thay bằng `ScriptedModel` (mô phỏng stream, lỗi giữa chừng, độ trễ); mô hình đặt tên tắt mặc định; Redis, lưu trữ, thư đều là bản giả. Cần có `initdb`, `pg_ctl`, `pg_dump` trên PATH.
- **Thay đổi gần đây**: fixture `pg` đặt `LANGFUSE_PUBLIC_KEY` và `LANGFUSE_SECRET_KEY` rỗng để test không gửi trace ra ngoài; `tests/api/llm/test_admin.py` được viết lại, kiểm tra khoá API được mã hoá và không bao giờ trả về, chỉ superuser vào được `/admin/llm`, cài đặt chứa bí mật bị từ chối, mô hình đang được phân công không xoá được, và một test báo sớm nếu bảng nhà cung cấp riêng của LangChain đổi chỗ.
- **Điểm mạnh**: kiểm các bất biến nhạy cảm (cô lập tenant, quyền riêng tư, phiên, tạm dừng và tiếp tục, dừng, kết nối lại, dự phòng mô hình, quyền công cụ, tìm kiếm web với nhiều nhà cung cấp: 34 test).
- **Khoảng trống**: không đo coverage (không có pytest-cov, không có ngưỡng); không thấy test riêng cho các CLI trong `tools/` ngoài `chat_eval`; không có test chạy thật với Redis, S3, LLM; kiểm thử tải chỉ qua CLI thủ công (`loadtest`).

### Frontend
- **Khung**: Vitest (jsdom), Testing Library; cấu hình `frontend/vitest.config.ts` (`include src/**/*.test.{ts,tsx}`, `maxWorkers: 2`). Script `pnpm test`.
- **Quy mô**: 137 test theo số liệu giao (đếm tĩnh `it/test` khoảng 125 trên 30 file, phần chênh do `.each`). Tập trung vào tiện ích thuần và vài component: `lib/api/client`, `upload`, `clipboard`, schema Zod, `safe-next`, `history`, `interactions`, `files`, `tool-steps`, `web-sources`, `agui-messages`, `chat-agent`, `question-panel`, `interaction-card`, `chat-drop-zone`, `chat-link`.
- **Khoảng trống**: gần như không có test cho hook lớn (`use-conversation-chat`), màn hình, hoặc luồng nhiều bước; không có E2E (Playwright được liệt kê trong `AGENTS.md` và quyết định nhưng chưa cài), không có MSW; không đo coverage.

## Lint, định dạng, kiểm tra kiểu

| Công cụ | Cấu hình | Ghi chú |
|---|---|---|
| ruff (lint) | `select = ["E","F","I"]`, loại trừ `generated_tables.py` | tập luật hẹp; có lệnh `ruff format --check` trong README nhưng chưa có cấu hình định dạng riêng |
| pyrefly | `search-path = ["src","."]` | kiểu tĩnh; 3 chỗ `pyrefly: ignore` và 1 `type: ignore` |
| ESLint | `eslint.config.mjs` (core-web-vitals và typescript của Next) cộng luật cấm `crypto.randomUUID` và `navigator.clipboard` ngoài helper | bỏ qua `src/generated/**`; 10 `eslint-disable-next-line` về `<img>`, đều có lý do |
| TypeScript | `strict: true`; script `typecheck = next typegen && tsc --noEmit` | |
| Prettier | không có | `AGENTS.md` liệt kê nhưng chưa cài |
| pre-commit, Husky | không có | |

## CI/CD

Không có. Không tìm thấy `.github/`, pipeline, Dockerfile hay công cụ triển khai trong repo. Các lệnh kiểm tra (`ruff check`, `ruff format --check`, `pyrefly check`, `pytest`, `pnpm lint`, `pnpm typecheck`, `pnpm test`) chạy thủ công. Hướng dẫn vận hành nằm ở `docs/chat_development/van-hanh.md`.

## Tài liệu

- README gốc, `backend/README.md`, `frontend/README.md`: ngắn, đủ để khởi động.
- `backend/AGENTS.md` (2632 dòng) và `frontend/AGENTS.md` (1268 dòng): quy chuẩn chi tiết; có phần "Ghi đè cho dự án chat" ở backend. Còn nội dung mẫu chung không áp dụng (Celery, module tuyển dụng, `organization_units`, `IMPLEMENTATION_PLAN.md`).
- `docs/`: rất đầy đủ (HLD, LLD, nhật ký QD/RR, sprint, nghiên cứu DB, thí nghiệm). Docstring cấp module của backend nêu lý do và mã quyết định, chất lượng cao.
- `frontend/.env.example` còn nhắc proxy `/api/agent` cũ không còn trong `next.config.ts`.

## Nợ kỹ thuật và rủi ro

1. **Không CI, không E2E, không coverage**: nâng phụ thuộc hàng loạt (đợt nâng mới nhất) không có lưới kiểm tự động.
2. **Phụ thuộc AI không pin chặt** (chỉ `pymupdf` pin cứng): ghép nối LangGraph, AG-UI, saver dựa vào nội bộ (`ai/memory/checkpoints.py` đọc cấu trúc checkpoint, `llm/service.providers()` đọc bảng riêng của LangChain). Rủi ro RR-09 đã ghi nhận; test bảo vệ có mặt.
3. **Gói OpenTelemetry không dùng** trong `pyproject.toml`.
4. **Lệch quyết định kiến trúc ở frontend**: quyết định ghi BFF, Server Component, Orval; mã thực tế là client-rendered, rewrite của Next, `openapi-typescript`.
5. **Mã vendor lớn** (`components/ui`, `ai-elements`, khoảng 13.7 nghìn dòng) không test, lẫn trong cây nguồn; một số tệp AI Elements dùng `<img>` có tắt lint.
6. **Sức chứa theo tiến trình**: `Runner` giới hạn bằng cấu hình, tắt máy phải đợi.
7. **Tệp lớn**: `conversations/turns.py` 718 dòng, `ai/tools/web.py` 640, `ai/runtime/runner.py` 503, `use-conversation-chat.ts` 417: vẫn mạch lạc nhưng là chỗ dễ phình.
8. **Không có kiểm tra bảo mật phụ thuộc tự động** và không có IaC hay Dockerfile cho triển khai thật.
9. **Bí mật**: không phát hiện bí mật cứng trong mã đã quét; `backend/.env` không được mở theo yêu cầu. Khoá dev trong `compose.yaml` và `.env.example` là giá trị mẫu.

## Điểm tốt đáng giữ

- Phân lớp router, service, repository rõ ràng; không SQL trong router.
- Hợp đồng lỗi thống nhất, không rò chi tiết nội bộ.
- Ràng buộc nghiệp vụ được bảo vệ ở DB bằng trigger và chỉ mục, kiểm tra kép ở service.
- Chống SSRF cho công cụ đọc web, che nội dung khi gửi trace, khoá API mã hoá, cookie refresh HttpOnly SameSite=Strict, chống đọc chéo chat.
