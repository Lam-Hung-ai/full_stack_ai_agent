# Code Quality Assessment

## Công cụ lint, kiểu, test hiện có

| Lớp | Công cụ và cấu hình | Chạy ở đâu |
|---|---|---|
| Backend lint | ruff, `select = ["E","F","I"]`, loại trừ `database/generated_tables.py` (`backend/pyproject.toml`, `[tool.ruff]`) | CI job `backend`: `uv run ruff check` |
| Backend kiểu | pyrefly, `search-path = ["src","."]` (`[tool.pyrefly]`) | CI: `uv run pyrefly check` |
| Backend test | pytest, `testpaths = ["tests"]`, `asyncio_mode = "auto"`, hai `filterwarnings` có lý do (`[tool.pytest.ini_options]`) | CI: `uv run pytest -q` |
| Frontend lint | ESLint 10, `eslint-config-next` (`core-web-vitals`, `typescript`); luật tự thêm duy nhất: `no-restricted-properties` cho `crypto.randomUUID`, `navigator.clipboard` (`frontend/eslint.config.mjs`); bỏ qua `src/generated/**` | CI: `pnpm lint` |
| Frontend kiểu | `tsc --noEmit` sau `next typegen`, `strict: true`, alias `@/*` -> `./src/*` (`frontend/tsconfig.json`) | CI: `pnpm typecheck` |
| Frontend test | vitest (`src/**/*.test.{ts,tsx}`, `maxWorkers: 2`), Playwright (`frontend/playwright.config.ts`) | CI: `pnpm test`, `pnpm e2e`, `pnpm build` |
| Hợp đồng API | `pnpm generate:api` rồi `git diff --exit-code -- src/generated` | CI job `contract` |

`.github/workflows/ci.yml` có bốn job (`backend`, `frontend`, `e2e`, `contract`); `.gitlab-ci.yml` lặp lại cùng bốn kiểm tra. Backend CI cài PostgreSQL 18 và dbmate vì test tự khởi tạo cụm PostgreSQL tạm bằng `initdb`/`pg_ctl` (`backend/tests/support/postgres.py`).

**Chưa có kiểm tra ranh giới tự động nào**: không có `import-linter` (không có trong `pyproject.toml`, không có tệp `.importlinter`), không có `no-restricted-imports` hay plugin ranh giới trong `eslint.config.mjs`, không có `dependency-cruiser`. Quy tắc chỉ nằm ở văn bản: `backend/AGENTS.md` mục 6 (dòng 377-388) và `frontend/AGENTS.md` mục 7 (dòng 452-476). Cấu hình `ruff` `select = ["E","F","I"]` không bật luật `TID` (banned-api) nên không chặn được import chéo module.

## Vi phạm ranh giới (bằng chứng)

Quy tắc dự án: "Không import repository nội bộ của module khác" và "Không tạo circular dependency giữa modules" (`backend/AGENTS.md:381,388`); "common ... Không import module feature" (`:1087`).

