# 02. Kiến trúc đích

## Tầng

```text
main.py, tools/        lắp ráp: nối module, router, dịch vụ. Không có nghiệp vụ
      │
modules/               nghiệp vụ. Module gọi nhau qua bề mặt công khai
      │
infrastructure/        kỹ thuật: database, HTTP, storage, Redis, email, log
      │
common/   config/      thuần Python / đọc cấu hình. Không import gì trong app
```

| Tầng | Được import | Không được |
| --- | --- | --- |
| `common` | Không gì trong `app` | `config`, `infrastructure`, `modules` |
| `config` | Không gì trong `app` | Mở kết nối, chứa quy tắc nghiệp vụ |
| `infrastructure` | `common`, `config` | `modules` |
| `modules/<m>` | `common`, `config`, `infrastructure`, bề mặt công khai của module đã khai báo | Repository, schema riêng, router của module khác |
| `main.py`, `tools/` | Tất cả | Bị module import ngược |

Phân biệt `common` và `infrastructure`: thứ có vòng đời hoặc cần cấu hình (kết nối, client, middleware) thuộc
`infrastructure`. Thứ thuần dữ liệu hoặc thuần hàm (lỗi, phân trang, đồng hồ, `Principal`) thuộc `common`.

## Mười module

| Module | Trách nhiệm | Quy tắc bất biến chính | Phụ thuộc module |
| --- | --- | --- | --- |
| `workspaces` | Xác định người dùng được vào workspace nào | Kiểm tra tư cách thành viên ở mỗi request | |
| `llm` | Cấu hình model, mã hóa khóa API | Khóa không bao giờ được trả ra | |
| `ai` | Chạy agent, tool, skill, stream | Kiểm tra quyền ngay trước mỗi lần gọi tool | `llm` |
| `auth` | Tài khoản, mật khẩu, phiên đăng nhập, hồ sơ | Dùng lại refresh token cũ thì thu hồi cả phiên | `workspaces` |
| `authorization` | Danh mục quyền, trả lời "có được làm không" | Chỉ có quyền đã được cấp | `workspaces` |
| `folders` | Thư mục cá nhân | Tên không trùng trong một workspace | `workspaces` |
| `files` | Kho file: tải lên, xác minh, cấp link, chuyển sang dạng model đọc được | Chỉ ghi nhận file sau khi kiểm tra byte thật | `authorization`, `workspaces` |
| `conversations` | Chat, lượt hỏi đáp, đính kèm, người tham gia | Mỗi chat một câu trả lời đang chạy; lượt đã xong không sửa | `ai`, `authorization`, `files`, `folders`, `llm`, `workspaces` |
| `shares` | Snapshot, link chia sẻ, bản sao | Snapshot đã niêm phong không đổi | `authorization`, `conversations`, `files`, `workspaces` |
| `organizations` | Tổ chức, thành viên, lời mời, vai trò | Luôn còn ít nhất một owner | `ai`, `auth`, `authorization`, `conversations`, `workspaces` |

```mermaid
flowchart BT
    llm --> ai
    workspaces --> auth
    workspaces --> authorization
    workspaces --> folders
    authorization --> files
    ai --> conversations
    files --> conversations
    folders --> conversations
    conversations --> shares
    conversations --> organizations
    auth --> organizations
```

Mũi tên đi từ module được dùng tới module dùng nó. Hình chỉ vẽ cạnh trực tiếp gần nhất; danh sách đầy đủ nằm ở bảng trên
và trong `tach.toml` ([06](06-ranh-gioi-va-kiem-soat.md)).

`organizations` phụ thuộc `conversations` vì khi thành viên rời tổ chức thì các lượt đang chạy của họ phải dừng.
`organizations` phụ thuộc `ai` chỉ vì router nhận `RunnerDep`.

### Vì sao không chia khác

Ba phương án đầu đã được mô phỏng trên import thật; hai phương án sau là đánh giá thiết kế:

| Phương án | Kết quả |
| --- | --- |
| Tách `turns` khỏi `conversations` | Thêm vòng `conversations ↔ turns`; hai phần còn chung khóa và transaction |
| Gộp trọn `authorization` vào `organizations` | Vòng giữa `organizations` và `conversations` |
| Gộp `workspaces` vào `organizations` | Vòng 6 module |
| Giao bảng gán vai trò cho `authorization` | Không vòng, nhưng `authorization` phải mở thêm khoảng 6 hàm chỉ để phục vụ `members` |
| Gộp `folders` vào `conversations` | Làm được, nhưng `folders` đang sạch và có vòng đời riêng, không có lợi rõ |

## Cây thư mục đích

Dấu `*` là file mới hoặc đổi tên. File không có dấu giữ nguyên tên và chỗ.

