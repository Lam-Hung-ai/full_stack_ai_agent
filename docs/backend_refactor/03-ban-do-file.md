# 03. Bản đồ file

Đường dẫn tính từ `backend/src/app/`. Bản đồ lấy từ bản thử đã chạy xanh, không phải dự kiến.

Cách đọc cột **Việc**:

- **Dời**: `git mv`, nội dung không đổi ngoài dòng import.
- **Tách**: nội dung chia sang nhiều file; xem bảng symbol.
- **Viết lại**: có thiết kế mới, xem [04](04-thiet-ke-chi-tiet.md).
- **Sửa import**: giữ chỗ, giữ tên.

## `common` và `config`

| File cũ | File mới | Việc |
| --- | --- | --- |
| `common/background.py` | `infrastructure/background.py` | Dời |
| `common/documents.py` | `infrastructure/documents.py` | Dời |
| `common/email.py` | `infrastructure/email.py` | Dời |
| `common/logging.py` | `infrastructure/logging.py` | Dời |
| `common/redis.py` | `infrastructure/redis.py` | Dời |
| `common/openapi.py` | `infrastructure/http/openapi.py` | Dời |
| `common/request_context.py` | `infrastructure/http/request_context.py` | Dời |
| `common/dependencies/csrf.py` | `infrastructure/http/csrf.py` | Dời |
| `common/dependencies/rate_limit.py` | `infrastructure/http/rate_limit.py` | Dời |
| `common/dependencies/auth.py` | `infrastructure/http/authentication.py` | **Viết lại** một phần |
| `common/dependencies/storage.py` | `infrastructure/storage/dependencies.py` | Dời |
| `common/dependencies/workspace.py` | `modules/workspaces/dependencies.py` | Dời |
| `common/dependencies/organization.py` | `modules/workspaces/dependencies.py` | Nhập chung file trên |
| `common/exceptions/handlers.py` | `infrastructure/http/error_handlers.py`, `common/errors.py` | Tách |
| `common/schemas/common.py` | `common/schemas.py` | Dời, nhận thêm hai lớp |
| `common/schemas/pagination.py` | `common/pagination.py` | Dời |
| `common/storage/client.py` | `infrastructure/storage/client.py` | Dời |
| `common/storage/exceptions.py` | `infrastructure/storage/exceptions.py` | Dời |
| `common/storage/file_types.py` | `infrastructure/storage/file_types.py` | Dời |
| `common/storage/schemas.py` | `infrastructure/storage/schemas.py` | Dời |
| `config/security.py` | `modules/auth/credentials.py`, `common/clock.py`, `common/tokens.py` | Tách |
| `config/settings.py` | giữ nguyên | |
| `database/session.py` | `infrastructure/database/session.py` | **Viết lại** phần engine |
| `database/generated_tables.py` | `infrastructure/database/generated_tables.py` | Dời, **không sửa một ký tự** |

Thư mục `common/dependencies/`, `common/exceptions/`, `common/schemas/`, `common/storage/`, `database/` bị xóa cùng các
`__init__.py` rỗng của chúng.

### Symbol

| Symbol | Từ | Đến |
| --- | --- | --- |
| `DomainError`, `fail` | `common.exceptions.handlers` | `common.errors` |
| `install_handlers`, `error_response`, `CONFLICT_SQLSTATES` | `common.exceptions.handlers` | `infrastructure.http.error_handlers` |
| `Principal` | `common.dependencies.auth` | `common.principal` |
| `CurrentUser`, `SuperUser`, `OptionalUser`, `ACCESS_COOKIE` | `common.dependencies.auth` | `infrastructure.http.authentication` |
| `CurrentWorkspace` | `common.dependencies.workspace` | `modules.workspaces.dependencies` |
| `CurrentOrganization` | `common.dependencies.organization` | `modules.workspaces.dependencies` |
| `now` | `config.security` | `common.clock` |
| `new_token`, `digest` | `config.security` | `common.tokens` |
| `hash_password`, `verify_password`, `access_token`, `decode_token` | `config.security` | `modules.auth.credentials` |
| `EmailInput`, `TokenInput` | `modules.auth.schemas` | `common.schemas` |
| `SessionLocal` | `database.session` | `infrastructure.database.session.open_session` (đổi tên) |
| `engine` | `database.session` | `get_engine()`, `dispose_engine()` |
| `SessionDep`, `SessionFactory`, `get_session`, `SEARCH_PATH` | `database.session` | `infrastructure.database.session` |

## `users` → `auth`

