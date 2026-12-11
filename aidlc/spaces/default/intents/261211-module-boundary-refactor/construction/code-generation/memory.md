<!-- INVARIANT: examples are single-line HTML comments so a fresh template parses to total=0 (MEMORY_EMPTY). Do NOT un-comment or split across lines. t100 guards this. -->
> This file is kept up to date automatically while the stage runs.

## Interpretations
<!-- example: 2026-05-29T10:14:32Z — chose REST over GraphQL; the consuming team only needs CRUD, revisit if subscriptions land -->
- 2026-12-11T09:25:00Z — Kết quả cuối: backend `pytest -q` 336 đạt, 0 hỏng, 0 bỏ qua (332 mốc cộng 4 test mới); `ruff check`, `pyrefly check` (0 lỗi) và `lint-imports` (13 contract giữ, 0 vỡ) sạch. Frontend: `lint`, `typecheck` sạch, `test` 144 đạt, `build` thành công, `e2e` 15 đạt; `pnpm generate:api` không đổi tệp nào dưới `frontend/src/generated`.
- 2026-12-11T09:25:00Z — `workspaceKeys` trong `features/workspaces/index.ts` trước đây re-export qua `hooks/use-workspaces.ts` (có `"use client"`); server component nhập qua barrel sẽ nhận client reference thay vì giá trị. Đổi sang re-export thẳng từ `utils/workspace-keys` (BR5.2). Tệp hook vẫn tự re-export như cũ.
- 2026-12-11T09:25:00Z — import-linter 2.17 (grimp 3.20): `layers` kiểm cả import gián tiếp qua `app.common`, `forbidden` có `allow_indirect_imports`, `ignore_imports` không cần ký tự đại diện (đã liệt kê từng cạnh); chạy lần đầu không có cạnh ngược nào ngoài thiết kế. Bỏ tạm ngoại lệ `auth.py -> auth.service` thì `layers` vỡ đúng ở các đường `*.router -> common.dependencies.auth -> auth.service` (đã khôi phục), xác nhận ngoại lệ là cần thiết.
- 2026-12-11T09:14:43Z — Mốc Step 1 (cây chưa sửa): backend `pytest -q` 332 đạt, 0 hỏng, 0 bỏ qua (59,5 giây). Frontend: `lint` sạch, `typecheck` sạch, `test` 32 tệp, 144 test đạt, 0 hỏng, `build` thành công.

## Deviations
<!-- example: 2026-05-29T10:14:32Z — skipped the optional caching layer the stage prose suggested; the dataset is small enough that it adds risk -->
- 2026-12-11T09:19:48Z — Lỡ chạy `ruff format src` toàn cây (không nằm trong kế hoạch); nó viết lại 7 tệp ngoài phạm vi (cú pháp `except A, B` kiểu Python 3.14). Đã sửa tay từng chỗ về đúng như ban đầu; `git diff` xác nhận các tệp đó không còn thay đổi. Từ đó chỉ chạy `ruff check` và `ruff format --check`.
- 2026-12-11T09:19:48Z — Lỡ dùng một đoạn `python3` để ghi `backend/src/app/modules/shares/copies.py` (trái quy tắc ghi tệp bằng công cụ tệp). Nội dung đã được rà lại bằng `git diff` và đúng ý đồ của bước 6; các lần sửa sau đều dùng công cụ Edit/Write.
- 2026-12-11T09:19:48Z — `CopyService._target_workspace`: mã cũ gọi `personal[0]["id"]` (IndexError nếu không có không gian cá nhân). WS1 trả `None` khi không có, nên nhánh này giờ trả 404 `share_not_found`. Trường hợp không thể xảy ra trong thực tế (trigger tạo không gian cá nhân khi tạo người dùng), nhưng là chỗ khác biệt duy nhất.
- 2026-12-11T09:19:48Z — `ConversationService.turn_tree` trả `Sequence[RowMapping]` thay vì `list[...]` vì tên `list` bị method `ConversationService.list` che (pyrefly báo `not-a-type`); `ShareService._fill` đổi kiểu tham số `tree` thành `Sequence[RowMapping]` theo.

## Tradeoffs
<!-- example: 2026-05-29T10:14:32Z — picked TDD over BDD this run; the team is unit-first and the domain is well-understood -->

## Open questions
<!-- example: 2026-05-29T10:14:32Z — confirm the retention window with compliance before the next stage hardens the schema -->
