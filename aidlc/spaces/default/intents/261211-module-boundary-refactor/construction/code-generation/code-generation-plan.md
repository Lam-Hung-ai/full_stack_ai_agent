# Kế hoạch sinh mã: gỡ vòng phụ thuộc và thêm kiểm tra ranh giới

## Summary

- Builds: gỡ vòng phụ thuộc `conversations` ↔ `files`, thay 10 import repository chéo module bằng 14 thao tác công khai trên service, chuyển `Principal` ra `app/common/`, và thêm kiểm tra ranh giới tự động (`import-linter` ở backend, `no-restricted-imports` ở frontend) chạy trong cả hai pipeline CI.
- Touches: `backend/src/app/modules/{auth,authorization,workspaces,files,conversations,members,shares}/`, `backend/src/app/common/`, `backend/src/app/main.py`, `backend/pyproject.toml` và `uv.lock`, `backend/tests/`, `frontend/src/features/*/index.ts`, `frontend/src/app/`, `frontend/eslint.config.mjs`, `.github/workflows/ci.yml`, `.gitlab-ci.yml`, `backend/AGENTS.md`, `frontend/AGENTS.md`.
- Tests: 2 test mới (OpenAPI của endpoint tải tệp và kiểu `Principal`); phần còn lại dùng bộ test hiện có làm bằng chứng không đổi hành vi, cộng với kiểm tra ranh giới và thử vi phạm có chủ đích (không commit).

Không có thay đổi lược đồ hay mô hình dữ liệu (không bảng, cột hay migration nào), nên kế hoạch không có mục `## Assumptions`.

## Bối cảnh và đầu vào

- Đây là công việc zero-Unit (scope refactor, không có `unit-of-work.md`): thiết kế lấy từ `functional-spec.md`, `rules.md` và `entities.md` của Functional Design; yêu cầu lấy từ `requirements.md`. Các tên `FR`, `BR`, mã thao tác `F1`–`F5`, `C1`–`C3`, `WS1`–`WS2`, `A1`–`A3`, `Z1` dưới đây là của các tài liệu đó.
- Phương pháp kiểm thử: `test-after`, chiến lược `minimal`, scope `refactor` (không có ngưỡng độ phủ riêng; bộ test hiện có phải giữ xanh). Mỗi lớp được viết xong rồi mới chạy test của lớp đó.
- Công cụ tài liệu thư viện không dùng được trong phiên này, nên khả năng của `import-linter` (loại contract, ký tự đại diện trong `ignore_imports`, kiểm import gián tiếp của `layers`) được kiểm bằng cách chạy công cụ thật ở Bước 11 (BR4.8).
- Mã ứng dụng viết thẳng vào cây làm việc (nhánh hiện tại); không tạo commit, không đổi nhánh.

## Tệp có sẵn của người dùng mà kế hoạch này sửa (nêu rõ theo quy tắc của stage)

Những tệp này có từ trước khi công việc bắt đầu; kế hoạch sửa chúng vì yêu cầu đã duyệt cần (FR4.1, FR4.3, FR5.1, FR7.1), và chỉ sửa đúng phần nêu:

| Tệp | Phần sửa | Yêu cầu |
|---|---|---|
| `backend/pyproject.toml`, `backend/uv.lock` | thêm `import-linter` vào nhóm dev và cấu hình `[tool.importlinter]` | FR4.1 |
| `.github/workflows/ci.yml` | thêm một bước `uv run lint-imports` ở job backend | FR4.3 |
| `.gitlab-ci.yml` | thêm `uv run lint-imports` vào chuỗi lệnh của job backend | FR4.3 |
| `frontend/eslint.config.mjs` | thêm các khối `no-restricted-imports` | FR5.1 |
| `backend/AGENTS.md` mục 6, `frontend/AGENTS.md` mục 7 | cập nhật cho khớp công cụ | FR7.1 |

## Các bước

- [x] **Step 1: Lấy mốc test trước khi sửa (cấu hình sẵn có, chưa đổi mã).** Xác nhận bộ chạy test hiện có và ghi lệnh chạy trong `unit-test-instructions.md`. Chạy trên cây chưa sửa, trong cùng một môi trường (PostgreSQL với `initdb` và `pg_ctl` trên PATH, `dbmate`): `uv run --directory backend pytest -q` và các lệnh frontend `pnpm --dir frontend lint`, `typecheck`, `test`, `build`. Ghi số test đạt, hỏng và bỏ qua vào nhật ký giai đoạn (`memory.md`), rồi chép vào `code-summary.md` ở Bước 16. Nếu mốc đã có test hỏng sẵn, dừng và báo người dùng trước khi sửa. (FR6.1, BR6.1, BR6.2)

