# Impact: 261220-FEAT-1-chia-se-tro-chuyen-chung

Nhãn bằng chứng: `đo được` (đã chạy), `suy ra` (đọc code, bậc 2–3), `đoán` (bậc 1). Mọi `path:line` tính theo
HEAD `72fe87f`. Phần "Thay đổi dự kiến" là suy từ contract, chưa phải plan.

## Thay đổi dự kiến (kể cả phần không hiển nhiên)

**DB (migration dbmate + `db/schema/schema.sql` + `backend/src/app/database/generated_tables.py` sinh lại)**
- Bảng người tham gia, bảng trạng thái theo người (ghim/lưu trữ/folder), cột tác giả trên `turns` (G5).
- Trigger thu hồi khi chủ xóa chat / chủ hoặc người tham gia rời tổ chức (mô phỏng `revoke_deleted_conversation_shares`,
  `revoke_departed_member_shares`, `db/schema/schema.sql:527-545`) và dọn trạng thái theo người.
- **Không hiển nhiên 1:** sửa `assert_chat_file_scope` (`schema.sql:15`) và có thể `guard_turn_file` (`schema.sql:415`)
  vì chúng bắt `stored_files.uploaded_by` = chủ chat (xem "Sự thật" mục F1).
- **Không hiển nhiên 2:** G5 chuyển ghim/lưu trữ/folder của **cả chủ** sang bảng theo người ⇒ backfill dữ liệu hiện có từ
  `conversations.pinned_at/archived_at/folder_id` (`schema.sql:679-691`), và phải giữ ngữ nghĩa
  `ON DELETE SET NULL` khi xóa folder (`schema.sql:1433`, `folders/repository.py:80`). Contract không nói bỏ cột cũ hay giữ.
- Có thể sửa `can_read_conversation` / `can_read_conversation_file` (`schema.sql:58, 73`) để hàm SQL khớp quyền mới.

**Backend**
- `conversations/service.py:247` `owned()` / `:241` `require_owned()` là cửa duy nhất cho đọc/ghi; thay bằng
  "chủ hoặc người tham gia" cho đọc và thao tác ghi, giữ chủ-only cho xóa, share, PUT participants. Gọi từ: `ConversationService`
  (get/update/delete/history), `TurnService._open/stop/delete`, `ConnectService.open`, `FileService.download`, `ShareService`.
- `conversations/repository.py`: `get_for_owner` (`:180`), `update(..., owner_user_id)` (`:193`, đang là "guard thứ hai"
  khóa theo chủ ⇒ người tham gia đổi tên bị `NoResultFound`), `list_for_owner` (`:41`, đọc cột ghim/folder trên `conversations`),
  `active_of_owner` (`:278`, lọc theo **chủ chat**, không theo người gửi lượt), `search_for_owner`, `all_for_owner`.
- `conversations/turns.py`: ghi tác giả khi `_ask`/`regenerate`/`resume`; `tool_guard=partial(self._tool_allowed, user.id, …)`
  (`:542`) đã theo người gọi; `stop_departed` (`:306`) phải dừng cả lượt của người tham gia trong chat người khác và mọi lượt trong chat của chủ rời.
- `conversations/connect.py:113` `_tail` không có `user`/kiểm quyền: cần kiểm lại quyền mỗi vòng chờ (5 s).
- Router mới: `GET/PUT /conversations/{id}/participants`, `GET /conversations/shared-with-me`, `PUT /conversations/{id}/current-turn`
  (body `{turn_id}`, ghi con trỏ nhánh hiện tại chung, không tạo turn; DEC-21/AC-26) (route cố định phải đứng trước
  `/conversations/{conversation_id}` nếu không UUID parse sẽ 422); PUT participants cần `runner` để dừng lượt của người bị bỏ.
- `files/service.py:179` `download` (đang `require_owned`), `files/generated.py:201` (`uploaded_by=owner_id` = người gửi), `files/service.py:172`
  (`attachable` buộc `uploaded_by == user.id`).