```text
backend/
├── pyproject.toml
├── tach.toml                        *
└── src/app/
    ├── main.py
    ├── config/
    │   └── settings.py
    ├── common/
    │   ├── clock.py                 *  now()
    │   ├── errors.py                *  DomainError, fail
    │   ├── pagination.py            *
    │   ├── principal.py             *  Principal
    │   ├── schemas.py               *  Input, Name, EmailInput, TokenInput
    │   └── tokens.py                *  new_token, digest
    ├── infrastructure/              *
    │   ├── background.py
    │   ├── documents.py
    │   ├── email.py
    │   ├── logging.py
    │   ├── redis.py
    │   ├── database/
    │   │   ├── generated_tables.py
    │   │   └── session.py
    │   ├── http/
    │   │   ├── authentication.py    *  CurrentUser, SuperUser, OptionalUser
    │   │   ├── csrf.py
    │   │   ├── error_handlers.py    *
    │   │   ├── health.py            *  /health, /health/ready
    │   │   ├── openapi.py
    │   │   ├── rate_limit.py
    │   │   └── request_context.py
    │   └── storage/
    │       ├── client.py
    │       ├── dependencies.py      *  StorageDep, OptionalStorageDep
    │       ├── exceptions.py
    │       ├── file_types.py
    │       └── schemas.py
    ├── modules/
    │   ├── ai/
    │   │   ├── agents/              chat.py, spec.py, registry.py *
    │   │   ├── memory/              checkpoints.py
    │   │   ├── models/              fake.py, fallback.py, factory.py *
    │   │   ├── observability/       tracing.py
    │   │   ├── prompts/             chat.md, loader.py
    │   │   ├── runtime/             agui, bundle, lifecycle, live, runner, stream
    │   │   ├── skills/              loader.py *, spreadsheet-report/
    │   │   ├── tools/               catalog.py *, registry.py, permissions.py, interrupts.py *, từng tool
    │   │   └── dependencies.py
    │   ├── auth/
    │   │   ├── credentials.py       *  hash mật khẩu, JWT
    │   │   ├── letters.py
    │   │   ├── repository.py
    │   │   ├── router.py            router, users_router
    │   │   ├── schemas.py
    │   │   └── service.py
    │   ├── authorization/
    │   │   ├── catalog.py
    │   │   ├── repository.py
    │   │   ├── router.py            GET /permissions
    │   │   ├── schemas.py
    │   │   └── service.py
    │   ├── conversations/
    │   │   ├── attachment_repository.py   *
    │   │   ├── attachments.py             *
    │   │   ├── connect.py
    │   │   ├── context.py
    │   │   ├── export.py
    │   │   ├── interactions.py
    │   │   ├── participant_repository.py  *
    │   │   ├── participants.py            *
    │   │   ├── repository.py
    │   │   ├── router.py            router, files_router
    │   │   ├── schemas.py
    │   │   ├── search.py
    │   │   ├── service.py
    │   │   ├── titles.py
    │   │   ├── transcripts.py             *
    │   │   ├── tree.py
    │   │   ├── turn_repository.py         *
    │   │   └── turns.py
    │   ├── files/
    │   │   ├── cleanup.py
    │   │   ├── generation.py        *
    │   │   ├── policy.py
    │   │   ├── rendering.py         *
    │   │   ├── repository.py
    │   │   ├── router.py
    │   │   ├── schemas.py
    │   │   └── service.py
    │   ├── folders/                 không đổi cấu trúc
    │   ├── llm/                     không đổi cấu trúc
    │   ├── organizations/
    │   │   ├── invitation_repository.py   *
    │   │   ├── invitations.py             *
    │   │   ├── letters.py                 *
    │   │   ├── member_repository.py       *
    │   │   ├── members.py                 *
    │   │   ├── repository.py
    │   │   ├── role_repository.py         *
    │   │   ├── roles.py                   *
    │   │   ├── router.py            router, members_router, invitations_router, roles_router
    │   │   ├── schemas.py
    │   │   └── service.py
    │   ├── shares/                  không đổi cấu trúc
    │   └── workspaces/
    │       ├── dependencies.py      *  CurrentWorkspace, CurrentOrganization
    │       └── (repository, router, schemas, service)
    └── tools/                       không đổi cấu trúc
```

Test thêm `tests/architecture/test_boundaries.py`; `tests/api/files/test_model_input.py` đổi thành `test_rendering.py`.

## Quy ước tên file

| Tên | Chứa gì |
| --- | --- |
| `router.py` | Mọi `APIRouter` của module. Nhiều nhóm đường dẫn thì nhiều biến `<nhóm>_router` trong cùng file |
| `schemas.py` | DTO của API |
| `service.py` | Use case của tài nguyên chính |
| `repository.py` | Truy vấn của tài nguyên chính |
| `<số nhiều>.py` | Use case của một nhóm con: `members.py`, `roles.py`, `participants.py`, `turns.py` |
| `<số ít>_repository.py` | Truy vấn của nhóm con tương ứng: `member_repository.py`, `role_repository.py` |
| `dependencies.py` | `Depends` mà module khác được dùng |
| `letters.py`, `policy.py`, `catalog.py` | Nội dung thư, giới hạn và hằng số, danh mục khai báo |
| `__init__.py` | Luôn rỗng |

Chỉ tách `<nhóm>.py` khi nhóm đó thay đổi vì lý do khác phần còn lại, không tách vì số dòng. Vì vậy `turns.py` (767 dòng)
và `router.py` của `conversations` (427 dòng) được giữ nguyên.