- [x] **Step 2: Cấu trúc dự án, đưa `Principal` ra `common`.** Tạo `backend/src/app/common/principal.py` chứa `Principal` (frozen dataclass: `id`, `family_id`, `name`, `email`, `is_superuser`) giữ nguyên các trường và docstring. `backend/src/app/common/dependencies/auth.py` import lại tên đó (đường import cũ trong test vẫn dùng được). Đổi import `Principal` sang `app.common.principal` ở: `modules/conversations/connect.py`, `modules/conversations/service.py`, `modules/conversations/turns.py`, `modules/files/service.py`, `modules/folders/service.py`, `modules/llm/service.py`, `modules/members/service.py`, `modules/organizations/service.py`, `modules/shares/copies.py`, `modules/shares/service.py`. (FR3.1, BR3.1)

- [x] **Step 3: Thao tác công khai của `auth`, `authorization`, `workspaces` (lớp nghiệp vụ).** Thêm A1 `AuthService.account_exists(email)`, A2 `AuthService.mark_email_verified(user_id)` (không commit), A3 `AuthService.session_principal(user_id, family_id)` (trả `Principal` hoặc rỗng khi người dùng không có, không hoạt động, hoặc phiên không còn sống); Z1 `AuthorizationService.permissions_of_roles(organization_id, role_ids)` (chuyển logic từ `MemberService._permissions_of_roles`, ngữ nghĩa không đổi); WS1 `WorkspaceService.personal_workspace_id(user_id)` và WS2 `WorkspaceService.organization_workspace_id(user_id, organization_id)` (rỗng khi không có), giữ nguyên ngữ nghĩa truy vấn của mã hiện có. `common/dependencies/auth.py` (`_authenticate`) gọi A3 và ánh xạ kết quả rỗng thành 401 `session_revoked`; thứ tự giữ nguyên: đọc token, kiểm tra CSRF (cookie, phương thức không an toàn), giải mã, tra Principal. (FR2.2, FR3.2, BR2.8, BR2.9, BR2.10, BR3.2, BR3.3)

- [x] **Step 4: Thao tác công khai của `files` (lớp nghiệp vụ).** Thêm `CopySource` vào `modules/files/schemas.py` (bucket, original_name, content_type, size_bytes, checksum_sha256). Thêm vào `FileService` (không cần kho lưu trữ cho F1–F4): F1 `link_to_turn(turn_id, file_ids)`, F2 `links_of(conversation_id)`, F3 `private_by_ids(ids)`, F4 `add_copy_of(source: CopySource, workspace_id, uploaded_by)` trả id tệp mới (tạo id mới, khóa đối tượng bằng `file_key`, chế độ private), F5 `conversation_file_link(conversation_id, file_id)` (thay cho `download`, không kiểm quyền hội thoại; docstring ghi điều kiện tiên quyết "người gọi đã chạy require_owned"). Bỏ import `ConversationService` khỏi `modules/files/service.py`. (FR1.1, FR2.2, BR1.1, BR1.4, BR2.7)

- [x] **Step 5: Thao tác công khai của `conversations` (lớp nghiệp vụ).** Thêm `CopiedTurn` vào `modules/conversations/schemas.py` (id, parent_id, role, status, content, file_ids). Thêm vào `ConversationService`: C1 `turn_tree(conversation_id)`, C2 `create_copy_target(workspace_id, owner_user_id, title)`, C3 `write_copied_tree(conversation_id, owner_user_id, turns, current_turn_id)` (lượt có tệp: chèn `pending`, liên kết bằng F1, đặt trạng thái gốc; lượt không có tệp: chèn thẳng; sau cùng đặt lượt hiện tại). (FR2.2, FR2.3, BR2.5, BR2.6, BR2.7)

- [x] **Step 6: Thay 10 import repository chéo module.** Đổi các nơi gọi sang thao tác ở Bước 3 đến 5, giữ nguyên hành vi, phiên và giao dịch: `modules/conversations/export.py` (F2), `modules/conversations/turns.py` (F1 thay `FileRepository.link`), `modules/members/service.py` (A1, A2, Z1), `modules/shares/service.py` (C1, F3, F2), `modules/shares/copies.py` (WS1/WS2 trong `_target_workspace`, C2, F4 với `CopySource`, và C3 với danh sách `CopiedTurn` dựng bằng `remap_bundle`; giữ thứ tự: hội thoại đích, job, tệp, lượt, lượt hiện tại, commit), và `common/dependencies/auth.py` (đã xong ở Bước 3). Sau bước này không còn câu `from app.modules.<B>.repository` nào trong `modules/<A>/` với A khác B. (FR2.1, FR2.2, FR2.3, BR2.1 đến BR2.10)