- `members/service.py:262` `_depart` (đã gọi `stop_departed`).
- `folders/service.py` + `FolderService.require_owned` (folder của người thao tác, 404 nếu của người khác).
- Quyền ghi của người tham gia dùng `conversation.create` (DEC-20): không đổi `authorization/catalog.py`.
- Cột `conversations.pinned_at/archived_at/folder_id` được **giữ**, ngừng đọc/ghi ở T2 (backfill idempotent và cutover cùng một node, không dual-write, DEC-25) để migration đảo ngược được.
- **Thứ tự node (plan v2, P2):** schema (T1) → trạng thái theo người (T2) → người tham gia chỉ ĐỌC (T3; ghi và connect vẫn chỉ chủ) → thu hồi tức thì + stream (T4) → mở GỬI tin (T5) → file (T6) → dừng/sửa/regenerate (T7) → PATCH (T8) → current-turn (T9) → frontend. Không có node nào cho người tham gia ghi trước khi trạng thái theo người (T2) và thu hồi tức thì (T4) có mặt.
- **Nguồn kiểm thành viên active (P10):** repository của `conversations` join read-only bảng generated `organization_members` (is_active) và `users` theo `backend/AGENTS.md` §6 mục 4; không import `app.modules.members` hay repository của `workspaces`.
- **Tên chuẩn (DEC-23, một tên cho một khái niệm):** `author` = `{user_id, display_name}` (trên `TurnResponse`, turn user và assistant), `is_owner` (trên `ConversationResponse` và item participants), `user_ids` (body PUT participants), `current_turn_id`; route `GET/PUT /conversations/{id}/participants`, `GET /conversations/shared-with-me`, `PUT /conversations/{id}/current-turn`; mã lỗi `invalid_participants`, `personal_workspace`, `invalid_turn`, `not_turn_sender`, `assistant_active`.
- **Tài liệu (P12):** đề xuất chủ repo sửa `docs/database_decisions/phase-1-decisions.md` §7 (quy tắc 'chỉ chủ đọc conversation live') ngoài work item; comment schema do T1/T2 sửa bằng `COMMENT ON` trong migration. Ghi ở `plan.yaml` assumptions và T1 notes.

**Frontend**: `frontend/src/generated/**` sinh lại; feature `chat` (header, sidebar mục "Được chia sẻ với tôi", dialog "Chat chung",
composer khóa + giữ nháp, tên người gửi trên tin, interaction-card chỉ xem, poll ≤5 s) và `shares` (người tham gia không thấy
thông tin snapshot). Poll mới vì `use-conversation-chat.ts:67` chỉ poll khi dòng cuối đang active.

## Sự thật mà sự an toàn dựa vào

