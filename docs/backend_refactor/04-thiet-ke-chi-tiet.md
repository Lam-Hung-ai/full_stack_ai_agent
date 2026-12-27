# 04. Thiết kế chi tiết các chỗ viết lại

Chỉ gồm những chỗ không thể dời nguyên khối. Đoạn code là hợp đồng cần đạt, đã chạy trong bản thử.

## Quy ước chung cho hàm công khai

Một transaction có **một gốc**. Gốc mở, commit, rollback. Hàm tham gia nhận `AsyncSession` của gốc và không commit.

| Loại hàm | Cách nhận biết | Ví dụ |
| --- | --- | --- |
| Gốc | Được router gọi, có `commit()` | `CopyService.copy`, `MemberService.remove` |
| Tham gia | Docstring ghi "Joins the caller's transaction" | `FileService.record`, `TranscriptService.finish_copy` |
| Chỉ đọc | Không ghi gì | `FileService.by_ids`, `AuthorizationService.can` |

Hàm tham gia mà lỗi thì phải ném lỗi để gốc rollback, không trả kết quả báo lỗi.

## Xác thực

**Vấn đề (H-02).** `CurrentUser` nằm ở `common` nhưng gọi `AuthRepository`. Không thể chỉ dời nó sang `auth`: router của
`workspaces` cần `CurrentUser`, còn `auth` lại cần `workspaces` cho `POST /auth/session`, nên sẽ có vòng mới
`auth ↔ workspaces`.

**Thiết kế.** Đảo phụ thuộc bằng một cổng hẹp. `infrastructure` khai báo hình dạng, `auth` hiện thực, `main.py` nối.

```python
# infrastructure/http/authentication.py
#: Turns an access token into its user, or fails with 401.
type Authenticate = Callable[[AsyncSession, str], Awaitable[Principal]]

async def _authenticate(session, request, token, *, from_cookie) -> Principal:
    if from_cookie and request.method not in _SAFE_METHODS:
        require_same_origin(request)
    authenticate: Authenticate = request.app.state.authenticate
    return await authenticate(session, token)
```

```python
# modules/auth/service.py
async def authenticate(session: AsyncSession, token: str) -> Principal:
    return await AuthService(session).authenticate(token)
```

```python
# main.py, ngay sau khi tạo app (không đặt trong lifespan)
app.state.authenticate = authenticate
```

| Phần | Ở đâu | Vì sao |
| --- | --- | --- |
| Tìm token ở header hoặc cookie, kiểm tra CSRF | `infrastructure/http` | Chỉ là HTTP |
| Giải JWT, tài khoản còn hoạt động, phiên còn sống | `modules/auth` | Quy tắc của phiên đăng nhập |
| `Principal` | `common` | Chỉ mang dữ liệu; service nào cũng cần |

Đây là chỗ duy nhất trong hệ thống dùng đảo phụ thuộc. Cổng nhận session của request nên test ghi đè `get_session` vẫn
đúng. Quên gắn thì mọi request có token trả 500, và toàn bộ test API đỏ ngay.

## Database session

**Vấn đề (H-09, H-10).** Engine được tạo lúc import và không được đóng.

```python
# infrastructure/database/session.py
@lru_cache(maxsize=1)
def get_engine() -> AsyncEngine: ...          # tạo ở lần dùng đầu tiên

async def dispose_engine() -> None: ...       # không làm gì nếu chưa từng tạo

def open_session() -> AsyncSession:           # thay SessionLocal, đúng kiểu SessionFactory
    return AsyncSession(get_engine(), expire_on_commit=False)
```

`lifespan` gọi `await dispose_engine()` sau khi runner và việc nền đã xong. Tham số pool và `search_path` giữ nguyên.
`main.py` vẫn đọc cấu hình lúc khởi động, nên thiếu biến môi trường vẫn báo lỗi ngay chứ không đợi tới request đầu.

**Đổi hành vi có chủ đích:** pool được đóng khi tắt app.

## `files`

`files` trả lời: file này là gì, nằm ở đâu, model đọc được gì từ nó. Nó không biết chat, lượt hay ai được đọc.

| Hàm | Loại | Ghi chú |
| --- | --- | --- |
| `FileService.create_upload`, `complete` | Gốc | Như cũ |
| `FileService.own_uploads(user, workspace, ids)` | Đọc | Từng file phải do chính người đó tải lên trong workspace này |
| `FileService.by_ids(ids)` | Đọc | Người gọi đã kiểm tra quyền |
| `FileService.download_link(row)` | Đọc | **Không kiểm tra quyền**; module gắn file chịu trách nhiệm |
| `FileService.record(stored, uploaded_by)` | Tham gia | Ghi nhận object do `put_generated` vừa lưu |
| `FileService.reserve_copy(source, workspace_id, uploaded_by)` | Tham gia | Dòng và khóa mới cho bản sao |
| `put_generated`, `discard` | Storage | Không đụng database |
| `rendering.model_parts(row, storage)` | Storage | Một file thành các phần model đọc được |
| `generation.generate(name, fmt, content, rows)` | Thuần | Chữ hoặc bảng thành byte |