- [x] **Step 7: Viết và chạy test của lớp nghiệp vụ (test-after).** Thêm `backend/tests/unit/test_principal.py`: `Principal` import được từ `app.common.principal`, là kiểu bất biến, và đường import cũ `app.common.dependencies.auth.Principal` trỏ cùng một lớp (FR3.1). Chạy các bộ test có sẵn phủ các thao tác đã đổi: `uv run --directory backend pytest -q tests/api/auth tests/api/organizations tests/api/files tests/api/conversations tests/api/shares tests/api/workspaces tests/security tests/unit/test_principal.py`. Mọi test phải đạt; nếu một test hỏng vì trỏ tới tên đã đổi, sửa chỗ trỏ cho đúng mà giữ nguyên assertion (BR6.2, BR6.3). (FR2.2, FR2.3, FR3.1, FR3.2, FR6.2)

- [x] **Step 8: Lớp API, dời endpoint tải tệp.** Trong `modules/conversations/router.py` tạo router riêng `files_router = APIRouter(tags=["Files"])` với endpoint `GET /conversations/{conversation_id}/files/{file_id}`, hàm tên `download_file`, `response_model=DownloadResponse`; hàm gọi `ConversationService.require_owned` rồi F5. Lắp `files_router` trong `backend/src/app/main.py` cạnh router của conversations (không gộp vào router có tag `Conversations`, để `operationId` vẫn là `files_download_file`). Xóa endpoint khỏi `modules/files/router.py` và import không còn dùng. (FR1.1, FR1.2, FR1.4, BR1.2, BR1.3, BR1.5)

- [x] **Step 9: Viết và chạy test của lớp API (test-after).** Thêm vào `backend/tests/api/test_openapi.py` một test: `("get", "/api/v1/conversations/{conversation_id}/files/{file_id}")` có `operationId` bằng `files_download_file` và tag đầu tiên là `Files` (FR1.4). Chạy `uv run --directory backend pytest -q tests/api/test_openapi.py tests/api/files tests/security` (test tải tệp hiện có ở `tests/api/files/test_files.py::test_download_needs_the_chat_and_the_link` phải đạt). Chạy `pnpm --dir frontend generate:api` với `DATABASE_URL` và `JWT_SECRET` giả như job `contract` trong CI rồi xác nhận `git status` không báo thay đổi nào dưới `frontend/src/generated` (NFR2, BR1.5). (FR1.2, FR1.4)

- [x] **Step 10: Kiểm tra ranh giới backend (cấu hình công cụ).** Thêm `import-linter` vào nhóm dev: `uv add --directory backend --dev import-linter` (cập nhật `pyproject.toml` và `uv.lock` cùng lúc). Viết `[tool.importlinter]` trong `backend/pyproject.toml`: một contract `layers` trên các module `app.modules.*` theo thứ tự members, shares, conversations, ai, files, folders, organizations, auth, authorization, llm, users, workspaces; 11 contract cấm import trực tiếp `repository` của từng module có repository (không có `ai`), `allow_indirect_imports` bật; một contract cấm `app.common` import `app.modules`. Danh sách ngoại lệ (`ignore_imports`) chỉ gồm các cạnh từ `app.common.dependencies.{auth,workspace,organization}` tới `auth.service`, `workspaces.service` và `workspaces.schemas` (cạnh tới `workspaces` chỉ cho contract `app.common`). Chạy `uv run --directory backend lint-imports`; nếu công cụ báo một cạnh ngược không có trong bảng phụ thuộc của thiết kế, dừng và báo người dùng thay vì tự đảo thứ tự (BR4.8). (FR4.1, BR4.1, BR4.2, BR4.3, BR4.6, BR4.7, BR4.8, BR4.9)

- [x] **Step 11: Thử các vi phạm để chứng minh kiểm tra chặn được (không commit).** Lần lượt thêm tạm ba vi phạm, chạy `uv run --directory backend lint-imports`, xác nhận lệnh thoát khác 0 và thông báo nêu đúng contract, rồi hoàn tác từng vi phạm và xác nhận lệnh lại thoát 0: (a) một câu import `app.modules.files.repository` trong một tệp của `modules/shares`; (b) một import từ module dưới lên module trên, ví dụ `modules/files/service.py` import `app.modules.conversations.service`; (c) một import `app.modules.*` trong một tệp `app/common/` ngoài danh sách ngoại lệ. Cây mã cuối không chứa vi phạm nào. (FR4.2, BR4.4)