| # | Phát biểu | Bậc | Bằng chứng |
| --- | --- | --- | --- |
| S1 | Tool/quyền/model của lượt chạy theo người **gọi** chứ không theo chủ: `owned()` dựng `WorkspaceContext` bằng `user_id` của người gọi, và `_tool_allowed`/`_offered_tools` lấy quyền từ context đó. INV-3 giữ được **với điều kiện** `owned()` mới vẫn dựng context từ người gọi (không từ `row["owner_user_id"]`). | 3 (suy ra) | `conversations/service.py:247-260` (`WorkspaceService.context(user_id=user.id, …)`), `workspaces/repository.py:14-47` (join `members.user_id == user_id AND is_active`), `turns.py:542,593-606,609`. |
| S2 | Hiện không có "bộ nhớ" theo người dùng nào để lẫn: `rg -in memory backend/src/app/modules` chỉ ra `ai/memory/checkpoints.py` (checkpoint của lượt tạm dừng, khóa theo assistant id) và `TurnService` import nó. AC-5 "bộ nhớ" gần như vacuous. | 3 (suy ra) | lệnh `rg -in memory` ở trên; `turns.py:24`. |
| S3 | Một chat chỉ có tối đa một lượt chạy: chỉ mục unique từng phần + `IntegrityError → 409 assistant_active` + khóa `FOR UPDATE` dòng conversation ở `_open`. Đủ cho AC-6/INV-5 với nhiều người gửi **nếu** `_open` vẫn khóa cùng dòng. | 3 (suy ra) | `turns.py:372-374,440-450,356-362`; `schema.sql:437-452` (`guard_turn_lifecycle` + advisory lock). Chưa chạy hai request đồng thời. |
| S4 | Agent đọc file đính kèm của chat qua `resolve_files`, chỉ từ các part `stored-file:<id>` có trong lịch sử nhánh; `by_ids` không lọc theo chủ nên file của người khác trong cùng chat **đã** đọc được (AC-17 dương). Không có tool nào đọc file theo id tùy ý: `ai/tools/files.py` chỉ có `create_file`; `attachable` buộc `uploaded_by == user.id` và đúng key workspace nên không nhét được id file của chat khác (AC-17 âm). | 3 (suy ra) | `files/model_input.py:76-125`, `files/repository.py:24`, `files/service.py:160-176`; `ls ai/tools`. Chưa chạy. |
| **F1** | **Schema hiện tại từ chối gắn file do người không phải chủ tải lên vào turn của chat.** Cả file người tham gia đính kèm lẫn file `create_file` sinh trong lượt của họ (`uploaded_by = người gửi`) đều bị chặn. | **4 (đo được)** | `uv run --frozen python ../work/…/probes/probe_participant_file_scope.py` → `RESULT owner (doi chung): linked OK` / `RESULT guest: REFUSED -> First-party chat object must be attributed to conversation owner; copies use new objects`. Nguồn: `schema.sql:22-24` (đối chứng dương: file của chủ link được). |
| F2 | `ConnectService._tail` không kiểm lại quyền sau khi mở: người bị thu hồi khi đang xem stream vẫn nhận event đến hết lượt. AC-14/AC-18 đòi cắt. | 2 (suy ra) | `connect.py:113-129` (`_tail(live, assistant_id, view)`, không có user), `:43-62` (kiểm quyền chỉ ở `open`). |
| F3 | `PATCH` đổi tên hiện bị khóa theo chủ ở tầng repository, nên mở quyền ở service mà không sửa repository sẽ ra 500 (`NoResultFound`) chứ không phải 200. | 2 (suy ra) | `repository.py:193-209` (`.one()` + `owner_user_id ==`). |
| F4 | (Đã giải quyết bằng DEC-21: endpoint `PUT /conversations/{id}/current-turn`, AC-26.) "Nhánh hiện tại là giá trị chung" (AC-9) hiện **chỉ** được ghi khi bắt đầu lượt mới; chuyển nhánh là cục bộ theo tab, `history` không ghi con trỏ. Không có endpoint ghi `current_turn_id` khi chủ/người được mời chuyển nhánh. | 2 (suy ra) | `rg -n current_turn_id backend/src` → ghi duy nhất ở `turns.py:455` và `shares/copies.py:120`; `service.py:204-215` docstring "Reading never moves the saved pointer". `ConversationUpdate` (`schemas.py:42-49`) không có trường nhánh. |

## Vùng ảnh hưởng

| Vùng | Trạng thái | Bằng chứng (bậc) |
| --- | --- | --- |
| `modules/conversations` (service, repository, turns, connect, router, schemas, export, search, titles) | affected | đọc toàn bộ file (2–3) |
| `modules/files` (download, generated, attachable) + trigger file scope | affected | probe F1 (4), `generated.py:201` (2) |
| `modules/folders` | affected (folder của người thao tác, dọn khi thu hồi/xóa folder) | `folders/service.py`, `repository.py:80` (2) |
| `modules/shares` (publish/revoke/copy; người tham gia không thấy share của chủ) | affected (đọc `owned()`; INV-4 phải giữ) | `shares/service.py:55,117-130` (2). Copy dùng `uploaded_by` mới nên trigger nới lỏng phải không làm hỏng `guard_copy_file` — chưa chạy (unknown) |
| `modules/members` (`_depart`, trigger org_member) | affected | `members/service.py:262-271` (2) |
| `modules/ai/runtime` (runner, live) | affected nhẹ: không đổi runner, nhưng `stop` đa tiến trình + cắt `_tail` | `runner.py:233-256` (2). Redis live hiện không mang org/quyền: INV-1 "cache live mới mang organization_id" chỉ áp nếu thêm cache; chưa rõ plan có thêm không (unknown) |
| `modules/authorization` | not_affected: DEC-20 dùng `conversation.create`, không đổi catalog | `catalog.py:23-41` (2) |
| `modules/workspaces`, `organizations` | not_affected về code (chỉ đọc `context()`); riêng `organizations` có cascade rời tổ chức qua trigger DB | `workspaces/repository.py:14-47` (2) |
| `modules/llm`, `users`, `auth` | not_affected (không đổi `ModelCatalog.chain("chat")` – model dùng chung toàn hệ thống nên "model theo người gửi" = cùng một chuỗi; `auth` chỉ cung cấp `CurrentUser`) | `turns.py:475-490` (2) |
| `database/generated_tables.py` | affected (sinh lại: R3) | `backend/AGENTS.md` §9 (2) |
| `frontend/src/features/chat`, `shares`, `generated` | affected | danh sách file ở "Thay đổi dự kiến" (2). Chưa đọc sâu `conversation-sidebar.tsx`, `chat-header.tsx`, `share-dialog.tsx` (unknown chi tiết) |
| `frontend/e2e/**` (mock-backend.mjs, share.spec.ts) | unknown: được bảo vệ, executor không sửa; mock backend có thể thiếu endpoint mới | `ls frontend/e2e` (1) |
| Test mới do plan thêm: `tests/integration/test_participant_schema.py` (T1), `tests/unit/test_user_state_backfill.py` (T2), `tests/integration/test_participant_revocation.py` (T4); `tests/api/agent/**` (T6) | affected (chỉ thêm test, ngoài vùng được bảo vệ) | suy ra (2) |
| Test hiện có: `api/conversations/*`, `api/files/*`, `api/shares/*`, `api/folders/*`, `api/organizations/test_members.py`, `security/test_conversation_privacy.py`, `integration/test_migrations.py` | affected (cột ghim/folder đổi nơi lưu; schema.sql phải khớp migration) | `rg -c 'pinned_at\|archived_at\|folder_id' backend/tests/api` = 9 dòng (2) |

