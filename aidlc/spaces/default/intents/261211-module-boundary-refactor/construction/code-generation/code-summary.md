# Tóm tắt mã: gỡ vòng phụ thuộc và thêm kiểm tra ranh giới

Mã đã được sinh theo kế hoạch 16 bước đã duyệt (`code-generation-plan.md`). Không có commit, không đổi nhánh; mọi thay đổi nằm trong cây làm việc trên nhánh `main`. Không có thay đổi lược đồ cơ sở dữ liệu.

## Tệp đã tạo hoặc sửa

**Backend, `common` và xác thực**
- `backend/src/app/common/principal.py` (mới): kiểu `Principal` bất biến.
- `backend/src/app/common/dependencies/auth.py`: dựng `Principal` qua `AuthService.session_principal`, ánh xạ kết quả rỗng thành 401 `session_revoked`; thứ tự đọc token, kiểm tra CSRF, giải mã, tra Principal không đổi; import lại `Principal` nên đường import cũ trong test vẫn dùng được.
- `backend/src/app/modules/{conversations/connect.py, conversations/service.py, conversations/turns.py, files/service.py, folders/service.py, llm/service.py, members/service.py, organizations/service.py, shares/copies.py, shares/service.py}`: import `Principal` từ `app.common.principal`.

**Backend, 14 thao tác công khai mới (entities.md)**
- `auth/service.py`: `account_exists`, `mark_email_verified` (không commit), `session_principal`.
- `authorization/service.py`: `permissions_of_roles`.
- `workspaces/service.py`: `personal_workspace_id`, `organization_workspace_id`.
- `files/service.py` và `files/schemas.py`: `link_to_turn`, `links_of`, `private_by_ids`, `add_copy_of` (nhận `CopySource`, trả id tệp mới), `conversation_file_link` (thay `download`, không kiểm quyền hội thoại); thêm `CopySource`.
- `conversations/service.py` và `conversations/schemas.py`: `turn_tree`, `create_copy_target`, `write_copied_tree` (luật lượt tạm, liên kết tệp, hoàn tất nằm trọn ở đây); thêm `CopiedTurn`.

**Backend, thay 10 import repository chéo module**
- `conversations/export.py`, `conversations/turns.py`, `members/service.py`, `shares/service.py`, `shares/copies.py`, `common/dependencies/auth.py`. Không còn câu `from app.modules.<B>.repository` nào trong `modules/<A>/` với A khác B.

**Backend, dời endpoint tải tệp**
- `conversations/router.py`: router riêng `files_router` (tag `Files`) có `download_file`; `files/router.py` không còn endpoint này; `main.py` lắp router mới. `files` không còn import `conversations`.

**Công cụ kiểm tra ranh giới và CI**
- `backend/pyproject.toml` và `backend/uv.lock`: thêm `import-linter` (nhóm dev) và 13 contract: một `layers` (thứ tự members, shares, conversations, ai, files, folders, organizations, auth, authorization, llm, users, workspaces), 11 contract cấm import trực tiếp `repository` của từng module có repository, một contract cho `app.common`. Ngoại lệ liệt kê từng cạnh (không ký tự đại diện): một cạnh `common.dependencies.auth` tới `auth.service` cho `layers`, năm cạnh cho `app.common`.
- `.github/workflows/ci.yml` và `.gitlab-ci.yml`: thêm `uv run lint-imports` sau `pyrefly check` ở job backend.

**Frontend**
- `frontend/src/features/{auth,workspaces,chat,shares}/index.ts`: thêm `sessionKey`, `WorkspaceList`, `chatKeys`, `getSharedConversation`, `shareKey`; `workspaceKeys` được re-export thẳng từ module thuần.
- `frontend/src/app/(app)/layout.tsx`, `frontend/src/app/(app)/c/[conversationId]/page.tsx`, `frontend/src/app/(public)/s/[token]/page.tsx`, `frontend/src/features/auth/server.ts`: đổi 6 dòng import sâu sang `index.ts`.
- `frontend/eslint.config.mjs`: các khối `no-restricted-imports` (một cho tệp ngoài `src/features/**`, mỗi feature một khối cho phép import sâu vào chính nó), ngoại lệ duy nhất `@/features/auth/server`.

**Tài liệu và test**
- `backend/AGENTS.md` mục 6 và `frontend/AGENTS.md` mục 7: thêm mục mô tả kiểm tra ranh giới, thứ tự lớp, ngoại lệ chính thức và lệnh chạy.
- Test mới: `backend/tests/unit/test_principal.py` (3 test) và một test trong `backend/tests/api/test_openapi.py`.

## Quyết định thực hiện chính