`FileRepository.unattached` vẫn đọc `turn_files`, `share_snapshot_files`, `conversation_copy_files` để biết file nào bỏ
hoang. Đây là ngoại lệ đọc có ghi nhận ([07](07-so-huu-du-lieu.md#ngoại-lệ-đọc)). Module mới tham chiếu `stored_files`
phải bổ sung vào truy vấn này.

Quyền tải lên vẫn cố định là `conversation.create`, vì hiện chỉ có chat dùng. Khi có module thứ hai cần tải file, module
đó tự có route và quyền riêng rồi gọi `FileService`; lúc ấy mới tách quyền khỏi `create_upload`.

## Đính kèm của chat

`conversations/attachments.py` sở hữu quy tắc, `attachment_repository.py` sở hữu bảng `turn_files`.

| Hàm | Việc |
| --- | --- |
| `AttachmentService.for_question` | Tối đa 10 file, rồi gọi `FileService.own_uploads` |
| `AttachmentService.download` | Kiểm tra đọc được chat, file thuộc chat, rồi gọi `download_link` |
| `resolve_files` | Chọn file nào gửi model trong lượt, theo giới hạn dung lượng và số ảnh |
| `save_generated` | Kiểm tra hạn mức, dựng, lưu object, ghi dòng và gắn vào lượt |
| `file_part` | Dạng lưu của một file trong câu hỏi |

Thứ tự trong `save_generated` phải giữ: lưu byte trước, rồi `record` và `link` **trong cùng một transaction**, lỗi thì xóa
object. Dòng không có object sẽ làm hỏng chat; object không có dòng chỉ tốn chỗ.

`GET /conversations/{id}/files/{file_id}` chuyển sang `conversations/router.py` dưới `files_router`, giữ tag `Files` để
`operationId` vẫn là `files_download_file`.

`MAX_ATTACHMENTS_PER_TURN` đặt ở `conversations/schemas.py`, cạnh `MAX_PARTICIPANTS`. Đặt ở `attachments.py` sẽ tạo vòng
import giữa `schemas`, `service` và `attachments`.

## `transcripts`

Bề mặt duy nhất để module khác đọc hoặc tạo cả cây lượt của một chat.

| Hàm | Loại |
| --- | --- |
| `TranscriptService.require_owner(user, conversation_id)` | Đọc, kiểm tra quyền |
| `TranscriptService.of_owner(user, conversation_id)` trả `Transcript` và workspace | Đọc, kiểm tra quyền, khóa chat |
| `TranscriptService.start_copy(workspace_id, owner_user_id, title)` trả id | Tham gia |
| `TranscriptService.finish_copy(source: Transcript, conversation_id, owner_user_id, new_file)` | Tham gia |
| `TranscriptTurn.content_under(turn_id, files)` | Thuần |

`Transcript` dùng cho cả hai chiều: `conversations` đọc ra để `shares` đóng snapshot, `shares` dựng lại từ snapshot để sao chép.

`start_copy` và `finish_copy` tách đôi vì trigger `guard_copy_scope` đòi dòng `conversation_copy_jobs` phải có **sau** chat
rỗng và **trước** nội dung.

## `shares`

| Trước | Sau |
| --- | --- |
| `TurnRepository.tree`, `FileRepository.links_of` | `TranscriptService.of_owner` |
| `FileRepository.by_ids` + tự ký link | `FileService.by_ids` + `download_link` |
| `ConversationRepository.create`, `update`, `TurnRepository.insert`, `set_status`, `FileRepository.link` | `TranscriptService.start_copy`, `finish_copy` |
| `FileRepository.add` | `FileService.reserve_copy` |
| `WorkspaceRepository` | `WorkspaceService.personal_context`, `organization_context` |

`CopyService` vẫn là gốc transaction, vẫn giữ lease và thứ tự: chuẩn bị, sao byte ngoài transaction, hoàn tất.
`organization_context` ném `organization_not_found`; `CopyService` bắt và đổi lại thành `share_not_found` để link không
lộ thông tin. Lỗi trả ra không đổi.

## `organizations`

Bốn service cho bốn nhóm use case, dùng chung một module:

| Service | Việc |
| --- | --- |
| `OrganizationService` | Tạo, xem, đổi tên tổ chức |
| `MemberService` | Liệt kê, đổi vai trò, xóa thành viên, rời tổ chức |
| `InvitationService` | Mời, thu hồi, xem trước, nhận, đăng ký bằng lời mời |
| `RoleService` | Quản trị vai trò, chống leo thang quyền, đồng bộ danh mục |

- `RoleRepository` là nơi **duy nhất** ghi `organization_roles`, `role_permissions`, `member_role_assignments`.
- Rời tổ chức: `RoleRepository.set_roles(role_ids=set())` rồi `MemberRepository.deactivate`, trong cùng transaction.
- `MemberService` nhận `turns: TurnService | None` thay vì tự lấy session toàn cục (H-12). Router dựng nó cho `remove` và
  `leave`. Dừng lượt diễn ra **sau** commit như cũ.
- `InvitationService` gọi `AuthService.create_account`, `account_exists`, `mark_email_verified`, không đụng `AuthRepository`.

`authorization` còn lại đúng một việc: danh mục quyền và trả lời một workspace context được làm gì. Nó đọc bảng vai trò
bằng SQL (ngoại lệ đọc), không import `organizations`.

`uv run iam sync-permissions` chạy `RoleService.sync_catalog`: ghi danh mục, cấp quyền mới cho mọi owner, commit một lần.

## Khác biệt hành vi

Danh sách đầy đủ các khác biệt so với bản gốc:

| Khác biệt | Ảnh hưởng |
| --- | --- |
| Pool database được đóng khi tắt app | Tốt hơn, không đổi API |
| Engine tạo ở lần dùng đầu | Không thấy từ ngoài |
| `save_generated` kiểm tra hạn mức trước định dạng | Chỉ khác câu báo lỗi khi sai cả hai; schema của tool đã chặn định dạng lạ |
| Sao chép chat chia sẻ ít hơn một truy vấn workspace | Không thấy từ ngoài |

Mã lỗi, mã HTTP, tên sự kiện log và nội dung OpenAPI không đổi. Riêng trường `logger` trong log JSON của các file bị dời
sẽ mang tên module mới; ai lọc log theo trường này phải sửa bộ lọc.