## API contract

- Đổi OpenAPI: 4 endpoint mới (participants GET/PUT, shared-with-me, current-turn PUT) + field mới trên response conversation/turn (`TurnResponse.author`, `ConversationResponse.is_owner`) ⇒ `frontend/src/generated/**` sinh lại
  (hard rule R2). Chỉ thêm field: không phá client cũ (suy ra từ Interface delta; chưa chạy diff OpenAPI).
- Consumer frontend: `features/chat` (types `chat.types.ts`, `schemas/chat.schema.ts`, `api/conversations-api.ts`), `features/shares`.
- `tests/api/test_openapi.py` kiểm operationId theo tag + tên hàm: tên hàm router mới sẽ thành hook sinh ra; đặt tên một lần (đổi sau là breaking).
- Ghim/lưu trữ/folder: nếu `ConversationListItem` giữ `pinned_at/archived_at/folder_id` nhưng nguồn đổi sang bảng theo người thì hình dạng response không đổi; nếu plan đổi tên field thì phá tương thích (contract nói không phá).
- **Lệch tên:** contract AC-4 viết "gửi tin qua `/agent`"; code không có route `/agent`. Gửi tin là `POST /conversations/{id}/turns` (SSE) (`rg '"/agent"' backend/src` rỗng; `router.py:181`). Hidden test black-box sẽ gọi đường nào? Xem Điều cần người quyết Q4.

## Điểm rủi ro

| Yếu tố | Điểm | Lý do | Cách đo |
| --- | --- | --- | --- |
| B blast radius | 3 | Đụng cửa truy cập duy nhất của mọi route conversation/turn/file/connect, runner stop, 2 trigger tenant, FE chat+shares | `rg -n 'require_owned\|\.owned\(' backend/src` (≥10 điểm gọi trên 4 module) |
| D khó đảo ngược dữ liệu | 3 | Migration + backfill trạng thái ghim/lưu trữ/folder của dữ liệu thật sang bảng mới, thêm cột tác giả vào bảng `turns` bất biến (turn terminal không sửa được, `schema.sql:437-452`), sửa trigger scope file; rollback không khôi phục được dữ liệu tạo sau đó | đọc `schema.sql`, `guard_turn_lifecycle` |
| S bảo mật | 3 | Cấp quyền đọc/ghi chéo người trên chat riêng; agent chạy tool nhân danh người gửi; thu hồi tức thì kể cả stream và lượt đang chạy; tenant isolation (INV-1,2,3,6) | F1–F3 ở trên; `connect.py:113` |
| I interface/API | 2 | Chỉ thêm endpoint/field, nhưng sinh lại client, mở nhiều route cũ cho vai trò mới | Interface delta; chưa diff OpenAPI |
| V verifier yếu | 2 | Có test API cho conversation/shares, nhưng không có test nhiều người, thu hồi giữa chừng, `_tail` re-auth, hay song song 2 request; test bảo vệ `security/` chỉ khẳng định "người khác bị chặn" (đúng cho đa số vẫn nên giữ) | `ls backend/tests`, `rg -c` ở trên |
| N mới lạ | 2 | Lần đầu một resource sống có nhiều người dùng; không có tiền lệ trong repo, nhưng mẫu share/trigger có sẵn để theo | `docs/database_decisions` §7 |
| A mơ hồ | 2 | 10 giả định đã được người vận hành chấp nhận, nhưng phát hiện thêm 4 điểm hở (F4, Q2, Q3, Q4) | mục "Điều cần người quyết" |

