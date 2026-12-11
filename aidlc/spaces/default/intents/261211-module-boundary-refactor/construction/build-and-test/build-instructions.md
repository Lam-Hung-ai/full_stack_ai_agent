# Hướng dẫn build: gỡ vòng phụ thuộc và thêm kiểm tra ranh giới

Mọi lệnh chạy nguyên văn từ thư mục gốc của repo (`full_stack_ai_agent`). Các lệnh dưới đây là lệnh đã được chạy trong stage Build and Test này; nguồn là `code-generation-plan.md`, `unit-test-instructions.md` và `code-summary.md` của Code Generation.

## Cài phụ thuộc

```bash
uv sync --frozen --directory backend
pnpm --dir frontend install --frozen-lockfile
```

`--frozen` bắt buộc `uv.lock` và `pnpm-lock.yaml` khớp với `pyproject.toml` và `package.json`. Lần thay đổi này đã thêm `import-linter` vào nhóm dev của `backend/pyproject.toml` và `backend/uv.lock`; nếu hai tệp lệch nhau, `uv sync --frozen` thất bại.

## Thiết lập môi trường

- Python 3.14 và `uv`; Node.js 24 và `pnpm`.
- Test backend khởi chạy một cụm PostgreSQL tạm bằng `initdb` và `pg_ctl`, nên tệp nhị phân PostgreSQL phải nằm trên PATH (CI dùng PostgreSQL 18). Test migration cần thêm `dbmate`. Máy này đã có `initdb`, `pg_ctl` ở `/usr/bin` và `dbmate`.
- Test e2e dùng Chromium của Playwright. Nếu chưa cài: `pnpm --dir frontend exec playwright install chromium`.
- Không cần biến môi trường nào cho test backend. Việc kiểm tra hợp đồng API cần hai biến giả (xem bên dưới).

## Lệnh build và kiểm tra

Backend, kiểm tra tĩnh và ranh giới:

```bash
uv run --directory backend ruff check
uv run --directory backend pyrefly check
uv run --directory backend lint-imports
```

Backend không có bước biên dịch; "build" là cài phụ thuộc cùng ba kiểm tra trên và bộ test.

Frontend:

```bash
pnpm --dir frontend lint
pnpm --dir frontend typecheck
pnpm --dir frontend build
```

Hợp đồng API (cùng cách job `contract` trong CI): sinh lại client từ backend rồi xác nhận không có thay đổi dưới `frontend/src/generated`:

```bash
env DATABASE_URL=postgresql+psycopg://ci:ci@localhost:5432/ci JWT_SECRET=ci-only-placeholder-secret-not-used-0123456789 pnpm --dir frontend generate:api
git status --short -- frontend/src/generated
```

Lệnh `git status` không được in ra dòng nào.

## Kiểm tra build thành công

- `uv sync --frozen --directory backend` in "Checked N packages" và thoát 0.
- `ruff check` in "All checks passed!"; `pyrefly check` báo `0 errors`; `lint-imports` báo `Contracts: 13 kept, 0 broken.`
- `pnpm --dir frontend build` thoát 0 và liệt kê các route.
- `pnpm --dir frontend generate:api` thoát 0 và `git status` trên `frontend/src/generated` trống.

## Chạy test

Xem `unit-test-instructions.md` ở thư mục `construction/code-generation/` cho các lệnh theo phạm vi thay đổi, và `test-results.md` cùng thư mục này cho kết quả. Các lệnh toàn bộ bộ test:

```bash
uv run --directory backend pytest -q
pnpm --dir frontend test
pnpm --dir frontend e2e
```

## Xử lý sự cố thường gặp

- **`lint-imports` báo vi phạm sau khi thêm import:** đọc thông báo, nó nêu tên contract và chuỗi import (tệp và dòng). Cần dùng service công khai của module sở hữu dữ liệu thay vì repository, hoặc, với import đi ngược thứ tự lớp, đổi thiết kế; không thêm ngoại lệ tạm vào `ignore_imports` (xem `backend/AGENTS.md` mục 6).
- **`lint-imports` tạo thư mục `backend/.import_linter_cache`:** là bộ nhớ đệm của công cụ, tự có `.gitignore` bên trong; không commit.
- **Không chạy `ruff format src` trên toàn cây:** formatter viết lại cú pháp `except (A, B)` thành `except A, B` (cú pháp Python 3.14) ở nhiều tệp ngoài phạm vi. Dùng `ruff check` và `ruff format --check`.
- **ESLint báo import sâu vào feature khác:** import qua `@/features/<tên>` (tức `index.ts`); `@/features/auth/server` là ngoại lệ duy nhất (xem `frontend/AGENTS.md` mục 7).
- **Test backend không khởi động được PostgreSQL:** kiểm tra `initdb` và `pg_ctl` trên PATH và quyền ghi vào thư mục tạm.
- **Cảnh báo `permissions` của pnpm-workspace.yaml:** pnpm 12.4.2 không nhận khóa này; chỉ là cảnh báo, không ảnh hưởng kết quả.