1. **Chu trình**: `conversations` <-> `files`, xem `architecture.md` (mục "Chu trình đã xác minh") với `conversations/turns.py:50` và `files/service.py:29,184`. Cạnh `files -> conversations` chỉ dùng ở một chỗ (`FileService.download` gọi `require_owned`), nên điểm cắt nhỏ nhất.
2. **Import repository chéo module**: 10 câu import ở 6 tệp, bảng đầy đủ kèm kiểu đọc/ghi ở `architecture.md`. Nhóm ghi (nặng nhất): `conversations/turns.py:49,417` (`FileRepository.link`), `shares/copies.py:25-34` (tạo conversation, turn, file, đọc workspace). Nhóm đọc: `conversations/export.py:25`, `shares/service.py:23,27`, `members/service.py:23,25`, `common/dependencies/auth.py:12`.
3. **Lớp chung import module**: `common/dependencies/auth.py:12` (`auth.repository`), `organization.py:8-9`, `workspace.py:8-9` (`workspaces`).
4. **Không có hợp đồng công khai**: 12 `modules/*/__init__.py` rỗng; import ngang qua tệp nội bộ như `conversations.tree`, `conversations.turns`, `files.policy`, `files.model_input`.
5. **Frontend**: 7 import bỏ qua `index.ts` (bảng ở `architecture.md`); `features/auth/server.ts` có lý do hợp lệ (`server-only`). Không có chu trình giữa feature, không có import ngược từ `lib`, `components`, `hooks`, `stores`.
6. **Trùng lặp `features/chat` và `features/shares`**: `shares/utils/branch.ts` tự dựng `RowView` từ `SharedTurn` (`branchRows`, dòng 8-23) song song với `features/chat/utils/history.ts:5` (`toRowView`), và `latestLeaf` (`branch.ts:26-33`) lặp logic "đi xuống con mới nhất" của chat. `shares` còn phụ thuộc `chat` qua `ChatMessages` và kiểu `RowView` (`shared-chat-screen.tsx:11`, `branch.ts:1`), một chiều.

## Rủi ro cho refactor (bộ test phải xanh)

- Test patch tên nội bộ: `backend/tests/api/tools/conftest.py` patch `turns.SPECS_BY_NAME` (dòng 81), `chat.TOOLS` (82), `service.PERSONAL_ALLOWED` (83-87) của `authorization.service`; `tests/api/files/*` patch `model_input.MAX_*`, `model_input._pages`, `generated.MAX_FILES_PER_TURN`; `tests/api/conversations/test_titles.py:59` patch `titles.suggest`.
- Test import trực tiếp từ module nội bộ: `conversations.repository` (`test_pause_resume.py:412`, `security/test_conversation_privacy.py:52`), `files.repository` (`test_model_input.py:137`), `files.model_input`, `files.cleanup`, `shares.copies` (`test_shares.py:250`), `conversations.{titles,search,context,interactions,tree}`, `authorization.{catalog,service}`.
- `app.tools` import trì hoãn `authorization.service`, `files.cleanup`, `shares.copies` (`tools/iam.py:14`, `tools/storage.py:87-88`).
- Không có ngưỡng coverage trong cấu hình; suite backend cần PostgreSQL 18 (`initdb`/`pg_ctl`) và dbmate.

## Bố cục test

`backend/tests/api/<module>` (kiểm tra qua HTTP, chủ yếu), `unit/` (15 tệp), `security/` (3 tệp: cách ly tổ chức, workspace, riêng tư cuộc trò chuyện), `integration/test_migrations.py`; `fixtures/` và `support/` chứa PostgreSQL tạm, client, storage, mail, AI giả. Tổng 51 tệp `test_*.py`. Frontend: 32 tệp vitest, 3 spec Playwright.

## Đánh giá nhanh

| Tiêu chí | Mức | Ghi chú |
|---|---|---|
| Đặt tên | tốt | nhất quán theo layer |
| Kích thước hàm/tệp | trung bình | `conversations/turns.py` 718 dòng, `ai/runtime/runner.py` 503, `ai/tools/web.py` 640 |
| Xử lý lỗi | tốt | `fail(...)` và `DomainError` chung (`common/exceptions/handlers.py`) |
| Có test | tốt | bao phủ API, bảo mật, migration |
| Trùng lặp | trung bình | `chat` và `shares` ở frontend (mục 6 ở trên) |
| Mã chết, TODO | tốt | 0 TODO/FIXME; 10 `eslint-disable` ở frontend, 2 `noqa`/`type: ignore` ở backend |

## Tài liệu

`AGENTS.md` ở gốc, `backend/AGENTS.md`, `frontend/AGENTS.md` mô tả kiến trúc rất kỹ; `docs/` có HLD/LLD, quyết định cơ sở dữ liệu, nhật ký sprint (bằng tiếng Việt). `backend/AGENTS.md:273` nêu cây thư mục "phản ánh repo tại thời điểm viết", không phải ràng buộc tự động.