## Hard rule khớp

| Rule | Class tối thiểu |
| --- | --- |
| `db/migrations/**` (migration mới) | R3 |
| `db/schema/**` (`schema.sql`) | R3 |
| `backend/src/app/database/**` (`generated_tables.py`) | R3 |
| `frontend/src/generated/**` | R2 |
| module `organizations`/`members` (`min_risk_class` R2; `members/service.py` có thể đổi) | R2 |
| module `shares` (R2; nếu `shares/service.py` đổi) | R2 |
| module `files` (R1), `conversations` (R1), `folders` (R1), `ai` (R1), `workspaces` (R1), `frontend` (R1) | R1 |
| module `authorization` (R3) | không áp: DEC-20 không đổi catalog |
| `interface_paths`: `modules/*/router.py`, `schemas.py`, `generated/**` | bắt buộc `## Interface delta` (contract đã có) |
| `acceptance_video` (UI `frontend/src/**` từ R1) | hidden e2e có video, người duyệt xem trước deliver |
| `change_kinds` | không dự kiến sửa lockfile/`pyproject.toml`/`package.json`/cấu hình test ⇒ không khai |

## Đề xuất risk class: R3   (theo điểm: R3 vì S=3 và D=3; theo hard rule: R3 vì `db/migrations/**`, `db/schema/**`, `backend/src/app/database/**`)

R3 ⇒ `human_approval: true`, tầng A B C D E F G H J K, critic bắt buộc, plan-review bắt buộc (từ R2). Hạ xuống thấp hơn đề xuất phải ghi `--risk-reason` lúc freeze (không khuyến nghị: hard rule sẽ nâng lại).

## Rủi ro