- [x] **Step 12: CI, thêm bước kiểm tra vào cả hai pipeline.** `.github/workflows/ci.yml` job `backend`: thêm `- run: uv run lint-imports` sau `uv run pyrefly check`. `.gitlab-ci.yml` job backend: thêm `uv run lint-imports` vào chuỗi `bash -c` sau `uv run pyrefly check`. Không đổi gì khác trong hai tệp. (FR4.3, BR4.5)

- [x] **Step 13: Lớp frontend, bề mặt công khai và nơi gọi.** Thêm export vào các `index.ts`: `sessionKey` (`features/auth`), kiểu `WorkspaceList` (`features/workspaces`), `chatKeys` (`features/chat`), `getSharedConversation` và `shareKey` (`features/shares`), mỗi ký hiệu export riêng lẻ. Đổi 6 dòng import: `app/(app)/layout.tsx` dòng 8 sang `@/features/auth` và dòng 12 sang `@/features/workspaces`; `app/(app)/c/[conversationId]/page.tsx` dòng 5 sang `@/features/chat`; `app/(public)/s/[token]/page.tsx` dòng 6 và 7 sang `@/features/shares`; `features/auth/server.ts` dòng 7 sang `@/features/workspaces` (import kiểu). Dòng `app/(app)/layout.tsx:7` (`@/features/auth/server`) giữ nguyên. (FR5.2, BR5.2, BR5.3, BR5.4)

- [x] **Step 14: Lớp frontend, rule ESLint và nghiệm thu.** Thêm vào `frontend/eslint.config.mjs` các khối `no-restricted-imports` (một khối cho tệp ngoài `src/features/**` và một khối cho mỗi feature trong `admin`, `auth`, `chat`, `organizations`, `shares`, `workspaces`, cho phép import sâu vào chính feature đó) cấm `@/features/*/*` trừ `@/features/auth/server`. Chạy `pnpm --dir frontend lint`, `typecheck`, `test`, `build` và `e2e`; thêm tạm một import sâu vào một tệp ngoài feature, xác nhận lint báo lỗi nêu tệp và dòng, rồi gỡ nó. Nếu mẫu phủ định không hoạt động, sửa cấu hình cho đến khi thử nghiệm đúng; không bỏ ngoại lệ. (FR5.1, FR5.3, BR5.1, BR5.5, BR5.6)

- [x] **Step 15: Tài liệu.** Cập nhật `backend/AGENTS.md` mục 6 và `frontend/AGENTS.md` mục 7 cho khớp công cụ: các contract, thứ tự lớp, ngoại lệ chính thức (ba tệp `common/dependencies` và `@/features/auth/server`), lệnh chạy cục bộ (`uv run lint-imports`, `pnpm lint`). Chỉ sửa các mục này. (FR7.1, BR7.1)

- [x] **Step 16: Xác minh cuối, tóm tắt mã và truy vết.** Chạy lại toàn bộ bộ test và so với mốc ở Bước 1: `uv run --directory backend pytest -q` và `ruff check`, `pyrefly check`, `lint-imports`; frontend `lint`, `typecheck`, `test`, `build`, `e2e`. Không test nào chuyển từ đạt sang hỏng. Viết `code-summary.md` (tệp đã tạo hoặc sửa, quyết định chính, số liệu so mốc, test đã viết nhưng chưa chạy kèm lý do, lệch kế hoạch) và `traceability.json`. (FR6.1, FR6.2, NFR1, NFR2, NFR6)

## Truy vết bước tới yêu cầu và thiết kế

| Bước | Yêu cầu | Quy tắc thiết kế |
|---|---|---|
| 1 | FR6.1 | BR6.1, BR6.2 |
| 2 | FR3.1 | BR3.1 |
| 3 | FR2.2, FR3.2 | BR2.8, BR2.9, BR2.10, BR3.2, BR3.3 |
| 4 | FR1.1, FR2.2 | BR1.1, BR1.4, BR2.7 |
| 5 | FR2.2, FR2.3 | BR2.5, BR2.6, BR2.7 |
| 6 | FR2.1, FR2.2, FR2.3 | BR2.1 đến BR2.4, BR2.8 đến BR2.10 |
| 7 | FR2.2, FR2.3, FR3.1, FR3.2, FR6.2 | BR6.2, BR6.3 |
| 8 | FR1.1, FR1.2, FR1.4 | BR1.2, BR1.3, BR1.5 |
| 9 | FR1.2, FR1.4 | BR1.3, BR1.5 |
| 10 | FR4.1 | BR4.1, BR4.2, BR4.3, BR4.6, BR4.7, BR4.8, BR4.9 |
| 11 | FR4.2 | BR4.4 |
| 12 | FR4.3 | BR4.5 |
| 13 | FR5.2 | BR5.2, BR5.3, BR5.4 |
| 14 | FR5.1, FR5.3 | BR5.1, BR5.5, BR5.6 |
| 15 | FR7.1 | BR7.1 |
| 16 | FR6.1, FR6.2 | BR6.1, BR6.2, BR6.3 |

