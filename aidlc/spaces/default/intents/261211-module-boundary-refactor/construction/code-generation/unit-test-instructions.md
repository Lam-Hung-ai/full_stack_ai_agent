# Hướng dẫn kiểm thử: gỡ vòng phụ thuộc và thêm kiểm tra ranh giới

Mọi lệnh chạy được nguyên văn từ thư mục gốc của repo (`full_stack_ai_agent`), không cần `cd`. Phương pháp `test-after`, chiến lược `minimal`, scope `refactor`: bộ test hiện có phải giữ xanh; công việc thêm 2 test mới và các kiểm tra ranh giới.

## Khung kiểm thử và điều kiện chạy

- Backend: `pytest` với `pytest-asyncio` (cấu hình ở `backend/pyproject.toml`, `testpaths = ["tests"]`, `asyncio_mode = "auto"`). Test API khởi chạy một cụm PostgreSQL tạm bằng `initdb` và `pg_ctl`, nên các tệp nhị phân của PostgreSQL phải nằm trên PATH, và `dbmate` phải cài sẵn (test migration áp `db/migrations` rồi so với `db/schema/schema.sql`). Môi trường này đã có `initdb`, `pg_ctl` (`/usr/bin`) và `dbmate`.
- Frontend: `vitest` (test), `eslint` (lint), `tsc` qua `next typegen` (typecheck), `next build`, và `playwright` (e2e, dùng backend giả `frontend/e2e/mock-backend.mjs`). e2e cần trình duyệt Chromium của Playwright; nếu chưa cài thì chạy `pnpm --dir frontend exec playwright install chromium` trước.
- Không có ngưỡng độ phủ nào được cấu hình hay yêu cầu cho scope này (không có `--cov` trong `pyproject.toml`; scope `refactor` không thêm sàn độ phủ). Nên không có chỉ tiêu độ phủ để Build and Test kiểm tra trên toàn bộ bộ test; chất lượng được kiểm bằng việc bộ test hiện có giữ xanh và không bị làm yếu.

## Test mới (2)

| Test | Tệp | Kiểm tra | Yêu cầu |
|---|---|---|---|
| `Principal` ở `app.common.principal` | `backend/tests/unit/test_principal.py` | import được từ `app.common.principal`, là kiểu bất biến (gán thuộc tính gây lỗi), và `app.common.dependencies.auth.Principal` là cùng một lớp | FR3.1 |
| operationId của endpoint tải tệp | `backend/tests/api/test_openapi.py` | `GET /api/v1/conversations/{conversation_id}/files/{file_id}` có `operationId` `files_download_file` và tag đầu tiên `Files` | FR1.4 |

## Lệnh chạy cho công việc này

Backend, test phủ các thao tác đã đổi (chạy sau Bước 7 và 9 của kế hoạch):

```bash
uv run --directory backend pytest -q tests/api/auth tests/api/organizations tests/api/files tests/api/conversations tests/api/shares tests/api/workspaces tests/api/test_openapi.py tests/security tests/unit/test_principal.py
```

Backend, kiểm tra tĩnh và ranh giới:

```bash
uv run --directory backend ruff check
uv run --directory backend pyrefly check
uv run --directory backend lint-imports
```

Frontend:

```bash
pnpm --dir frontend lint
pnpm --dir frontend typecheck
pnpm --dir frontend test
pnpm --dir frontend build
pnpm --dir frontend e2e
```

Hợp đồng API không đổi (giống job `contract` trong CI; sau lệnh này `git status` không được báo thay đổi nào dưới `frontend/src/generated`):

```bash
env DATABASE_URL=postgresql+psycopg://ci:ci@localhost:5432/ci JWT_SECRET=ci-only-placeholder-secret-not-used-0123456789 pnpm --dir frontend generate:api
```

## Mốc trước và so sánh sau (chạy hai lần, cùng một môi trường)

Yêu cầu FR6.1 đòi so sánh toàn bộ bộ test trước và sau thay đổi, nên hai lần chạy dưới đây là toàn bộ bộ test chứ không giới hạn theo thành phần. Lần một chạy ở Bước 1 trên cây chưa sửa, lần hai ở Bước 16.

```bash
uv run --directory backend pytest -q
```

Ghi số đạt, hỏng và bỏ qua của cả hai lần vào `code-summary.md`; không test nào được chuyển từ đạt sang hỏng, không test nào bị xóa hoặc làm yếu.

## Thử vi phạm có chủ đích (không commit)

Ở Bước 11 và 14, thêm tạm từng vi phạm, chạy lệnh tương ứng, xác nhận nó thất bại và thông báo nêu đúng nơi vi phạm, rồi hoàn tác:

- Backend: một import repository chéo module; một import đi ngược thứ tự lớp; một import module từ `app/common` ngoài danh sách ngoại lệ. Lệnh: `uv run --directory backend lint-imports`.
- Frontend: một import sâu `@/features/<tên>/...` từ tệp ngoài feature đó. Lệnh: `pnpm --dir frontend lint`.

## Hướng dẫn mock, stub và dữ liệu kiểm thử

- Không mock repository hay service của module khác: test API dùng cơ sở dữ liệu PostgreSQL tạm thật qua các fixture trong `backend/tests/fixtures/` (`database.py`, `client.py`, `auth.py`, `storage.py`, `mail.py`, `ai.py`). Kho lưu trữ, thư và agent dùng bản giả của các fixture đó.
- Tên nội bộ mà test hiện patch (`turns.SPECS_BY_NAME`, `chat.TOOLS` trong `tests/api/tools/conftest.py`) không đổi chỗ trong công việc này. Nếu một test hỏng vì import hay patch trỏ tới tên đã đổi, sửa chỗ trỏ mà giữ nguyên assertion.
- Dữ liệu kiểm thử do fixture tạo (người dùng, tổ chức, workspace, hội thoại, tệp); `test_principal.py` không cần cơ sở dữ liệu.
- Test migration (`backend/tests/integration/test_migrations.py`) không bị công việc này ảnh hưởng vì không có thay đổi lược đồ.