| File cũ | File mới | Việc |
| --- | --- | --- |
| `modules/users/schemas.py` | `modules/auth/schemas.py` | `UserResponse` |
| `modules/users/repository.py` | `modules/auth/repository.py` | Hàm `profile` |
| `modules/users/service.py` | `modules/auth/service.py` | Hàm `AuthService.profile` |
| `modules/users/router.py` | `modules/auth/router.py` | `users_router`, giữ tag `Users` |

## `organizations`, `members`, `authorization`

| File cũ | File mới | Việc |
| --- | --- | --- |
| `members/service.py` | `organizations/members.py`, `organizations/invitations.py`, `organizations/roles.py` | Tách |
| `members/repository.py` | `organizations/member_repository.py`, `invitation_repository.py`, `role_repository.py` | Tách |
| `members/schemas.py` | `organizations/schemas.py` | Nhập chung |
| `members/router.py` | `organizations/router.py` | `members_router`, `invitations_router` |
| `members/letters.py` | `organizations/letters.py` | Dời |
| `authorization/service.py` | giữ, và `organizations/roles.py` | Tách |
| `authorization/repository.py` | giữ, và `organizations/role_repository.py` | Tách |
| `authorization/schemas.py` | giữ, và `organizations/schemas.py` | Tách |
| `authorization/router.py` | giữ `GET /permissions`; bốn route vai trò sang `organizations/router.py` | Tách |
| `authorization/catalog.py` | giữ nguyên | |
| `organizations/{service,repository}.py` | giữ chỗ | Sửa import |

### Hàm đi đâu

| Hàm | Từ | Đến |
| --- | --- | --- |
| `can`, `require`, `permissions_of`, `catalog` | `AuthorizationService` | giữ nguyên |
| `is_owner`, `list_roles`, `create_role`, `update_role`, `delete_role`, `check_grants` | `AuthorizationService` | `RoleService` |
| `sync_catalog` | `AuthorizationService` | `RoleService.sync_catalog`, gọi `AuthorizationService.sync_permissions` |
| `allowed_actions`, `member_actions` | `authorization` | **Xóa**, không có nơi gọi (G-03) |
| `list`, `update_roles`, `remove`, `leave` | `MemberService` | giữ tên, ở `organizations/members.py` |
| `list_invitations`, `invite`, `revoke_invitation`, `preview`, `accept`, `register` | `MemberService` | `InvitationService` |
| `_require_owner`, `_permissions_of_roles` | `MemberService` | `RoleService.require_owner`, `RoleService.permissions_of_roles` |
| `upsert_permissions`, `catalog`, `member_permissions`, `member_has` | `AuthorizationRepository` | giữ nguyên |
| `roles`, `name_taken`, `create_role`, `update_role`, `set_role_permissions`, `delete_role`, `grant_all_to_owner_roles`, `member_role_keys` | `AuthorizationRepository` | `RoleRepository` |
| `active_roles`, `held_roles`, `role_by_key`, `set_roles` | `MemberRepository` | `RoleRepository` |
| `lock_organization`, `listing`, `get`, `by_user`, `has_active_email`, `add`, `reactivate`, `deactivate`, `active_owners` | `MemberRepository` | giữ tên, ở `member_repository.py` |
| `expire_pending`, `revoke_pending`, `add_invitation`, `pending_invitations`, `invitation_by_token`, `mark_invitation` | `MemberRepository` | `InvitationRepository` |

## `files` và `conversations`

| File cũ | File mới | Việc |
| --- | --- | --- |
| `files/model_input.py` | `files/rendering.py`, `conversations/attachments.py` | Tách |
| `files/generated.py` | `files/generation.py`, `files/service.py`, `conversations/attachments.py` | Tách |
| `files/policy.py` | giữ, và `conversations/{schemas,attachments}.py` | Tách hằng số |
| `files/repository.py` | giữ, và `conversations/attachment_repository.py` | Tách |
| `files/service.py` | giữ, và `conversations/attachments.py` | Tách |
| `files/router.py` | giữ hai route tải lên; route tải về sang `conversations/router.py` | Tách |
| `files/{schemas,cleanup}.py` | giữ chỗ | Sửa import |
| `conversations/repository.py` | giữ `ConversationRepository`; thêm `turn_repository.py`, `participant_repository.py` | Tách |
| `conversations/service.py` | giữ; thêm `participants.py` | Tách |
| (mới) | `conversations/transcripts.py` | Viết mới |
| `conversations/{connect,context,export,interactions,router,schemas,search,titles,tree,turns}.py` | giữ chỗ | Sửa import |

### Symbol