| Cách hỏng | path:line | Khả năng | Cái giá | Cách kiểm |
| --- | --- | --- | --- | --- |
| Người tham gia đính kèm file hoặc `create_file` trong lượt của họ bị trigger từ chối (F1); `create_file` nuốt lỗi thành "Không lưu được tệp" nên chỉ hỏng âm thầm | `schema.sql:22-24`; `files/generated.py:195-203`; `files/service.py:172` | cao (đo được) | AC-4/AC-17/AC-21 hỏng một phần; nới trigger sai ⇒ phá cô lập file giữa chủ/tổ chức | API test: người được mời gửi tin kèm file (200, `GET files` của chủ tải được); lượt của người được mời gọi `create_file` rồi tải; đối chứng âm: file của chat khác chủ vẫn bị `assert_chat_file_scope` chặn |
| Người bị thu hồi vẫn nhận event live đến hết lượt (F2) | `connect.py:113-129` | cao | rò nội dung sau thu hồi (INV-6, AC-14/18) | test: A chạy lượt dài, X mở connect, bỏ X khỏi danh sách, X không nhận event nữa trong ≤ một vòng `TAIL_BLOCK_MS` |
| Lượt của X không bị dừng khi X bị bỏ/rời tổ chức vì `active_of_owner` lọc theo chủ chat; hoặc lượt của người khác trong chat của chủ rời vẫn chạy | `repository.py:278-292`, `turns.py:306-322`, `members/service.py:262-271` | cao | tool chạy nhân danh người đã mất quyền (AC-14/15/16) | cần tác giả trên **assistant** row; test: X gửi lượt, bỏ X ⇒ lượt `cancelled`, kết quả còn trong chat |
| Đổi tên/ghim bị 500 vì repository khóa theo chủ (F3) | `repository.py:193-209` | cao nếu quên | AC-10 hỏng | API test PATCH bởi người được mời |
| Quyền đọc rộng hơn dự định: truy vấn mới "người tham gia" thiếu `organization_id`, thiếu điều kiện chủ còn là thành viên active, hoặc thiếu `deleted_at IS NULL`/`_not_unfinished_copy` | `repository.py:180-190`; mẫu đúng ở `can_read_share` (`schema.sql:83-101`: kiểm cả creator active) | trung bình | rò chat giữa tổ chức/sau khi chủ rời (AC-16, INV-1/2/6) | test người tổ chức khác, người đã rời, chủ đã rời, chat đã xóa |
| Route `/conversations/shared-with-me` bị `/conversations/{conversation_id}` nuốt (UUID) ⇒ 422 | `conversations/router.py:133` | trung bình | AC-20 hỏng | test GET trực tiếp |
| ask_user: "người gửi lượt gốc" không xác định khi lượt do regenerate/edit của người khác (xem Q2); `resume` hiện chỉ cần `owned()` và kiểm tool bằng workspace của người resume | `turns.py:172-250` | trung bình | người khác duyệt tool chạy bằng quyền người gửi (INV-3) | test AC-8 cả hai chiều + regenerate |
| Migration backfill ghim/lưu trữ/folder sai hoặc mất; `test_migrations.py` fail nếu `schema.sql` lệch migration | `db/migrations/*`, `tests/integration/test_migrations.py:46` | trung bình | mất tổ chức sidebar của người dùng thật | chạy `test_migrations_reproduce_committed_schema` + probe đếm trước/sau trên dữ liệu mẫu |
| Hai người gửi đồng thời: `_ensure_idle` chạy trước insert, chỉ có chỉ mục unique bắt race | `turns.py:372-374,440-450` | thấp | tạo turn người dùng mồ côi trước khi 409 (AC-6 "không có turn mới nào được tạo") | `_ask` insert turn **user** trước `_launch`; nếu insert assistant 409 thì `rollback` hủy cả turn user (cùng transaction) ⇒ suy ra OK, nhưng chưa chạy: viết test song song |
| Snapshot/copy với file của người tham gia: `guard_snapshot_file`, `guard_copy_file` giả định file thuộc chủ | `schema.sql:234,337-353` | trung bình | INV-4/AC-19 hỏng khi chat có file của người khác | test publish + copy trên chat có file của người được mời |
| Poll ≤5 s bị bỏ sót vì FE chỉ poll khi dòng cuối active; người xem rảnh không bao giờ thấy lượt mới của người kia | `use-conversation-chat.ts:67-68` | cao nếu giữ nguyên | AC-18/21 hỏng | e2e hai context |

## Đã loại

- Quyền tool của lượt người được mời rò sang quyền chủ: loại ở bậc 3 (S1), với điều kiện đã nêu.
- Model/chi phí: `ModelCatalog.chain("chat")` là chuỗi toàn hệ thống (`turns.py:475-490`), không theo người ⇒ không có "model của chủ" để rò. Chi phí token chỉ được **log** (`runner.py:419` `usage_fields` cùng `log_fields` có `user_id` của người gửi, `turns.py:554`); không có bảng usage để ghi ⇒ AC-5 "ghi cho người gửi" đạt qua log nếu `user` truyền đúng. `rg -n usage backend/src` không thấy bảng usage. (suy ra, bậc 2)
- Hai lượt chạy song song trên một chat: loại ở bậc 3 (S3).
- `auth`/khóa người dùng: `_authenticate` trả 401 cho `users.is_active = false` (`common/dependencies/auth.py:60-67`), trước mọi kiểm quyền chat; "bị khóa" trong AC-15 chỉ có nghĩa 404 nếu là thành viên bị deactivate (xem Q1).
- Export/search của chủ lộ nội dung người tham gia: là hành vi chấp nhận được (chat thuộc chủ, DEC-12), không đổi quyền.

## Check rẻ nhất bắt được bug thật

1. Probe/test DB `probe_participant_file_scope.py` (đã có) chuyển thành test: sau thay đổi phải in `guest: linked OK` **và** vẫn `REFUSED` khi file thuộc chat của chủ khác/tổ chức khác.
2. API test thu hồi: A chạy lượt (scripted_model chậm), X mở `/connect`, `PUT participants` bỏ X ⇒ stream của X kết thúc, lượt của X `cancelled`, X 404.
3. API test hai request `POST /turns` đồng thời từ hai người: đúng một 200, một 409, `SELECT count(*) FROM turns` tăng đúng 2 (user+assistant).
4. `uv run --frozen pytest -q backend/tests/integration/test_migrations.py backend/tests/security backend/tests/api/conversations backend/tests/api/shares backend/tests/api/files backend/tests/api/folders` (chạy theo path, không chạy cả suite 25 phút).
5. Hidden e2e hai browser context (AC-21..24) có video.