FR3.3 (ngoại lệ chính thức của `common/dependencies`) được thực thi ở Bước 10 (`ignore_imports`) và ghi tài liệu ở Bước 15.

## Testing Contract

```json
{
  "version": 1,
  "methodology": "test-after",
  "source": "org",
  "ordering": "implement each applicable testable layer, then write and run that layer's tests.",
  "scope": "refactor",
  "test_strategy": "minimal",
  "project_type": "brownfield",
  "applicable_notes": [
    {
      "layer": "org",
      "text": "We treat tests as a first-class deliverable in every Bolt. The specific\nmethodology (TDD, BDD, ATDD, or classic test-after) is affirmed at\npractices-discovery and recorded in `team.md` under this heading with explicit\n`Methodology` and `Ordering` fields; Code Generation resolves those fields\nindependently from coverage, tooling, and scope notes.\n\nWhen no posture has been affirmed, our default per scope is:\n- **Methodology**: test-after\n- **Ordering**: implement each applicable testable layer, then write and run\n  that layer's tests.\n- `mvp`, `enterprise`, `feature`, `infra` add an 80% line-coverage\n  floor and CI execution before merge.\n- `bugfix`, `security-patch` add a targeted regression for the specific\n  bug/vulnerability and require the existing suite to remain green.\n- `express` uses the Minimal strategy: requirement-driven unit tests (one per\n  requirement, with a happy-path floor per component); existing tests remain\n  green.\n- `poc`, `refactor`, `workshop`, `classic` add no extra new-test floor and require the\n  existing suite to remain green.\n\nThe active `Test Strategy` still applies in every scope and determines test\nvolume/types. Scope floors are additive; they never reduce or replace the\nselected strategy.\n\nBuild and Test verifies defined coverage floors and affirmed quality targets;\nthey may not be weakened to make a step pass.\n\nAffirm a stricter posture in `team.md` if the team commits to one."
    }
  ],
  "obligations": {
    "strategy": "minimal",
    "strategy_volume": [
      "One verifiable test per requirement at the narrowest effective level.",
      "At least one happy-path unit test per component.",
      "Unit tests are the default; a bugfix/security scope floor may require an integration or E2E regression when that is the narrowest level that reproduces the defect."
    ],
    "scope_floor": [
      "Keep the existing test suite green.",
      "This scope adds no extra new-test floor beyond the selected test strategy."
    ],
    "combination_rule": "Apply every selected-strategy obligation and every scope-floor obligation; neither replaces the other, and a targeted scope regression may add the narrowest necessary test type beyond the strategy default."
  },
  "plan_profile": {
    "methodology": "test-after",
    "runner_step": "Verify the existing test runner/configuration and record the exact unit-scoped command.",
    "runner_ready_before_first_test": true,
    "testable_layers": [
      "Data model / database behavior",
      "Repository / data access",
      "Business logic",
      "API / endpoint",
      "Frontend behavior"
    ],
    "steps": [
      "Project structure and production configuration skeleton.",
      "Verify the existing test runner/configuration and record the exact unit-scoped command.",
      "Data model / database behavior - implement.",
      "Data model / database behavior - write and run its tests after implementation.",
      "Repository / data access - implement.",
      "Repository / data access - write and run its tests after implementation.",
      "Business logic - implement.",
      "Business logic - write and run its tests after implementation.",
      "API / endpoint - implement.",
      "API / endpoint - write and run its tests after implementation.",
      "Frontend behavior - implement.",
      "Frontend behavior - write and run its tests after implementation.",
      "Environment/build configuration.",
      "Documentation and traceability."
    ]
  },
  "input_sha256": "sha256:0d8b164a5bff2fb518cf2ac27a960cbd6832c6fafd6d7d614ae84333bd43b828",
  "contract_sha256": "sha256:0dee2cfbc94226c7ee8301c26c6f7af074674b22285ec8dbda397dbb28e59908"
}
```