- Ngoại lệ `common.dependencies.auth -> auth.service` là cần thiết cho contract `layers`: khi bỏ tạm nó, contract vỡ trên `workspaces`, `users`, `authorization` và `llm` qua chuỗi `*.router -> common.dependencies.auth -> auth.service`. Đã khôi phục.
- Lần chạy đầu `lint-imports` không báo cạnh ngược nào ngoài thiết kế, nên thứ tự lớp giữ nguyên.
- `import-linter` 2.17 (grimp 3.20): `layers` kiểm cả import gián tiếp, contract `forbidden` có `allow_indirect_imports`, và danh sách `ignore_imports` không cần ký tự đại diện. Giả định A1 trong yêu cầu được xác nhận bằng cách chạy công cụ.
- `ConversationService.turn_tree` trả `Sequence[RowMapping]` vì tên `list` bị method `ConversationService.list` che trong lớp; `ShareService._fill` đổi kiểu tham số `tree` theo.
- `ConversationService.write_copied_tree` tự đặt `current_turn_id` của hội thoại, lọc theo `owner_user_id`, giống lời gọi `ConversationRepository.update` trước đây.

## Kết quả kiểm thử

| Hạng mục | Mốc trước khi sửa | Sau khi sửa |
|---|---|---|
| Backend `pytest -q` | 332 đạt, 0 hỏng, 0 bỏ qua | 336 đạt, 0 hỏng, 0 bỏ qua (4 test mới) |
| Backend `ruff check` | sạch | sạch |
| Backend `pyrefly check` | 0 lỗi | 0 lỗi (9 lỗi bị bỏ qua bằng chú thích) |
| Backend `lint-imports` | chưa có | 13 contract giữ, 0 vỡ |
| Frontend `lint`, `typecheck` | sạch | sạch |
| Frontend `test` | 144 đạt | 144 đạt |
| Frontend `build` | thành công | thành công |
| Frontend `e2e` | không chạy ở mốc | 15 đạt |
| `pnpm generate:api` | không có thay đổi | không đổi tệp nào dưới `frontend/src/generated` |

Phần đã được kiểm lại độc lập khi gom kết quả: `pytest -q` (336 đạt), `ruff check`, `pyrefly check`, `lint-imports`, `pnpm lint`, `pnpm typecheck`. Phần còn lại (frontend `test`, `build`, `e2e` và `generate:api`) dựa trên số liệu developer ghi trong nhật ký giai đoạn.

Thử vi phạm có chủ đích (đã hoàn tác, cây cuối không còn vi phạm, `lint-imports` thoát 0):
- Import `app.modules.files.repository` trong `shares/links.py`: thoát 1, contract "No module imports the repository of files" vỡ, nêu `shares.links -> files.repository (l.10)`.
- `files/policy.py` import `conversations.service`: thoát 1, contract "Modules import downwards only" vỡ, nêu đúng chuỗi import.
- `common/logging.py` import `app.modules.llm.service`: thoát 1, contract "app.common does not import the modules" vỡ, nêu `app.common.logging -> app.modules.llm.service (l.8)`.
- ESLint: import sâu từ tệp ngoài feature và import sâu sang feature khác đều báo lỗi nêu tệp và dòng; import sâu vào chính feature của tệp và `@/features/auth/server` được cho phép.

## Test viết nhưng chưa chạy

Không có. Số lượng test mới (4) nhiều hơn kế hoạch (2): `test_principal.py` có 3 test (bất biến, đường import cũ là cùng một lớp, thiếu trường thì lỗi) thay vì một.

## Lệch so với kế hoạch

- Developer lỡ chạy `ruff format src` trên toàn cây, làm 7 tệp ngoài phạm vi đổi cú pháp `except`; đã khôi phục từng chỗ và `git diff` xác nhận các tệp đó không còn thay đổi. Sau đó chỉ dùng `ruff check` và `ruff format --check`.
- Developer lỡ dùng một đoạn `python3` để ghi `shares/copies.py`, trái quy tắc ghi tệp bằng công cụ tệp; nội dung đã được rà bằng `git diff` và khớp ý đồ của Bước 6.
- `workspaceKeys` trước đây được re-export qua tệp hook có `"use client"`, nên server component nhập qua `index.ts` sẽ nhận một client reference thay cho giá trị; đã đổi sang re-export thẳng từ `utils/workspace-keys` (kế hoạch giả định nó đã an toàn).
- `WorkspaceService.personal_workspace_id` trả rỗng khi người dùng không có không gian cá nhân, nên `CopyService._target_workspace` giờ trả 404 `share_not_found`; mã cũ gây `IndexError` ở trường hợp này. Trong thực tế không xảy ra vì một trigger luôn tạo không gian cá nhân, nhưng đây là điểm khác biệt hành vi duy nhất.
- Bước 16 do conductor tick sau khi developer trả; Bước 15 developer đã làm nhưng chưa tick.
- Mốc ban đầu của frontend không gồm `e2e`, nên `e2e` không có so sánh trước sau (15 test đạt ở lần cuối).