## Knowledge áp dụng (unit có activation khớp)

`.agent/knowledge/INDEX.md`: "Chưa có unit nào được duyệt" ⇒ không có unit effective nào làm căn cứ.
Không có unit `mandatory` với selector path/symbols/contracts/events/behaviors để ghi `unknown`; host resolve lại lúc freeze.
Quy ước bắt buộc vẫn là `backend/AGENTS.md` §1 (tenant isolation), §9 (DB nguồn sự thật, `generated_tables.py`) và `frontend/AGENTS.md`; plan-dag phải trích khi chia node.

## Test hiện có bảo vệ vùng này

- `security/test_conversation_privacy.py` (bảo vệ): thành viên khác không sửa/xóa/tải file chat của chủ ⇒ vẫn đúng với người **không** trong danh sách; test này sẽ không bắt lỗi của tính năng mới.
- `api/conversations/{test_conversations,test_turns,test_stop,test_connect,test_pause_resume,test_branches,test_search,test_export}.py`, `api/shares/test_shares.py`, `api/files/*`, `api/folders/test_folders.py`, `api/organizations/test_members.py`: chỉ kiểm chủ; sẽ gãy nếu nơi lưu ghim/folder đổi (9 chỗ tham chiếu).
- `integration/test_migrations.py` (bảo vệ): bắt lệch `schema.sql` ↔ migration.
- `unit/test_live.py`, `test_interactions.py`: không nhiều người.

## Phạm vi phân tích

Đọc sâu: `work/<WID>/{contract,decisions}.md`; `conversations/{service,router,turns,repository,connect}.py`; `files/{service,repository,router,generated}.py`;
`folders/service.py`; `shares/service.py` (nửa đầu); `members/service.py` (`_depart`); `ai/runtime/{live,agui}.py`, `runner.py` (1–140, 233–256, 395–425); `ai/tools/{context,files,interaction,permissions,registry}.py`;
`schema.sql` (hàm trigger scope/lifecycle/revoke/can_read*, bảng `conversations`, `turns`, `stored_files`, `users`, `organizations`, `workspaces`); `workspaces/{service,repository}.py`;
`common/dependencies/auth.py` (50–75); 3 file policy YAML + `obligations.yaml`.
Chạy: `uv sync --frozen` (OK), probe `probe_participant_file_scope.py` (có đối chứng dương/âm, chạy trên Postgres tạm, `temporary_postgres` + `schema.sql`).
Chỉ lướt: `frontend/src/features/chat` (cấu trúc thư mục, `use-conversation-chat.ts` 1–140, `chat-agent.ts` grep), `members/repository.py` (grep), `authorization/catalog.py` (grep), `tests/` (liệt kê + grep).
Chưa đọc: `export.py`, `titles.py`, `search.py`, `shares/copies.py` (chỉ grep), `runner.py` phần giữa, `llm/*`, các component frontend, `docs/**`, `frontend/e2e/*` nội dung, diff OpenAPI.
Không chạy: suite API (cần stack đầy đủ, ~25 phút), `uv run db generate`, bất kỳ probe nào về đồng thời/live Redis ⇒ `could_not_run` cho S3, S4 và hai chiều thu hồi live (chưa thử, không phải đã thất bại).

## Điều cần người quyết

Đã giải quyết hết sau impact (không còn câu hỏi mở):

- **Q1** → DEC-18: chỉ vô hiệu trong tổ chức; khóa toàn hệ thống giữ 401, không AC riêng.
- **Q2** → DEC-19: người bấm regenerate/sửa là người gửi lượt; tác giả ghi trên cả turn người dùng và dòng trả lời của trợ lý (AC-25).
- **Q3** → DEC-20: dùng `conversation.create`, không đổi catalog.
- **Q4** → DEC-21: thêm `PUT /conversations/{id}/current-turn` (AC-26); AC-4 gửi tin qua `POST /conversations/{id}/turns`.
- Ghi chú cột cũ: giữ `pinned_at/archived_at/folder_id`, ngừng đọc ở node chuyển sang bảng theo người (plan v1, T7).