| Symbol | Từ | Đến |
| --- | --- | --- |
| `model_parts`, `Unreadable`, `Part`, `kept_key` và các hàm dựng trang, sheet | `files.model_input` | `files.rendering` |
| `_weight`, `_text` | `files.model_input` | `files.rendering.weight`, `text_part` (công khai) |
| `resolve_files`, `_has_parts`, `_stored`, `_not_sent` | `files.model_input` | `conversations.attachments` |
| `file_name`, `OUTPUT_TYPES`, `GeneratedFileError` | `files.generated` | `files.generation` |
| `render` | `files.generated` | `files.generation.generate` (công khai), `_render` (nội bộ) |
| `save_generated`, `MAX_FILES_PER_TURN` | `files.generated` | `conversations.attachments` |
| `file_part` | `files.service` | `conversations.attachments` |
| `FileService.attachable` | `files.service` | `FileService.own_uploads` + `AttachmentService.for_question` |
| `FileService.download` | `files.service` | `FileService.download_link` + `AttachmentService.download` |
| `link`, `links_of`, `in_conversation` | `FileRepository` | `AttachmentRepository` |
| `MAX_ATTACHMENTS_PER_TURN` | `files.policy` | `conversations.schemas` |
| `MAX_TURN_FILE_BYTES`, `MAX_TURN_IMAGES`, `STORED_FILE_SCHEME` | `files.policy` | `conversations.attachments` |
| `ChatFileType`, `CHAT_FILE_TYPES` | `files.policy` | `SupportedType`, `SUPPORTED_TYPES` (đổi tên) |
| `TurnRepository` | `conversations.repository` | `conversations.turn_repository` |
| `participants`, `invitable`, `candidates`, `set_participants`, `shared_with` | `ConversationRepository` | `ParticipantRepository` |
| `shared_with_me`, `participants`, `replace_participants`, `participant_candidates` | `ConversationService` | `ParticipantService` |
| `remap_bundle` và hai hàm phụ | `shares.service` | `conversations.transcripts` |
| `CopyService._copy_tree` | `shares.copies` | `TranscriptService.finish_copy` |

## `ai`

| File cũ | File mới | Việc |
| --- | --- | --- |
| `ai/agents/__init__.py` | `ai/agents/registry.py` | Dời, để lại `__init__.py` rỗng |
| `ai/models/__init__.py` | `ai/models/factory.py` | Dời, để lại `__init__.py` rỗng |
| `ai/tools/__init__.py` | `ai/tools/catalog.py` | Dời, để lại `__init__.py` rỗng |
| `ai/skills/__init__.py` | `ai/skills/loader.py` | Dời, để lại `__init__.py` rỗng |
| Các file còn lại của `ai` | giữ chỗ | Sửa import |

## Không đổi cấu trúc

`folders/`, `llm/`, `shares/`, `workspaces/{repository,router,schemas,service}.py`, `tools/`: chỉ sửa import, trừ:

- `workspaces/service.py`, `workspaces/repository.py`: thêm `personal_context`, `personal`.
- `shares/service.py`, `shares/copies.py`: gọi bề mặt công khai thay vì repository, xem [04](04-thiet-ke-chi-tiet.md#shares).
- `tools/database.py`: đổi đường dẫn ghi `generated_tables.py`.
- `tools/iam.py`: gọi `RoleService.sync_catalog`.
- `tools/{iam,storage}.py`: dùng `dispose_engine()`.
- `main.py`: gắn `app.state.authenticate`, đóng engine, đổi danh sách router.

## Test

28 file test đổi, tổng 80 dòng thêm, 67 dòng xóa. Toàn bộ là đường dẫn import, tên module trong `monkeypatch` và tên
service; **không assert nào về hành vi bị sửa**. Chỗ duy nhất đổi điều kiện là lớp bảo vệ trong fixture database:

| File | Đổi |
| --- | --- |
| `tests/fixtures/database.py` | Điều kiện `"app.database.session" not in sys.modules` đổi thành `get_engine.cache_info().currsize == 0` |
| `tests/fixtures/{ai,auth,client,mail,storage}.py` | Đường dẫn import |
| `tests/api/files/test_model_input.py` | Đổi tên thành `test_rendering.py` |
| `tests/api/files/test_{files,generated_files,workbook_input}.py` | Đích `monkeypatch` theo module mới |
| `tests/api/organizations/test_roles.py` | `AuthorizationService.sync_catalog` thành `RoleService.sync_catalog` |
| `tests/api/tools/conftest.py`, `tests/api/llm/test_runtime.py` | `ai.agents`, `ai.models`, `ai.tools` theo file mới |
| Các file còn lại | Đường dẫn import |

Không dời thư mục test nào khác. `tests/api/agent/` vẫn chạy đúng; đổi tên nó thành `ai/` là việc trang trí, để ngoài đợt này.
