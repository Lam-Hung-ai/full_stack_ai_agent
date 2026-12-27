# AGENTS.md — Backend

## Contents & Navigation

- [1. Mục đích và phạm vi](#1-mục-đích-và-phạm-vi) — Phạm vi áp dụng, đối tượng và kiến trúc tổng quan của backend. Keywords: `modular monolith`, `FastAPI`, `PostgreSQL`, `Redis`, `LangGraph`, `RustFS`.
- [2. Tuyên ngôn kiến trúc](#2-tuyên-ngôn-kiến-trúc) — 15 nguyên tắc kiến trúc cốt lõi định hình ranh giới domain, tenant isolation và database workflow. Keywords: `principles`, `domain-driven`, `tenant isolation`, `generated_tables`.
- [3. Tech stack đã chốt](#3-tech-stack-đã-chốt) — Danh mục công nghệ chính thức cho runtime, database, infrastructure, auth và testing. Keywords: `Python 3.14`, `FastAPI`, `SQLAlchemy 2`, `PostgreSQL`, `uv`, `Ruff`, `pytest`.
- [4. Cấu trúc repository chuẩn](#4-cấu-trúc-repository-chuẩn) — Cây thư mục dự án và phân định vị trí giữa modules, common, config, infrastructure, tools và tests. Keywords: `folder structure`, `src/app`, `modules`, `common`, `config`, `infrastructure`, `tools`, `tests`.
- [5. Luồng xử lý chuẩn](#5-luồng-xử-lý-chuẩn) — Chu trình xử lý request từ router qua dependencies, service, repository đến database. Keywords: `request flow`, `Router`, `Service`, `Repository`, `two-layer authorization`.
- [6. Ranh giới module và aggregate](#6-ranh-giới-module-và-aggregate) — Tiêu chí phân định domain module, aggregate root, phụ thuộc giữa module và hai công cụ canh ranh giới. Keywords: `aggregate root`, `module boundary`, `tach.toml`, `importlinter.toml`, `foundation modules`.
- [7. Cấu trúc chuẩn của mỗi module](#7-cấu-trúc-chuẩn-của-mỗi-module) — Tổ chức nội bộ tối thiểu và điều kiện mở rộng thành package cho từng feature. Keywords: `router.py`, `schemas.py`, `service.py`, `repository.py`.
- [8. Trách nhiệm từng layer](#8-trách-nhiệm-từng-layer) — Phân định quyền hạn và điều cấm đối với router.py, schemas.py, service.py và repository.py. Keywords: `Router`, `Schemas`, `Service`, `Repository`, `DTO`, `AsyncSession`.
- [9. Database schema là nguồn sự thật](#9-database-schema-là-nguồn-sự-thật) — Quy chuẩn quản lý PostgreSQL schema, migrations và file tự sinh generated_tables.py. Keywords: `source of truth`, `migration`, `generated_tables.py`, `dbmate`, `unique constraints`.
- [10. Database session và transaction](#10-database-session-và-transaction) — Quản lý vòng đời AsyncSession, ranh giới transaction do Service sở hữu và concurrency. Keywords: `AsyncSession`, `transaction boundary`, `session.begin`, `SELECT FOR UPDATE`, `concurrency`.
- [11. Tenant isolation theo organization_id](#11-tenant-isolation-theo-organization_id) — Yêu cầu bảo mật cô lập tenant bắt buộc trong query, insert, join và security tests. Keywords: `organization_id`, `tenant isolation`, `multi-tenant`, `test_workspace_isolation.py`, `RLS`.
- [12. Authentication](#12-authentication) — Cơ chế xác thực trung tâm tại FastAPI, quản lý token, cookie HttpOnly và hash mật khẩu. Keywords: `login`, `logout`, `refresh token`, `cookie`, `HttpOnly`, `password hash`.
- [13. Authorization](#13-authorization) — Mô hình phân quyền RBAC kết hợp organization scope, permission naming và HTTP 401/403. Keywords: `RBAC`, `permissions`, `roles`, `organization scope`, `HTTP 401`, `HTTP 403`.
- [14. Shared code và quy tắc reuse-first](#14-shared-code-và-quy-tắc-reuse-first) — Thứ tự tìm kiếm mã nguồn hiện có, tiêu chí phân bổ file và chuẩn mực thư mục common. Keywords: `reuse-first`, `app/common`, `ripgrep search`, `code location`.
- [15. config, common, infrastructure và tools](#15-config-common-infrastructure-và-tools) — Vai trò, giới hạn hoạt động và trách nhiệm của 4 thư mục nền tảng. Keywords: `config`, `common`, `infrastructure`, `tools`, `pydantic-settings`.
- [16. API contract](#16-api-contract) — Chuẩn thiết kế REST API, versioning /api/v1, định dạng lỗi chuẩn, phân trang và OpenAPI. Keywords: `REST API`, `/api/v1`, `HTTP status codes`, `error format`, `pagination`, `OpenAPI`.
- [17. RustFS và object storage](#17-rustfs-và-object-storage) — Contract chuẩn cho metadata `stored_files`, object key, public/private access, presigned upload và vòng đời file. Keywords: `RustFS`, `stored_files`, `file_id`, `presigned URL`, `object_key`, `public`, `private`.
- [18. Redis, Runner và tác vụ nền](#18-redis-runner-và-tác-vụ-nền) — Mô hình xử lý tác vụ nền trong process (Runner của agent, `background.spawn`), vai trò của Redis, giới hạn payload, bảo vệ transaction và idempotency. Keywords: `Runner`, `asyncio`, `Redis`, `live view`, `background tasks`, `idempotency`, `after-commit`.
- [19. Email và external integrations](#19-email-và-external-integrations) — Giao tiếp dịch vụ bên ngoài qua adapter, timeout, retry và bảo vệ transaction DB. Keywords: `external integration`, `email`, `timeout`, `retry`, `circuit breaker`.
- [20. Logging và observability](#20-logging-và-observability) — Chuẩn hóa structured JSON logging, gắn context request_id, tracing, metrics và chống lộ PII. Keywords: `structured logging`, `request_id`, `correlation_id`, `PII`, `observability`.
- [21. Cấu hình và secrets](#21-cấu-hình-và-secrets) — Quản lý cấu hình qua pydantic-settings, quy chuẩn .env/.env.example và bảo vệ secret. Keywords: `settings.py`, `pydantic-settings`, `.env`, `.env.example`, `secrets management`.
- [22. Security](#22-security) — Phòng thủ đa tầng: input validation, parameterized query, SSRF protection, scan upload và audit log. Keywords: `security`, `parameterized SQL`, `SSRF`, `file validation`, `audit logging`.
- [23. Naming và coding conventions](#23-naming-và-coding-conventions) — Quy ước đặt tên mã nguồn Python, kiến trúc class vs pure function và quy chuẩn typing. Keywords: `snake_case`, `PascalCase`, `AsyncSession`, `typing`, `Protocol`, `Ruff`.
- [24. Quy trình bắt buộc trước khi viết code](#24-quy-trình-bắt-buộc-trước-khi-viết-code) — Quy trình 8 bước bắt buộc từ khảo sát repository đến triển khai và nghiệm thu. Keywords: `workflow`, `8 steps`, `survey codebase`, `reuse check`, `schema check`.
- [25. Testing — cấu trúc hiện tại](#25-testing--cấu-trúc-hiện-tại) — Phân tầng kiểm thử hiện tại: api, architecture, contract, integration, security, unit và nguyên tắc dùng fixture. Keywords: `tests structure`, `fixtures`, `architecture tests`, `contract tests`, `security tests`.
- [26. Testing — ownership và mở rộng cấu trúc](#26-testing--ownership-và-mở-rộng-cấu-trúc) — Phân định quyền sở hữu của các file fixture và nguyên tắc mở rộng test suite an toàn. Keywords: `fixtures/database.py`, `fixtures/auth.py`, `fixtures/client.py`, `fixtures/ai.py`, `test expansion`.
- [27. Test data và factories](#27-test-data-và-factories) — Khởi tạo dữ liệu mẫu độc lập, thiết lập đa tenant A/B và dọn dẹp database sau test. Keywords: `test data`, `factories`, `multi-tenant testing`, `database cleanup`.
- [28. Kiểm thử tác vụ nền và Runner](#28-kiểm-thử-tác-vụ-nền-và-runner) — Chiến lược kiểm thử việc chạy nền trong process: lượt agent qua Runner với model và Redis giả, stop/pause/resume, idempotency, giới hạn tài nguyên và xử lý lỗi. Keywords: `Runner tests`, `scripted_model`, `fakeredis`, `idempotency test`, `background.drain`.
- [29. Database migration rules](#29-database-migration-rules) — Quy chuẩn viết migration SQL thuần bằng dbmate, diễn tập trên database dùng một lần, đánh giá DDL lock, backfill dữ liệu và regenerate code. Keywords: `dbmate`, `dry run`, `migrations`, `DDL locks`, `backfill`.
- [30. Performance](#30-performance) — Tối ưu truy vấn SQL, chống N+1, quản lý memory khi xử lý file và chiến lược cache tenant-aware. Keywords: `performance`, `SQL query optimization`, `N+1 queries`, `file streaming`, `caching`.
- [31. Code quality và dependency management](#31-code-quality-và-dependency-management) — Quản lý dependency bằng uv, kiểm soát file uv.lock và chính sách chất lượng mã nguồn. Keywords: `uv`, `pyproject.toml`, `uv.lock`, `dependency management`.
- [32. Lệnh kiểm tra](#32-lệnh-kiểm-tra) — Một lệnh `scripts/gate.sh` cho mọi kiểm tra, quy tắc khi cổng đỏ và lệnh database. Keywords: `gate.sh`, `ruff`, `pyrefly`, `tach`, `pytest`, `dbmate`.
- [33. Definition of Done](#33-definition-of-done) — Bảng kiểm (checklist) các tiêu chí bắt buộc trước khi bàn giao bất kỳ task backend nào. Keywords: `Definition of Done`, `checklist`, `quality gates`, `verification`.
- [34. Anti-pattern bị cấm](#34-anti-pattern-bị-cấm) — Danh mục hành vi, cấu trúc và thói quen kỹ thuật bị cấm tuyệt đối trong backend. Keywords: `anti-patterns`, `forbidden practices`, `architectural violations`, `security risks`.
- [35. Mẫu báo cáo cuối task](#35-mẫu-báo-cáo-cuối-task) — Khung cấu trúc chuẩn để báo cáo kết quả thực hiện, kiến trúc, kiểm tra và các lưu ý kỹ thuật. Keywords: `report format`, `task summary`, `verification report`, `final report`.

---

## 1. Mục đích và phạm vi

> **Scope:** Quy chuẩn kỹ thuật bắt buộc cho AI coding agent và developer trên toàn bộ backend modular monolith.
>
> **Keywords:** `modular monolith`, `FastAPI`, `PostgreSQL`, `Redis`, `LangGraph`, `RustFS`, `Next.js`

File này là quy chuẩn bắt buộc cho mọi AI coding agent và developer khi làm việc trong thư mục backend.

Backend được xây dựng theo mô hình modular monolith, tổ chức theo domain và lấy cảm hứng từ module của NestJS nhưng triển khai bằng FastAPI:

~~~text
Mỗi feature tự đóng gói:

API
DTO
Business logic
Authorization
Database queries
Tests
~~~

Kiến trúc tổng thể:

~~~text
Client
  -> Next.js frontend
  -> FastAPI REST API (AG-UI stream cho lượt agent)
       -> Runner (asyncio, trong process backend) -> LangGraph agent
  -> PostgreSQL
  -> Redis (live view của lượt agent, stop signal, rate limit)
  -> RustFS qua S3-compatible API
~~~

Phạm vi áp dụng:

- Tất cả code trong backend/.
- API contract mà frontend sử dụng.
- Database access và generated table definitions.
- Authentication, organization context và authorization.
- Tác vụ nền trong process (Runner của agent, `background.spawn`), file storage và integration phía backend.
- Tests cho backend.

Nếu một thư mục con có AGENTS.md riêng, file gần code nhất được ưu tiên cho phần việc trong thư mục đó. Các quy tắc ở file cha vẫn có hiệu lực nếu file con không ghi đè rõ ràng.

### Ghi đè cho dự án chat

File này lấy từ quy chuẩn chung; các điểm dưới đây ghi đè cho repository chat (quyết định ở `docs/chat_development/nhat-ky/quyet-dinh.md`). Khi mâu thuẫn, mục này thắng.

- **Tenant là workspace (QD-10).** Dữ liệu chat cô lập theo `workspace_id` (workspace cá nhân hoặc workspace của tổ chức). Mọi quy tắc ghi "organization_id" ở mục 2, 11, 16, 33 áp cho `workspace_id` với bảng có cột này. Quyền vào workspace tổ chức kiểm qua `organization_members` đang hoạt động ở mỗi request. Chat còn riêng tư theo `owner_user_id`: Owner/Admin/Superuser không tự đọc chat của người khác.
- **Schema PostgreSQL.** Bảng ứng dụng nằm trong schema `chat_app`; kết nối dùng `search_path=chat_app,public` (`infrastructure/database/session.py`). Schema `langgraph_checkpoints` do saver LangGraph quản lý qua `uv run db checkpoints`; không viết DDL hay FK vào đó, không select từ repository.
- **Driver.** SQLAlchemy và saver cùng dùng psycopg 3 (`postgresql+psycopg://`) để lúc pause ghi checkpoint và message trên cùng kết nối (QD-17).
- **Module nền tảng** của dự án: `auth`, `workspaces`, `organizations`, `authorization`. Không có `organization_units`. Các ví dụ trong file này lấy từ module có thật của dự án (`conversations`, `folders`, `files`, `shares`); ví dụ nào chỉ mang tính minh họa chung thì được ghi rõ. Thành viên, vai trò và lời mời của tổ chức đều thuộc module `organizations`; tài khoản người dùng thuộc `auth`.
- **Thực thi agent.** Lượt trả lời chạy bằng runner trong process backend (QD-15); repository không có Celery, worker hay broker. Mục 18 và 28 mô tả mô hình thực tế này.
- **Nhật ký thao tác (audit log):** chưa có, vì schema chat chưa có bảng cho nó. Không tự thêm khi chưa có QD.
- **Hạ tầng dev.** `compose.yaml` ở gốc repository chạy PostgreSQL 18 (cổng 5433).

## 2. Tuyên ngôn kiến trúc

> **Scope:** 15 nguyên tắc kiến trúc bất biến định hình ranh giới domain, tenant isolation và database workflow.
>
> **Keywords:** `principles`, `domain-driven`, `tenant isolation`, `generated_tables`, `modular monolith`

> Xây dựng backend modular monolith theo domain, mang phong cách NestJS nhưng triển khai bằng FastAPI; mỗi feature tự đóng gói API, DTO, nghiệp vụ và truy vấn, trong khi authentication, tenant isolation, authorization và database schema được dùng chung một cách nhất quán.

Các nguyên tắc không được phá vỡ:

1. Tổ chức code theo nghiệp vụ, không tổ chức toàn dự án theo technical layer.
2. Một module đại diện cho một domain hoặc aggregate có vòng đời nghiệp vụ chung.
3. Không mặc định mỗi bảng là một module.
4. Router chỉ xử lý HTTP và dependency injection.
5. Service điều phối nghiệp vụ, authorization và transaction.
6. Repository xây dựng và thực thi database query.
7. Schema là API DTO, tách biệt khỏi database table.
8. PostgreSQL schema là nguồn sự thật về cấu trúc dữ liệu.
9. Backend không định nghĩa lại ORM model trong từng module.
10. `infrastructure/database/generated_tables.py` được sinh tự động từ PostgreSQL schema và không được sửa bằng tay.
11. Tất cả dữ liệu nghiệp vụ phải được cô lập theo organization_id, trừ các bảng global được xác định rõ.
12. Thành phần dùng chung phải được tìm và tái sử dụng trước khi tạo mới.
13. Module mới phải kế thừa auth, workspaces, organizations và authorization hiện có; không tạo lại các khái niệm nền tảng.
14. Không tách microservice khi chưa có quyết định kiến trúc riêng.
15. Mọi thay đổi phải được kiểm tra bằng lint, typecheck và tests phù hợp.

## 3. Tech stack đã chốt

> **Scope:** Danh mục công nghệ, thư viện và công cụ được chuẩn hóa cho runtime, database, hạ tầng, kiểm thử và observability.
>
> **Keywords:** `Python 3.14`, `FastAPI`, `SQLAlchemy 2`, `PostgreSQL`, `uv`, `Ruff`, `Pyrefly`, `pytest`, `Redis`, `LangGraph`

### Runtime và API

- Python 3.14 trở lên.
- FastAPI.
- Uvicorn hoặc process runner được repository cấu hình.
- Pydantic v2.
- pydantic-settings cho cấu hình.
- REST API.
- OpenAPI do FastAPI sinh tự động.

### Database

- PostgreSQL là primary database.
- SQLAlchemy 2, ưu tiên API 2.x và async session.
- Migration là SQL thuần trong `db/migrations`, không dùng Alembic và không dùng
  ORM autogenerate. Quyết định này là chốt: schema dùng `GENERATED`, `ltree`,
  trigger và partial index, những thứ SQL diễn đạt trực tiếp và rõ hơn op-code.
- dbmate là migration runner: apply, rollback và theo dõi version đã chạy.
- Migration được diễn tập trên một PostgreSQL dùng một lần trước khi apply;
  không dùng linter schema ngoài (xem mục 29).
- PostgreSQL schema là source of truth.
- generated_tables.py được generate từ schema bằng `uv run db generate`.
- Không tạo ORM model thủ công cho từng module.

### Infrastructure

- Redis cho live view của lượt agent đang chạy, stop signal giữa các process, rate limit, cache và distributed coordination khi phù hợp. Redis không phải broker và không phải nguồn sự thật (mục 18).
- Agent chạy bằng LangGraph qua giao thức AG-UI; lượt trả lời thực thi trong `Runner` asyncio của process backend (`app/modules/ai/runtime/runner.py`). Việc ngắn sau commit dùng `app/infrastructure/background.py`. Không có Celery, worker hay message broker (mục 18).
- RustFS cho object storage thông qua S3-compatible API.
- Không lưu file binary lớn trực tiếp trong PostgreSQL.

### Authentication và authorization

- FastAPI là authentication authority.
- JWT hoặc session/token mechanism theo security contract của repository.
- Ưu tiên HttpOnly, Secure, SameSite cookies cho browser client.
- RBAC kết hợp organization scope.
- Có thể mở rộng ABAC khi nghiệp vụ thực sự yêu cầu.

### Quality

- uv là package và environment manager.
- Ruff cho lint và format.
- Pyrefly cho static type checking.
- Tach và import-linter cho ranh giới module và tầng (mục 6).
- Pytest, pytest-asyncio, pytest-xdist (chạy song song).
- HTTPX cho API tests; Schemathesis gọi thử mọi API theo OpenAPI.
- coverage và diff-cover: dòng vừa đổi phải được test phủ từ 90%.
- Tất cả chạy qua một lệnh `scripts/gate.sh` (mục 32).

### Observability

- Structured JSON logging.
- Sentry cho error tracking nếu được cấu hình.
- OpenTelemetry cho traces/metrics khi được cấu hình.
- Prometheus/Grafana ở tầng hạ tầng khi cần.

Không tự ý thêm package trùng chức năng. Trước khi thêm dependency, bắt buộc kiểm tra pyproject.toml, uv.lock và implementation hiện có.

## 4. Cấu trúc repository chuẩn

> **Scope:** Cây thư mục định hướng và nguyên tắc phân định trách nhiệm giữa các gói modules, common, config, infrastructure, tools và tests.
>
> **Keywords:** `folder structure`, `src/app`, `modules`, `common`, `config`, `infrastructure`, `tools`, `tests`

~~~text
backend/
├── AGENTS.md
├── README.md
├── pyproject.toml
├── uv.lock
├── tach.toml             # module nào được gọi module nào, và gọi được gì
├── importlinter.toml     # luật giữa các tầng
├── .env
├── .env.example
├── scripts/
│   └── gate.sh           # mọi kiểm tra, một lệnh
│
├── src/
│   └── app/
│       ├── main.py       # nơi duy nhất lắp ráp module: router, lifespan, xác thực
│       │
│       ├── config/
│       │   └── settings.py
│       │
│       ├── common/       # khái niệm thuần, không phụ thuộc gì trong app
│       │   ├── clock.py
│       │   ├── errors.py
│       │   ├── pagination.py
│       │   ├── principal.py
│       │   ├── schemas.py
│       │   └── tokens.py
│       │
│       ├── infrastructure/   # nối với bên ngoài: HTTP, database, Redis, S3, email
│       │   ├── database/
│       │   │   ├── session.py
│       │   │   └── generated_tables.py
│       │   ├── http/
│       │   │   ├── authentication.py
│       │   │   ├── csrf.py
│       │   │   ├── error_handlers.py
│       │   │   ├── health.py
│       │   │   ├── openapi.py
│       │   │   ├── rate_limit.py
│       │   │   └── request_context.py
│       │   ├── storage/
│       │   ├── background.py
│       │   ├── documents.py
│       │   ├── email.py
│       │   ├── logging.py
│       │   └── redis.py
│       │
│       ├── modules/
│       │   ├── workspaces/       # tenant; quyền vào workspace
│       │   ├── authorization/    # catalog quyền, kiểm tra quyền
│       │   ├── auth/             # tài khoản, đăng nhập, phiên
│       │   ├── organizations/    # tổ chức, thành viên, vai trò, lời mời
│       │   ├── folders/
│       │   ├── files/            # kho file dùng chung
│       │   ├── llm/              # model cấu hình ở /admin/llm
│       │   ├── ai/               # agent, tool, skill, Runner
│       │   ├── conversations/    # chat, lượt, người tham gia, đính kèm
│       │   └── shares/
│       │
│       └── tools/                # CLI: db, iam, openapi, storage, loadtest, chat-eval
│
└── tests/
    ├── conftest.py
    ├── fixtures/
    ├── support/
    ├── api/
    ├── architecture/
    ├── contract/
    ├── integration/
    ├── security/
    └── unit/
~~~

Cây trên phản ánh repository tại thời điểm viết. Agent vẫn phải kiểm tra repository thực tế trước khi tạo file hoặc folder. Không tạo một cây thư mục song song chỉ vì tên hiện tại khác ví dụ trên.

Không commit file .env chứa secret. Chỉ .env.example với giá trị mẫu an toàn được phép đưa vào source control.

## 5. Luồng xử lý chuẩn

> **Scope:** Chu trình luân chuyển request qua các tầng Router, Dependencies, Service, Repository và mô hình phân quyền hai lớp.
>
> **Keywords:** `request flow`, `Router`, `Service`, `Repository`, `two-layer authorization`, `dependency injection`

Mọi request nghiệp vụ đi theo luồng:

~~~text
Request
  -> Router
  -> Authentication dependency
  -> Organization/Tenant dependency
  -> Service
  -> Repository
  -> PostgreSQL
~~~

Authorization có hai lớp:

1. Dependency có thể thực hiện coarse-grained guard như bắt buộc đăng nhập, resolve organization context hoặc kiểm tra permission chung.
2. Service bắt buộc kiểm tra business permission, ownership, trạng thái tài nguyên và các điều kiện nghiệp vụ.

Không gọi repository trực tiếp từ router cho endpoint nghiệp vụ chỉ vì operation đơn giản. Service vẫn là ranh giới use case và transaction.

Không để service gọi router. Không để repository phụ thuộc FastAPI.

## 6. Ranh giới module và aggregate

> **Scope:** Tiêu chí phân định domain module theo aggregate root, vòng đời nghiệp vụ, nguyên tắc phụ thuộc một chiều và hai công cụ canh ranh giới.
>
> **Keywords:** `aggregate root`, `module boundary`, `tach.toml`, `importlinter.toml`, `foundation modules`, `single direction`

### Module không đồng nghĩa với table

Một module đại diện cho một domain hoặc aggregate có vòng đời nghiệp vụ chung.

Ví dụ conversations sở hữu:

~~~text
conversations/
├── conversations
├── turns
├── turn_files
├── conversation_participants
└── conversation_user_state
~~~

Ví dụ shares sở hữu:

~~~text
shares/
├── conversation_shares
├── share_snapshots
├── share_snapshot_turns
├── share_snapshot_files
├── share_snapshot_turn_files
├── conversation_copy_jobs
└── conversation_copy_files
~~~

Không tách turns hoặc share_snapshot_turns thành module độc lập nếu chúng:

- Không có vòng đời độc lập.
- Luôn được truy cập thông qua aggregate cha.
- Chia sẻ permission và transaction với tài nguyên cha.
- Không có API/use case độc lập rõ ràng.

### Khi nào nên tạo module mới

Chỉ tạo module mới khi phần nghiệp vụ:

- Có vòng đời độc lập.
- Có API/use cases riêng.
- Có permission policy riêng.
- Có transaction boundary tương đối độc lập.
- Có khả năng phát triển mà không cần biết implementation nội bộ của module khác.

### Module nền tảng

Các module đã chốt:

~~~text
auth
workspaces
organizations
authorization
~~~

Các module mới phải sử dụng lại những module trên.

Không có module `users`, `members` hay `invitations`: bảng `users` thuộc `auth`; thành viên, vai trò và lời mời thuộc `organizations`
(`members.py`, `roles.py`, `invitations.py`).

Ví dụ:

- Conversation thuộc một workspace hiện có và có `owner_user_id` tham chiếu `users`, không tạo bảng user hay workspace mới.
- Folder thuộc workspace hiện có (`workspace_id`), không tạo khái niệm tenant riêng.
- Share của chat tổ chức chỉ mở cho thành viên đang hoạt động của tổ chức đó, xác định qua `organization_members`, không tạo identity system riêng.
- Permission mới (ví dụ `conversation.share`) được đăng ký trong catalog của authorization hiện có, không tạo role table riêng.

### Phụ thuộc giữa module

Ưu tiên dependency một chiều và public contract rõ ràng.

Không import repository nội bộ của module khác để né service. Khi một use case cần dữ liệu module khác:

1. Gọi public service/query interface của module sở hữu dữ liệu.
2. Tạo orchestration service ở module sở hữu use case.
3. Extract một shared policy/value object nếu nó thật sự dùng chung.
4. Với read query tổng hợp có yêu cầu hiệu năng, có thể join table qua repository của module sở hữu màn hình/query, nhưng phải tôn trọng ownership, tenant scope và không ghi dữ liệu module khác.

Chọn cách nào: cần quy tắc, quyền hoặc thay đổi dữ liệu của module kia thì gọi service (cách 1); chỉ cần thêm cột để hiển thị một danh sách, như tên
người dùng, thì join chỉ đọc (cách 4) và ghi bảng đó vào `BORROWED`. Module cùng tầng trong `importlinter.toml` (ví dụ `organizations` và `shares`)
không gọi nhau, nên chỉ còn cách 4 hoặc chuyển use case lên module cao hơn.

Không tạo circular dependency giữa modules.

Hàm mà module khác gọi được (có tên trong `[[interfaces]]`) là hợp đồng:

- Nhận và trả kiểu có tên: dataclass `frozen` hoặc schema, như `StoredFile` (`files`), `Transcript` (`conversations`), `ToolApproval` (`ai`). Không
  `RowMapping`: tên cột là chuyện riêng của module sở hữu, đổi cột thì module kia chỉ hỏng lúc chạy. Bên trong một module vẫn dùng `RowMapping`.
- Docstring nói rõ ai đã kiểm tra quyền, hàm có commit hay tham gia transaction của nơi gọi, và lỗi nào có thể trả về.
- Quy tắc nằm ở module sở hữu nó, không ở `common` hay `infrastructure`: luật mật khẩu ở `auth/schemas.py`; endpoint nào cũng tự ghi giới hạn tần suất của mình
  khi gọi `rate_limit`; câu trả lời hợp lệ cho `ask_user` ở `ai/tools/interrupts.py`.
- Service tự kiểm tra quyền, không dựa vào việc router đã kiểm: `LlmAdminService` từ chối người không phải superuser ngay khi được tạo.

### Máy canh ranh giới

`scripts/gate.sh` chạy hai công cụ này, nên vi phạm làm pre-commit và CI đỏ:

- `tach.toml`: mỗi module khai báo được gọi module nào (`depends_on`) và cho module khác dùng gì (`[[interfaces]]`). Symbol không liệt
  kê là riêng tư; repository không bao giờ công khai.
- `importlinter.toml`: `common` không phụ thuộc gì; `infrastructure` không import module; chỉ repository dùng định nghĩa bảng; FastAPI chỉ ở lớp
  HTTP; thư viện agent chỉ ở `ai`, `conversations`, `llm`; các module xếp tầng một chiều. Vài ngoại lệ có sẵn ghi kèm lý do ngay trong file.

`tests/architecture/` canh phần còn lại: mỗi bảng có đúng một module ghi, module khác chỉ đọc khi có tên trong `BORROWED`; thư mục module nào
cũng phải khai báo, kể cả bề mặt công khai (thiếu thì Tach coi là công khai hết); không có `# tach-ignore`; module công khai từng tên chứ không cả file; hàm công khai khai báo kiểu trả về
và không đưa ra `RowMapping`; bảng import theo tên ở đầu file; SQL trong `text()` là chuỗi viết liền, không ghi dữ liệu; không import module bằng chuỗi;
trigger hay khóa ngoại nào làm đổi bảng của module khác phải có tên trong `FOLLOWS`. `test_tools_catch.py` chạy hai công cụ trên code cố ý vi phạm:
thêm luật vào `importlinter.toml` thì thêm một vi phạm mẫu ở đó.

Import bị chặn thì gọi service công khai của module kia, hoặc xem lại code đang ở đúng module chưa. Không thêm ngoại lệ, không import trễ trong hàm
hay dưới `TYPE_CHECKING` để né: công cụ vẫn thấy. Cần mở rộng bề mặt công khai thì sửa `tach.toml` trong cùng thay đổi và nêu lý do.

Thêm module mới: làm theo [docs/backend_refactor/09-them-module-moi.md](../docs/backend_refactor/09-them-module-moi.md).

## 7. Cấu trúc chuẩn của mỗi module

> **Scope:** Quy định cấu trúc tệp tối thiểu và ngưỡng phân tách thành package cho router, schemas, service và repository.
>
> **Keywords:** `router.py`, `schemas.py`, `service.py`, `repository.py`, `module structure`

Mỗi module tuân theo cấu trúc tối thiểu:

~~~text
modules/<feature>/
├── __init__.py
├── router.py
├── schemas.py
├── service.py
└── repository.py
~~~

Khi module lớn, được phép tách có chủ đích:

~~~text
modules/conversations/
├── __init__.py                 # rỗng
├── router.py
├── schemas.py
├── service.py                  # conversation: tạo, đọc, đổi tên, tổ chức, xóa
├── turns.py                    # use case lượt hỏi/đáp: send, edit, regenerate, resume, stop
├── participants.py             # người được mời vào chat
├── attachments.py              # file của một lượt
├── repository.py               # bảng conversations
├── turn_repository.py
├── participant_repository.py
├── attachment_repository.py
├── connect.py                  # nối lại trạng thái chat và lượt đang chạy
├── export.py
├── search.py
├── titles.py                   # đặt tên chat sau commit
└── tree.py                     # điều hướng cây turn
~~~

Cây trên rút gọn từ `modules/conversations/`: tách theo use case, mỗi file có nội dung thật.

- Service phụ đặt theo việc (`turns.py`, `members.py`); repository phụ đặt là `<việc>_repository.py` và thêm vào hai luật về repository trong
  `importlinter.toml`.
- `__init__.py` của mọi package để rỗng (có test canh): không logic, không import lại. Bề mặt công khai khai báo ở `tach.toml`.

Chỉ tạo file khi có nội dung thật sự. Không tạo hàng loạt file rỗng để giống template.

Không tạo models.py chứa ORM model. Database table definitions đến từ `app.infrastructure.database.generated_tables`.

Không tách sớm. Chỉ tách khi file lớn, có nhiều aggregate con hoặc có ranh giới trách nhiệm rõ.

## 8. Trách nhiệm từng layer

> **Scope:** Phân công trách nhiệm chi tiết và các giới hạn nghiêm ngặt của từng layer: router.py, schemas.py, service.py và repository.py.
>
> **Keywords:** `Router`, `Schemas`, `Service`, `Repository`, `DTO`, `AsyncSession`, `transaction boundary`

### 8.1 router.py

Router tương đương Controller trong NestJS.

Router được phép:

- Khai báo path, method, status code và response model.
- Nhận path/query/header/body.
- Inject database session và shared dependencies.
- Resolve current user và organization context.
- Gọi đúng service use case.
- Chuyển kết quả service sang response khi mapping chỉ thuộc HTTP.

Router không được:

- Viết SQL. Query quá phức tạp hoặc đặc thù PostgreSQL mà SQLAlchemy không diễn đạt được thì dùng `text()` có tham số, và vẫn đặt trong repository.
- Gọi generated table trực tiếp.
- Chứa business rule.
- Tự commit/rollback transaction.
- Tự kiểm tra permission phức tạp.
- Gửi email hoặc gọi RustFS trực tiếp.
- Chứa retry logic.
- Trả raw database Row cho client.

Ví dụ:

~~~python
from fastapi import APIRouter, status

from app.infrastructure.database.session import SessionDep
from app.infrastructure.http.authentication import CurrentUser
from app.modules.conversations.schemas import (
    ConversationCreate,
    ConversationResponse,
)
from app.modules.conversations.service import ConversationService
from app.modules.workspaces.dependencies import CurrentWorkspace

router = APIRouter(tags=["Conversations"])


@router.post(
    "/workspaces/{workspace_id}/conversations",
    status_code=status.HTTP_201_CREATED,
    response_model=ConversationResponse,
)
async def create_conversation(
    data: ConversationCreate,
    workspace: CurrentWorkspace,
    user: CurrentUser,
    session: SessionDep,
) -> ConversationResponse:
    return await ConversationService(session).create(
        user=user, workspace=workspace, data=data
    )
~~~

Ví dụ trên rút gọn từ `modules/conversations/router.py`. Agent vẫn phải theo dependency types và constructor convention thực tế của repository.

`CurrentWorkspace` cần `{workspace_id}` trong path. Route dưới `/conversations/{conversation_id}` không có nó: router chỉ truyền `user` và
`conversation_id`, service lấy chat qua `ConversationService.require_readable` (ai đọc được chat) hoặc `owned` (việc chỉ chủ chat làm).

### 8.2 schemas.py

Schema tương đương DTO:

- Validate request shape.
- Định nghĩa response contract.
- Generate OpenAPI.
- Tách API data khỏi database representation.

Naming đề xuất:

~~~text
ConversationCreate
ConversationUpdate
ConversationResponse
ConversationListItem
ConversationListResponse
ConversationSearchResponse
~~~

Quy tắc:

- Dùng Pydantic v2 syntax.
- Không dùng database Table hoặc Row làm response model.
- Không để internal-only field, secret, password hash hoặc storage credential lọt vào response.
- Field optional trong update phải phân biệt rõ omitted và explicit null.
- Validation đơn giản về format/shape nằm ở schema.
- Validation cần database, permission hoặc business state nằm ở service.
- Dùng datetime timezone-aware.
- UUID ở Python dùng uuid.UUID.
- Decimal/money dùng Decimal hoặc integer minor units theo contract; không dùng float tùy tiện.

Ví dụ:

~~~python
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel

from app.common.schemas import Input, Name


class FolderCreate(Input):
    name: Name


class FolderResponse(BaseModel):
    id: UUID
    workspace_id: UUID
    name: str
    created_at: datetime
    updated_at: datetime
~~~

Ví dụ trên lấy từ `modules/folders/schemas.py`. `Input` (`app/common/schemas.py`) là base của request body và từ chối field lạ (`extra="forbid"`); `Name` là kiểu có sẵn đã strip, giới hạn độ dài và chặn control character.

Không dùng ConfigDict(from_attributes=True) theo thói quen nếu dữ liệu trả về là mapping và project có mapper riêng. Theo convention thực tế: repository trả `RowMapping` cho service cùng module, service dựng response bằng `Response.model_validate(dict(row))`, nên ví dụ trên không cần `from_attributes`.

### 8.3 service.py

Service là nơi thực thi use case.

Service chịu trách nhiệm:

- Business rule.
- Authorization theo actor, permission, organization và resource ownership.
- Orchestrate một hoặc nhiều repository.
- Transaction boundary.
- Idempotency/business conflict.
- Domain exception.
- Điều phối integration như email, storage và tác vụ nền (Runner, `background.spawn`) thông qua abstraction chung.
- Bảo đảm thay đổi nhiều bảng là atomic khi nghiệp vụ yêu cầu.

Service không được:

- Phụ thuộc Request/Response của FastAPI.
- Trả HTTPException trực tiếp nếu project dùng domain exception chung.
- Xây SQL phức tạp thay repository.
- Tự tạo database engine/session.
- Tin organization_id hoặc role do request body gửi lên.
- Commit rải rác nhiều lần trong một use case.

Ví dụ:

~~~python
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.principal import Principal
from app.modules.authorization.service import AuthorizationService
from app.modules.conversations.repository import ConversationRepository
from app.modules.conversations.schemas import (
    ConversationCreate,
    ConversationResponse,
)
from app.modules.workspaces.schemas import WorkspaceContext


class ConversationService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._conversations = ConversationRepository(session)

    async def create(
        self, *, user: Principal, workspace: WorkspaceContext, data: ConversationCreate
    ) -> ConversationResponse:
        await AuthorizationService(self._session).require(
            workspace, "conversation", "create"
        )
        row = await self._conversations.create(
            workspace_id=workspace.id, owner_user_id=user.id, title=data.title
        )
        await self._session.commit()
        return ConversationResponse.model_validate({**dict(row), "is_owner": True})
~~~

Khi use case có điều kiện duy nhất cần trả lỗi thân thiện, service kiểm tra trước rồi vẫn bắt xung đột do database constraint (race condition), như `FolderService.create`:

~~~python
        await self._ensure_free_name(workspace.id, user.id, data.name)
        try:
            row = await self._folders.create(
                workspace_id=workspace.id, owner_user_id=user.id, name=data.name
            )
            await self._session.commit()
        except IntegrityError:
            # Một request đồng thời đã lấy tên sau lúc kiểm tra.
            await self._session.rollback()
            fail(409, "folder_name_taken")
~~~

Cả hai đoạn trên rút gọn từ `modules/conversations/service.py` và `modules/folders/service.py`; lỗi nghiệp vụ được ném bằng `fail(status, code)` (`from app.common.errors import fail`). Permission hợp lệ do `modules/authorization/catalog.py` quyết định; phải tái sử dụng authorization service/policy thực tế.

### 8.4 repository.py

Repository chịu trách nhiệm:

- Xây select/insert/update/delete.
- Join và aggregate database.
- Pagination, ordering và filtering ở database.
- Lock row khi use case yêu cầu.
- Nhận organization_id rõ ràng.
- Trả dữ liệu có type/map rõ cho service.

Repository không được:

- Chứa HTTP concept.
- Raise HTTPException.
- Kiểm tra permission của actor.
- Điều phối email/task/storage.
- Commit hoặc rollback.
- Tạo session mới.
- Bỏ tenant filter.
- Trả query object ra router.

Repository chỉ dùng Table từ generated_tables.py:

~~~python
from uuid import UUID

from sqlalchemy import RowMapping, func, insert, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.database.generated_tables import (
    t_conversation_folders as folders,
)


class FolderRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def name_taken(
        self, *, workspace_id: UUID, owner_user_id: UUID, name: str
    ) -> bool:
        statement = select(folders.c.id).where(
            folders.c.workspace_id == workspace_id,
            folders.c.owner_user_id == owner_user_id,
            func.lower(func.btrim(folders.c.name)) == name.strip().lower(),
        )
        return (await self._session.execute(statement.limit(1))).first() is not None

    async def create(
        self, *, workspace_id: UUID, owner_user_id: UUID, name: str
    ) -> RowMapping:
        statement = (
            insert(folders)
            .values(workspace_id=workspace_id, owner_user_id=owner_user_id, name=name)
            .returning(folders)
        )
        return (await self._session.execute(statement)).mappings().one()
~~~

Ví dụ trên rút gọn từ `modules/folders/repository.py` (bản thật còn `except_id` cho trường hợp đổi tên).

Không nhận organization_id (với dự án này là `workspace_id`, xem mục 1) từ `data.model_dump()` nếu tenant context đã được resolve. Luôn truyền giá trị tin cậy từ context, như `workspace_id=workspace.id` ở ví dụ trên.

## 9. Database schema là nguồn sự thật

> **Scope:** Nguyên tắc lấy PostgreSQL schema làm nguồn sự thật duy nhất, quy trình cập nhật generated_tables.py và thiết kế constraints/indexes.
>
> **Keywords:** `source of truth`, `migrations`, `generated_tables.py`, `dbmate`, `unique constraints`, `indexes`

### Quy tắc bắt buộc

- PostgreSQL schema, migrations và constraints là nguồn sự thật về bảng/cột/index/foreign key/enum.
- app/infrastructure/database/generated_tables.py là output được sinh tự động.
- Không sửa generated_tables.py bằng tay.
- Không tạo models.py thủ công trong từng module để định nghĩa lại cùng bảng.
- Không dùng metadata.create_all để thay thế migration trong production.
- Migration là SQL thuần chạy bằng dbmate; không dùng Alembic.
- Không để schema API phụ thuộc trực tiếp vào generated table object.
- Repository import table từ generated_tables.py.

### Luồng thay đổi database

~~~text
Yêu cầu nghiệp vụ
  -> dbmate new <tên>            (sinh file migration SQL thuần)
  -> viết DDL trong -- migrate:up / -- migrate:down
  -> review tenant keys, constraints và indexes
  -> diễn tập trên database dùng một lần (mục 29)
  -> dbmate --no-dump-schema up  (apply, ghi version vào schema_migrations)
  -> uv run db export --clean    (sinh lại db/schema/schema.sql)
  -> uv run db generate          (sinh lại generated_tables.py)
  -> cập nhật repository
  -> cập nhật Pydantic schemas/API contract
  -> cập nhật tests
  -> regenerate frontend OpenAPI client/types nếu contract đổi
~~~

Hai file generated không bao giờ sửa tay, và luôn sinh lại từ một database đã
apply đủ bộ migration. Nếu chúng được export từ một database có lịch sử riêng
của máy dev thì nội dung sẽ lệch với bộ migration trong repo mà không ai thấy.

Trước khi thay đổi schema, agent phải tìm:

~~~bash
rg -n "generated_tables|sqlacodegen|reflect|schema" backend/pyproject.toml backend/src backend
rg -n "migrate:up|migrate:down|schema_migrations" db backend
rg -n "<table_name>|<column_name>" backend/src backend/tests
~~~

Phải dùng lệnh đã chốt ở mục 29 và 32. Không tự phát minh command, không tự cài
thêm một migration tool thứ hai.

### Constraints và indexes

Business invariant quan trọng phải được bảo vệ ở database khi có thể:

- Unique constraint.
- Foreign key.
- Check constraint.
- Not-null.
- Composite uniqueness có organization_id.
- Index theo organization_id và các filter/sort phổ biến.

Service vẫn cần kiểm tra để trả lỗi thân thiện, nhưng database constraint là lớp bảo vệ cuối trước race condition.

Ví dụ unique theo tenant:

~~~text
UNIQUE (organization_id, email)
~~~

Không tạo global unique email nếu nghiệp vụ cho phép cùng email ở nhiều organization.

### Generated file trong code review

Khi generated_tables.py thay đổi:

- Xác nhận thay đổi tương ứng migration/DDL.
- Kiểm tra không có table/cột unrelated biến mất do generate sai database.
- Không chỉnh diff generated bằng tay.
- Chạy generation lại từ clean schema nếu script hỗ trợ.

## 10. Database session và transaction

> **Scope:** Vòng đời AsyncSession theo request, ranh giới transaction do Service điều phối và cơ chế xử lý đồng thời (concurrency).
>
> **Keywords:** `AsyncSession`, `transaction boundary`, `session.begin`, `SELECT FOR UPDATE`, `concurrency`, `row lock`

### Session

- `infrastructure/database/session.py` là nơi duy nhất cấu hình engine (`get_engine`) và mở session (`SessionDep`, `open_session`).
- Session là request-scoped.
- Không tạo engine ở module.
- Không lưu AsyncSession trong global singleton.
- Việc chạy nền (Runner, `background.spawn`) tự mở session theo lifecycle riêng bằng `open_session`.
- Repository dùng session được inject từ service/request scope.

- Mỗi truy vấn có giới hạn `DB_STATEMENT_TIMEOUT_SECONDS`, tính cả lúc chờ khóa. Truy vấn chậm thì sửa truy vấn hoặc thêm index, không nới giới hạn chung.

### Transaction boundary

Service sở hữu transaction boundary.

~~~text
Router
  -> inject session
  -> Service
       -> begin transaction
       -> Repository A
       -> Repository B
       -> flush
       -> commit khi block thành công
       -> rollback khi exception
~~~

Repository:

- Không commit.
- Không rollback.
- Có thể flush nếu cần ID/constraint sớm và convention cho phép.
- Không mở transaction lồng nhau tùy tiện.

Không để một use case commit giữa chừng rồi tiếp tục xử lý các bước bắt buộc khác. Nếu side effect ngoài database như gửi email hoặc bắt đầu việc nền (`background.spawn`, Runner) phải xảy ra sau commit, thiết kế rõ:

- after-commit action;
- outbox pattern;
- hoặc trạng thái retry/idempotency phù hợp.

Không giữ database transaction mở trong lúc gọi AI service, gửi email, upload file lâu, băm mật khẩu hay chờ một lượt dừng. Tách phase và persist state rõ ràng:

- Một câu `SELECT` cũng mở transaction và giữ một kết nối của pool. Trước việc lâu phải có `commit()`; sau `commit()` cuối cùng không đọc thêm. Session của request chỉ đóng **sau** khi `BackgroundTasks` chạy xong, nên đọc thêm sau commit là giữ kết nối suốt lúc gửi thư.
- Test bằng `open_transactions` (`tests/support/transactions.py`) đúng lúc việc lâu đang chạy, như `tests/api/auth/test_slow_work.py`.

### Concurrency

Khi nhiều request có thể sửa cùng tài nguyên:

- Dùng unique constraint cho uniqueness.
- Dùng row lock với SELECT ... FOR UPDATE khi workflow yêu cầu serialize.
- Mọi nơi sửa cùng một nhóm dữ liệu phải khóa cùng một chỗ, trước khi đọc: phiên đăng nhập và mật khẩu khóa dòng `users`; thành viên, vai trò, lời mời gọi `lock_organization`.
- Dùng optimistic concurrency/version field nếu phù hợp.
- Map IntegrityError/serialization conflict thành domain error rõ ràng.
- Không chỉ check-then-insert mà thiếu database constraint.

## 11. Tenant isolation theo organization_id

> **Scope:** Yêu cầu bảo mật cô lập tenant bắt buộc đối với mọi truy vấn dữ liệu, thao tác ghi, join liên bảng và regression tests.
>
> **Keywords:** `organization_id`, `tenant isolation`, `multi-tenant`, `test_workspace_isolation.py`, `cross-tenant`, `RLS`

Đây là yêu cầu bảo mật bắt buộc, không phải convention tùy chọn.

### Nguồn organization context

organization_id tin cậy phải đến từ:

- Authenticated membership/session context.
- Path/header đã được dependency validate với membership.
- Việc chạy nền do chính backend khởi động (ví dụ lượt agent) mang tenant từ context đã resolve và được kiểm tra lại từ database.

Không tin organization_id chỉ vì client gửi trong body.

### Repository rules

Mọi query đối với dữ liệu tenant phải có organization_id (với bảng của dự án chat là `workspace_id`, xem mục 1). Các đoạn dưới đây là minh họa chung, không phải code của repository:

~~~python
select(conversations).where(
    conversations.c.workspace_id == workspace_id,
    conversations.c.id == conversation_id,
)
~~~

Update/delete cũng bắt buộc tenant scope:

~~~python
update(conversations).where(
    conversations.c.workspace_id == workspace_id,
    conversations.c.id == conversation_id,
)
~~~

Không được:

~~~python
select(conversations).where(conversations.c.id == conversation_id)
~~~

dù ID là UUID. UUID không thay thế tenant filter.

### Insert rules

- Service/repository gán organization_id từ trusted context.
- Không lấy organization_id trực tiếp từ request DTO cho create thông thường.
- Child table phải được xác thực parent thuộc cùng organization.
- Foreign key/composite constraint nên ngăn cross-tenant reference khi schema cho phép.

### Join rules

- Mọi root resource phải scope theo organization_id.
- Join phải tránh ghép dữ liệu khác tenant.
- Với bảng có organization_id ở cả hai phía, ưu tiên join thêm tenant key hoặc dựa trên constraint bảo đảm cùng tenant.
- Cross-organization operation chỉ được phép cho system/super-admin use case có policy rõ và tests riêng.

### Global tables

Chỉ bảng được xác định rõ mới được xem là global, ví dụ:

- System permission catalog.
- Country/timezone reference.
- Global configuration an toàn.

Không suy luận một bảng là global chỉ vì nó chưa có organization_id. Nếu không rõ, dừng và kiểm tra schema/requirements.

### Isolation tests

Mọi module tenant-aware mới phải có test chứng minh:

- Organization A không đọc được dữ liệu của B.
- A không update/delete dữ liệu của B.
- A không attach child vào parent của B.
- Filter/search/export không rò dữ liệu B.
- Việc chạy nền (Runner, `background.spawn`) không xử lý nhầm tenant.
- Permission ở A không tự áp dụng cho B.

`tests/security/` (`test_workspace_isolation.py`, `test_organization_isolation.py`, `test_conversation_privacy.py`) là security regression suite quan trọng và không được bỏ qua.

Nếu PostgreSQL RLS được bật về sau, application-level organization filter vẫn phải rõ ràng trừ khi kiến trúc được sửa đổi chính thức. RLS là defense in depth, không phải lý do để viết query mơ hồ.

## 12. Authentication

> **Scope:** Thẩm quyền xác thực người dùng tập trung tại FastAPI, danh mục endpoint, quản lý cookie bảo mật và chính sách credential.
>
> **Keywords:** `login`, `logout`, `refresh token`, `cookies`, `HttpOnly`, `password hash`, `rate limit`

FastAPI là authentication authority.

Endpoint dự kiến:

~~~text
POST /api/v1/auth/login
POST /api/v1/auth/logout
POST /api/v1/auth/refresh
GET  /api/v1/auth/me
~~~

Quy tắc:

- Không log password, access token, refresh token, cookie hoặc credential.
- Password phải hash bằng algorithm đã chốt trong `modules/auth/credentials.py`.
- Không tự viết cryptography.
- So sánh secret/token bằng library an toàn.
- Refresh token rotation/revocation phải theo security contract.
- Cookie phải có HttpOnly, Secure và SameSite phù hợp.
- Nếu dùng cookie auth, CSRF policy phải được thiết kế và test.
- Rate-limit login/verification/reset endpoints nếu infrastructure hỗ trợ.
- Error không được tiết lộ tài khoản có tồn tại khi security contract yêu cầu chống enumeration.
- Session/token expiry dùng UTC.
- User disabled/revoked phải bị chặn theo policy.

Authentication dependency chỉ trả principal/context đã validate. Không truyền raw token sâu xuống service.

### Phiên của trình duyệt (cookie)

Trang web gửi header `X-Session-Mode: cookie` khi `login`, `refresh` và `session`. Khi đó:

- Access token nằm trong cookie `access_token` (`HttpOnly`, `SameSite=Lax`, `Path=/`, `Secure` theo `COOKIE_SECURE`), sống bằng thời hạn phiên refresh (cookie phiên nếu không chọn "ghi nhớ"), và **không** có trong JSON (`access_token` là `null`). Refresh token vẫn ở cookie `refresh_token` (`SameSite=Strict`, `Path=/api/v1/auth`).
- Client không phải trình duyệt (script, test, `loadtest`) không gửi header đó, nhận token trong body và dùng `Authorization: Bearer` như trước.
- `current_user` đọc header `Authorization` trước, cookie sau; header thắng khi có cả hai. Một request **đổi dữ liệu** xác thực bằng cookie phải qua `require_same_origin` (`infrastructure/http/csrf.py`: `Sec-Fetch-Site` phải là `same-origin`, `Origin` phải thuộc `ALLOWED_ORIGINS`, thiếu cả hai thì từ chối). Request dùng Bearer không bị kiểm tra này. `GET`, `HEAD`, `OPTIONS` không bị kiểm tra nên **không được có tác dụng phụ**.
- `optional_user` (endpoint công khai): cookie hết hạn, sai hoặc đã thu hồi nghĩa là "chưa đăng nhập", không phải lỗi 401, vì trình duyệt tự gắn cookie vào mọi request. Bearer sai vẫn là 401.
- `logout` và `logout-all` chạy được khi access token đã hết hạn: khi không có token hợp lệ, refresh cookie xác định phiên cần thu hồi. Chúng xóa cả ba cookie và yêu cầu `require_same_origin` khi không dùng Bearer.

## 13. Authorization

> **Scope:** Mô hình phân quyền RBAC gắn với organization scope, danh mục quyền nghiệp vụ và quy chuẩn xử lý HTTP 401/403.
>
> **Keywords:** `RBAC`, `permissions`, `roles`, `organization scope`, `HTTP 401`, `HTTP 403`

Authorization sử dụng:

~~~text
RBAC
  + organization scope
  + resource ownership/business policy khi cần
~~~

Permission đặt tên theo dạng `<resource>.<action>`. Catalog hiện có trong `modules/authorization/catalog.py` (ví dụ):

~~~text
organization.manage
member.manage
role.manage

conversation.create
conversation.share

tool.search_web
tool.create_file
~~~

Mỗi tool của agent có một permission `tool.<tên tool>`. Key của permission ổn định: đổi tên là một data migration.

Quy tắc:

- Permission catalog và role mapping thuộc module authorization.
- Module mới đăng ký permission vào nền tảng hiện có.
- Không tạo role/permission table riêng trong module nghiệp vụ.
- Không hard-code role name ở nhiều service nếu permission check diễn đạt đúng hơn.
- Super-admin bypass nếu có phải tập trung và có audit/test.
- Service kiểm tra permission trên organization/resource cụ thể.
- Frontend hide button không thay thế backend check.
- Trả 401 cho chưa xác thực và 403 cho đã xác thực nhưng không có quyền.
- Tránh để 404/403 làm lộ resource theo policy; dùng shared exception mapping nhất quán.

## 14. Shared code và quy tắc reuse-first

> **Scope:** Thứ tự tìm kiếm mã nguồn hiện có trước khi tạo mới, phân định vị trí đặt code và quy tắc giữ gìn thư mục common.
>
> **Keywords:** `reuse-first`, `app/common`, `ripgrep search`, `code location`, `utils anti-pattern`

Trước khi tạo function, class, dependency, schema, exception, repository helper hoặc integration mới, bắt buộc tìm implementation hiện có.

### Thứ tự tìm

1. Module hiện tại.
2. app/common.
3. app/config.
4. app/infrastructure.
5. Module nền tảng có ownership phù hợp.
6. Module tương tự.
7. Dependency đã cài trong pyproject.toml.

### Lệnh tìm bắt buộc

Tìm theo tên dự kiến, từ đồng nghĩa và hành vi:

~~~bash
rg -n "get_current_user|CurrentUser|authenticate" backend/src backend/tests
rg -n "organization_id|WorkspaceContext|CurrentWorkspace" backend/src backend/tests
rg -n "AuthorizationService|permission_denied" backend/src backend/tests
rg -n "page_params|Pagination" backend/src backend/tests
rg -n "DomainError|fail\(|exception_handler" backend/src
rg -n "SessionDep|open_session|AsyncSession" backend/src
rg -n "S3|RustFS|presigned|object_key|storage" backend/src backend/tests
rg -n "Mailer|Letter|deliver" backend/src
rg -n "<function_name>|<feature_keyword>" backend/src backend/tests
~~~

Nếu đã có implementation phù hợp:

- Dùng lại trực tiếp.
- Mở rộng backward-compatible nếu abstraction hiện có đúng ownership.
- Refactor ra common khi có ít nhất hai consumer thật sự và abstraction độc lập domain.
- Không copy rồi đổi tên.
- Không tạo helper global chỉ cho một use case.

### Quyết định vị trí

| Thành phần | Vị trí |
|---|---|
| Endpoint của conversations | modules/conversations/router.py |
| Conversation request/response DTO | modules/conversations/schemas.py |
| Conversation business logic | modules/conversations/service.py (lượt hỏi/đáp: turns.py) |
| Conversation SQL query | modules/conversations/repository.py |
| Kiểm tra quyền, catalog permission | modules/authorization |
| Workspace hoặc tổ chức của request (`CurrentWorkspace`, `CurrentOrganization`) | modules/workspaces/dependencies.py |
| Người dùng của request (`CurrentUser`, `SuperUser`) | infrastructure/http/authentication.py |
| `Principal`, lỗi nghiệp vụ `fail`, phân trang, kiểu dùng chung của request | common/principal.py, errors.py, pagination.py, schemas.py |
| Đổi lỗi nghiệp vụ thành HTTP | infrastructure/http/error_handlers.py |
| Băm mật khẩu, access token | modules/auth/credentials.py |
| Settings | config/settings.py |
| Session/engine | infrastructure/database/session.py |
| Generated SQLAlchemy tables | infrastructure/database/generated_tables.py |
| RustFS S3 adapter | infrastructure/storage |
| Database/IAM CLI | tools |

Khi chưa chắc một function có dùng chung hay không, đặt nó trong module đang sở hữu use case. Chỉ đưa vào common khi ranh giới đã rõ. Không thiết kế abstraction theo dự đoán mơ hồ.

### common không phải thùng rác

Code trong common phải:

- Không thuộc riêng một domain.
- Có API nhỏ và rõ.
- Không import module feature.
- Không chứa business rule của conversations/files/shares.
- Có tests phù hợp.

Adapter gọi ra ngoài (database, HTTP, Redis, S3, email) thuộc `infrastructure`, không thuộc `common`. `infrastructure` cũng không import module:
khi cần, `main.py` gắn vào lúc khởi động, như `app.state.authenticate`.

Không tạo utils.py tổng hợp hàng trăm function. Dùng package/file theo concern rõ ràng.

## 15. config, common, infrastructure và tools

> **Scope:** Trách nhiệm, phạm vi sử dụng và ranh giới cấm kỵ của 4 thư mục nền tảng config, common, infrastructure và tools.
>
> **Keywords:** `config`, `common`, `infrastructure`, `tools`, `pydantic-settings`, `CLI scripts`

### config

config chứa cấu hình hệ thống tập trung: `settings.py` đọc và validate environment.

Không đọc os.environ rải rác trong modules.

Settings phải:

- Dùng pydantic-settings.
- Có type.
- Fail fast khi biến bắt buộc thiếu.
- Không có production secret hard-coded.
- Không log secret trong model dump.

### common

common chứa khái niệm thuần mà mọi nơi cùng dùng: `Principal`, lỗi nghiệp vụ, phân trang, kiểu của request body, giờ, token. common không import
phần nào khác của app, không dùng SQLAlchemy, Redis hay framework AI.

### infrastructure

infrastructure chứa phần nối với bên ngoài và chỉ phụ thuộc common, config:

- `database`: engine, session, định nghĩa bảng được sinh tự động.
- `http`: xác thực request, CSRF, rate limit, đổi lỗi sang HTTP, request id, OpenAPI.
- `storage`, `redis.py`, `email.py`, `documents.py`: client của dịch vụ ngoài mà nhiều module dùng. Client chỉ phục vụ agent ở trong `ai`: tìm và đọc
  web ở `ai/tools/web.py`, Langfuse ở `ai/observability/tracing.py`.
- `background.py`, `logging.py`.

Không đặt business service hay repository nghiệp vụ vào common hoặc infrastructure.

### tools

tools chứa CLI/maintenance scripts:

- Database generation/inspection.
- Clean schema cho test/dev.
- IAM seed/bootstrap.

Tool:

- Không được import vào runtime request path.
- Phải có guard và config an toàn.
- Không mặc định chạy destructive action.
- Phải xác nhận environment/target rõ trước clean/reset.
- Không dùng production database nếu chưa có bảo vệ rõ.

## 16. API contract

> **Scope:** Chuẩn thiết kế REST API, tiền tố /api/v1, quy ước danh từ số nhiều, mã lỗi đồng nhất, phân trang chuẩn và OpenAPI client.
>
> **Keywords:** `REST API`, `/api/v1`, `HTTP status codes`, `error format`, `pagination`, `OpenAPI`

### Versioning

Public API dùng prefix thống nhất:

~~~text
/api/v1
~~~

Không đưa version rải rác trong từng router nếu main.py đã cấu hình prefix chung.

### Resource naming

- URL dùng danh từ số nhiều.
- Dùng kebab-case khi path có nhiều từ.
- Không đưa động từ CRUD vào URL.
- Action nghiệp vụ được phép khi nó là command rõ, ví dụ POST /conversations/{conversation_id}/turns/{turn_id}/stop.

Ví dụ:

~~~text
GET    /api/v1/workspaces/{workspace_id}/conversations
POST   /api/v1/workspaces/{workspace_id}/conversations
GET    /api/v1/conversations/{conversation_id}
PATCH  /api/v1/conversations/{conversation_id}
DELETE /api/v1/conversations/{conversation_id}
POST   /api/v1/conversations/{conversation_id}/turns/{turn_id}/stop
~~~

### Status codes

- 200: read/update thành công.
- 201: create thành công.
- 202: background processing đã được chấp nhận.
- 204: delete/no-content thành công.
- 400: request semantic không hợp lệ nhưng không thuộc validation field chuẩn.
- 401: chưa xác thực.
- 403: không có quyền.
- 404: resource không tồn tại hoặc policy che giấu resource.
- 409: conflict/duplicate/state transition conflict.
- 422: validation.
- 429: rate limit.

Không trả 200 cho mọi trường hợp lỗi.

### Error format

Error response chuẩn:

~~~json
{
  "error": {
    "code": "folder_name_taken",
    "message": "Tên thư mục đã tồn tại",
    "details": {},
    "request_id": "..."
  }
}
~~~

Quy tắc:

- code ổn định để frontend xử lý, viết snake_case chữ thường (như `folder_name_taken`, `turn_not_found`).
- message thân thiện và an toàn.
- details không lộ SQL, stack trace, token hoặc internals.
- request_id dùng để tra log.
- Domain exception được central handler map sang HTTP.
- Không catch Exception rồi trả 200/None.
- Unknown exception được log với context an toàn và trả generic 500.

### Pagination/filter/sort

Dùng query parameters `page` và `page_size`. `page` bắt đầu từ 1; `page_size`
mặc định là 20 và tối đa là 100.

Response dùng shared schema/convention:

~~~json
{
  "data": [],
  "pagination": {
    "page": 1,
    "page_size": 20,
    "total_items": 0,
    "total_pages": 0,
    "has_next_page": false,
    "has_previous_page": false
  }
}
~~~

Chỉ dùng cursor convention cho endpoint có dữ liệu rất lớn hoặc thay đổi liên tục
khi project đã chốt contract riêng.

Không tự tạo một pagination response khác cho mỗi module.

Repository thực hiện filter/sort/pagination tại database. Không load toàn bộ rồi slice trong Python.

Repository chuyển `page` và `page_size` thành offset nội bộ; không đưa `offset` vào
API contract. Query phải có thứ tự ổn định trước khi phân trang.

Sort field phải allowlist, không ghép raw input vào SQL.

### OpenAPI và frontend

Khi schema hoặc endpoint thay đổi:

1. Chạy backend tests.
2. Kiểm tra OpenAPI generation.
3. Generate lại frontend API types/client bằng script hiện có.
4. Sửa frontend consumer nếu breaking.

Không thay đổi field name/type âm thầm.

## 17. RustFS và object storage

> **Scope:** Contract chuẩn để các module lưu file trên S3-compatible storage, quản lý metadata trong PostgreSQL và upload trực tiếp từ browser mà không làm lộ quyền truy cập.
>
> **Keywords:** `RustFS`, `S3 adapter`, `stored_files`, `file_id`, `presigned URL`, `object_key`, `public`, `private`, `file upload`

RustFS hiện là S3-compatible implementation của dự án. Code phải phụ thuộc abstraction
S3-compatible chung, không phụ thuộc đặc tính riêng của RustFS để sau này có thể chuyển
sang AWS S3, MinIO hoặc dịch vụ tương thích khác.

### 17.1. Ba lớp trách nhiệm

~~~text
Module nghiệp vụ
  -> quyết định ai được upload/download, file thuộc resource nào và policy file
  -> app/infrastructure/storage
       -> tạo object key, presigned request và thao tác object qua adapter
       -> S3-compatible storage

PostgreSQL
  -> lưu metadata đã xác minh và quan hệ nghiệp vụ bằng file_id
S3-compatible storage
  -> lưu binary object
~~~

- Router chỉ nhận/trả HTTP contract và inject `ObjectStorage`.
- Service sở hữu authorization, validation, lifecycle, transaction và cleanup.
- Repository sở hữu query đối với `stored_files` và bảng nghiệp vụ.
- `app/infrastructure/storage` chỉ chứa primitive kỹ thuật dùng chung; không chứa rule riêng
  của tệp đính kèm chat hay tệp do agent sinh.
- Database không lưu binary. Object storage không phải nguồn sự thật cho ownership hay
  authorization.

### 17.2. Shared storage API

Module nghiệp vụ không gọi SDK S3/RustFS trực tiếp. Dùng adapter chung tại:

~~~text
app/infrastructure/storage/
├── client.py       # ObjectStorage protocol và S3-compatible adapter
├── dependencies.py # StorageDep
├── exceptions.py   # lỗi kỹ thuật đã chuẩn hóa
├── file_types.py   # MIME, phần mở rộng và magic bytes
└── schemas.py      # PresignedRequest, ObjectHead
~~~

Adapter cung cấp operation cần thiết:

- Tạo presigned PUT/GET request.
- Head, bounded read, copy và delete object.
- Chuẩn hóa lỗi storage để service map sang error contract của API.
- Chạy SDK đồng bộ qua threadpool để không block async event loop.

Tái sử dụng `ObjectStorage`, `file_types.py` và các hàm dựng key ở
`modules/files/policy.py` trước khi tạo helper mới. Không để `boto3`, tên SDK hoặc
RustFS detail lan vào schema nghiệp vụ.

### 17.3. Contract của `stored_files`

`stored_files` là registry metadata kỹ thuật dùng chung cho object **đã upload và xác
minh thành công**. Bảng này không phải một domain module và không tự biểu diễn file
thuộc conversation, workspace hay user nào.

Schema đã chốt, không thêm field suy đoán nếu chưa có use case thật:

| Cột | Ý nghĩa |
|---|---|
| `id` | UUID ổn định của file; đồng thời dùng làm segment cuối của object key. |
| `bucket` | Bucket vật lý chứa object. Không suy ra từ visibility. |
| `object_key` | Key đầy đủ do backend tạo, bắt đầu bằng `public/` hoặc `private/`. |
| `original_name` | Tên file để hiển thị/download; chỉ là metadata, không dùng làm key/path. |
| `content_type` | MIME type đã được workflow hoàn tất kiểm tra. |
| `visibility` | Chỉ nhận `public` hoặc `private`, phải khớp prefix của `object_key`. |
| `size_bytes` | Kích thước object đã xác minh bằng storage metadata. |
| `checksum_sha256` | SHA-256 lowercase hex khi workflow tính được; có thể null. |
| `uploaded_by` | UUID actor dùng cho audit; không phải ownership hay authorization source. |
| `created_at` | Thời điểm metadata được tạo sau khi upload hoàn tất. |
| `deleted_at` | Soft delete metadata; null khi file còn hiệu lực. |
| `metadata` | Object JSON mô tả thêm (ảnh, trích xuất, preview); không chứa ACL, secret hay presigned URL. |

Không thêm `organization_id`, `resource_type`, `resource_id`, URL hoặc trạng thái upload
vào `stored_files` chỉ để dự phòng. Quan hệ nghiệp vụ nằm ở bảng sở hữu resource:

~~~text
turn_files.stored_file_id               -> stored_files.id   # tệp của một lượt
share_snapshot_files.stored_file_id     -> stored_files.id   # tệp trong bản chụp share
conversation_copy_files.source_stored_file_id, target_stored_file_id
                                        -> stored_files.id   # tệp gốc và bản sao khi chép chat
~~~

Nếu một resource có nhiều file hoặc cần metadata nghiệp
vụ riêng như loại tài liệu, thứ tự hay trạng thái duyệt, tạo relation table trong module
sở hữu aggregate và để relation table tham chiếu `stored_files.id`; không nhồi các field đó vào
`stored_files`.

`uploaded_by` chỉ phục vụ audit. Không authorize, tenant-scope hoặc suy ra owner bằng
field này. Cột tham chiếu `users` với `ON DELETE SET NULL`; service ghi actor đã xác thực.

Chỉ join file còn hiệu lực (`deleted_at IS NULL`).

Không lưu access key, secret key hoặc presigned URL lâu dài trong database.

### 17.4. Bucket, visibility và object key

Dự án dùng một bucket cấu hình bởi `STORAGE_BUCKET` và phân vùng bằng prefix `public/`,
`private/`. Không suy đoán visibility từ tên bucket; `bucket` vẫn được lưu trong metadata
để adapter và database không phụ thuộc một bucket cố định.

Mọi tệp hiện nay đều private, tenant là workspace; các hàm dựng key nằm ở
`modules/files/policy.py`:

~~~text
private/workspaces/{workspace_id}/files/{file_id}                              # file_key: key cuối
private/temp/uploads/workspaces/{workspace_id}/users/{user_id}/{file_id}       # upload_key: chỗ browser PUT trước khi complete
~~~

Chỉ thêm dạng key mới khi backend đã có aggregate và use case tương ứng. Mọi segment động
không phải UUID phải đến từ allowlist hoặc được validate. Object key phải bao gồm tenant
scope hoặc mapping metadata không thể mơ hồ.

- Backend là bên duy nhất tạo bucket/key; không nhận bucket hay object key từ client.
- Không dùng `original_name` làm key và không ghép path từ filename người dùng.
- Key tenant data phải chứa `workspace_id` tin cậy từ context và resource ID đã được
  kiểm tra thuộc tenant đó.
- `visibility = 'public'` bắt buộc key bắt đầu `public/`; `private` bắt buộc bắt đầu
  `private/`. Database constraint cũng bảo vệ invariant này.
- Cặp `(bucket, object_key)` phải duy nhất.

### 17.5. Public và private access

Dự án chưa có file public và chưa có cấu hình URL public. Nếu thêm asset đọc ẩn danh
(avatar, branding): bucket policy chỉ mở anonymous GET cho prefix `public/`, **không mở
toàn bộ bucket**, và URL được dựng khi serialize, không lưu vào database vì host/CDN có
thể đổi.

`private/` tuyệt đối không có anonymous URL. Download private file phải đi qua endpoint
đã authenticate/authorize và trả presigned GET ngắn hạn, hoặc backend proxy khi policy
bắt buộc. Không biến file private thành public chỉ để frontend hiển thị được.

### 17.6. Presigned upload workflow chuẩn

Flow đang dùng cho tệp đính kèm chat (`modules/files`) và là mẫu cho upload mới:

~~~text
1. Client -> FastAPI: xin upload với original_name, content_type, size_bytes
2. FastAPI: authenticate/authorize, validate policy, tạo file_id và private temp key
3. FastAPI -> Client: file_id + presigned PUT URL + method + headers + expiry
4. Client -> S3 endpoint: PUT binary trực tiếp với đúng headers được ký
5. Client -> FastAPI: complete(file_id, metadata)
6. FastAPI: tự dựng lại temp key từ actor và workspace; đọc object có giới hạn kích thước
7. FastAPI: kiểm tra size, MIME, magic bytes, tính SHA-256 trên chính các byte vừa đọc
8. FastAPI: insert stored_files rồi commit; complete lần hai nhận 409 và không ghi đè được object, trừ khi object chưa có (process chết giữa bước 8 và 9): cùng byte thì ghi bù
9. FastAPI: ghi đúng các byte đã kiểm sang final key; storage lỗi thì xóa row và trả 503
10. FastAPI: luôn xóa temp; trả metadata. File gắn vào resource ở use case sau (gửi câu hỏi kèm file_id)
~~~

Không tạo row `stored_files` ở bước xin URL cho upload tạm hiện tại. Chỉ persist metadata
sau khi complete đã xác minh object; upload dở dang vì vậy không trở thành file hợp lệ.
Temp object cần lifecycle/cleanup ở storage để tự hết hạn nếu client bỏ dở.

Presigned response phải trả cả `method` và `headers`; frontend phải gửi chính xác các
header đã ký, đặc biệt `Content-Type`. Upload binary đi thẳng tới S3 endpoint, không gửi
cookie hay bearer token của FastAPI tới URL presigned.

Endpoint nên theo cặp use case rõ ràng, như `modules/files/router.py`:

~~~text
POST /workspaces/{workspace_id}/uploads                     # validate và cấp file_id + presigned PUT
POST /workspaces/{workspace_id}/uploads/{file_id}/complete  # xác minh object rồi lưu stored_files
~~~

Request không chứa `bucket`, `object_key`, `visibility`, `uploaded_by` hoặc URL; service
suy ra các giá trị đó từ use case, actor và tenant context đáng tin cậy.

Backend phải tự xác minh, không tin metadata client khai báo:

- Giới hạn `size_bytes` trước khi cấp URL và kích thước thật từ HEAD/stream.
- Allowlist MIME type theo từng use case; extension chỉ là tín hiệu phụ.
- Magic bytes/file signature với định dạng hỗ trợ.
- Actor, organization, resource ownership và permission.
- Temp/final key được dựng lại từ trusted IDs, không lấy từ request.
- Checksum SHA-256 khi workflow cần integrity/dedup/audit.
- Malware scan trước khi file rủi ro được download hoặc xử lý tiếp.

Tệp chat giới hạn 10 MiB (`MAX_FILE_BYTES`) nên backend được phép bounded-read để kiểm tra
signature và tính SHA-256. Với file tài liệu, import/export hoặc file lớn, không đọc toàn bộ binary vào memory;
dùng streaming, checksum do storage hỗ trợ hoặc background scanner phù hợp.

**Ngoại lệ: người upload ẩn danh.** Flow trên giả định bước 2 nhận ra được actor. Dự án
chat hiện không có đường upload ẩn danh: mọi upload đi qua
`/workspaces/{workspace_id}/uploads` và yêu cầu đăng nhập. Nếu sau này có một đường cho
người lạ chưa đăng nhập (ví dụ một form công khai nhận tệp) thì **không cấp presigned PUT**, mà nhận multipart rồi backend ghi object bằng
`ObjectStorage.put_object`. Lý do: presigned PUT ký bằng `generate_presigned_url` chỉ
ràng buộc bucket, key và content type, **không ràng buộc được kích thước** (chỉ presigned
POST mới có `content-length-range`), nên một endpoint ẩn danh cấp URL là một endpoint cho
cả internet ghi tuỳ ý vào bucket: xin URL, PUT một file khổng lồ, không bao giờ gọi
complete, và không có row `stored_files` nào để lần ra. Rate limit theo IP không cứu
được vì chi phí của kẻ tấn công là một request còn chi phí của mình là dung lượng.

Đổi lại, đường ẩn danh phải: đọc theo luồng và chặn ngay khi vượt trần *trong lúc*
truyền; kiểm magic bytes và bắt phần mở rộng khớp nội dung thật; dựng key từ ID tin cậy
dưới `private/`; ghi `stored_files` cùng transaction với quan hệ nghiệp vụ và xoá object
khi transaction hỏng; để `uploaded_by` null vì không có actor. Chiều tải về vẫn theo mục
17.5: endpoint đã authorize trả presigned GET ngắn hạn, trả **trong body** chứ không
redirect, vì client gọi API kèm cookie phiên và redirect sẽ đẩy cookie đó sang object
storage.

External storage call không được nằm trong DB transaction lâu. Do PostgreSQL và S3 không
có distributed transaction, service phải có cleanup rõ ràng:

- File do agent sinh (`put_generated`) ghi object trước, row sau: DB fail thì rollback rồi best-effort xóa object (`discard`).
- Xóa object fail sau khi DB commit/soft-delete: log có cấu trúc và để retry/cleanup job
  xử lý; không phục hồi relation cũ một cách mơ hồ.
- Thay file: lock/read relation hiện tại khi concurrency có thể làm mất update.
- API complete nên có hành vi conflict/not-found rõ; chỉ thêm idempotency khi use case
  hoặc retry contract thực sự yêu cầu.

### 17.7. Browser CORS và cấu hình

CORS của FastAPI không áp dụng cho request từ browser tới S3 endpoint. Bucket phải
allowlist frontend origin cho các method/header thực dùng (`PUT`, `GET`, `HEAD`,
`Content-Type`) và expose `ETag` nếu frontend cần. Khi đổi bucket/origin phải cập nhật
bucket CORS tương ứng.

Các setting chuẩn hiện tại:

| Setting | Vai trò |
|---|---|
| `STORAGE_ENDPOINT_URL` | Endpoint backend dùng để gọi S3. |
| `STORAGE_BROWSER_ENDPOINT_URL` | Endpoint được nhúng vào presigned URL và browser truy cập được. |
| `STORAGE_REGION` | S3 signing region. |
| `STORAGE_ACCESS_KEY_ID` / `STORAGE_SECRET_ACCESS_KEY` | Credential chỉ có ở backend. |
| `STORAGE_BUCKET` | Bucket mặc định. |
| `STORAGE_PRESIGN_TTL_SECONDS` | Thời hạn URL ký, hiện giới hạn 60–3600 giây. |
| `STORAGE_ADDRESSING_STYLE` | `path` hoặc `virtual` theo provider. |

Local RustFS phải dùng API endpoint cổng `9000`; cổng `9001` chỉ là console. Bucket và
CORS local được cấu hình bằng `uv run storage setup` (`app/tools/storage.py`).

### 17.8. Khi thêm một loại file mới

Trước khi code, dev/agent phải trả lời bằng code/schema cụ thể:

1. Aggregate nào sở hữu file và relation tới `stored_files` nằm ở đâu?
2. File public hay private, ai được upload/download/delete?
3. Giới hạn size, MIME allowlist, signature và scan policy là gì?
4. Final key nào (`modules/files/policy.py`) biểu diễn đúng tenant/resource?
5. Thay thế một file hay đính kèm nhiều file; soft-delete/cleanup ra sao?
6. API dùng create + complete nào, response có cần public URL hay presigned GET?

Test tối thiểu phải bao phủ:

- happy path create -> PUT giả lập -> complete;
- unauthorized/cross-tenant resource;
- object thiếu, sai size, sai MIME/signature và vượt giới hạn;
- DB failure sau storage copy và storage cleanup failure;
- public projection bỏ qua private/deleted file;
- object key đúng tenant/resource và không chứa filename người dùng.

Unit/API tests phải fake `ObjectStorage`; không gọi RustFS thật. Integration test chỉ dùng
storage test environment khi suite đó khai báo rõ.

## 18. Redis, Runner và tác vụ nền

> **Scope:** Mô hình thực thi tác vụ nền của dự án: `Runner` asyncio trong process backend cho lượt agent, `background.spawn` cho việc ngắn sau commit, vai trò của Redis, nguyên tắc payload tinh gọn, tính lũy đẳng (idempotency) và thời điểm bắt đầu việc nền sau commit.
>
> **Keywords:** `Runner`, `asyncio`, `Redis`, `live view`, `background tasks`, `job payload`, `idempotency`, `after-commit`

### Mô hình thực thi

Repository không có Celery, worker riêng hay message broker. Việc chạy ngoài vòng đời của một request gồm:

- **Lượt trả lời của agent.** Chạy trong asyncio task do `Runner` (`app/modules/ai/runtime/runner.py`) sở hữu, tách khỏi HTTP request: client đóng trình duyệt thì lượt vẫn chạy và được lưu, client kết nối lại bằng `connect`. Runner giới hạn số lượt chạy đồng thời và hàng chờ (`max_concurrent_turns`, `max_queued_turns`; đầy thì trả 503 `server_busy` kèm `Retry-After`), đặt trần thời gian cho mỗi lượt (`turn_timeout_seconds`) và chờ lượt đang chạy khi shutdown (`shutdown_grace_seconds`).
- **Việc ngắn sau commit.** `app/infrastructure/background.py` (`spawn`, `drain`) cho việc như đặt tên chat (`conversations/titles.py`); lifespan gọi `drain` khi shutdown. Thư xác minh/lời mời dùng `BackgroundTasks` của FastAPI. Chỉ dùng cho việc ngắn; lượt agent có Runner riêng.
- **Việc có trạng thái trong database.** Copy chat chia sẻ (`shares/copies.py`) ghi job vào `conversation_copy_jobs`, chạy trong request dưới lease và tiếp tục được bằng cùng `client_request_id`.
- **Lệnh bảo trì.** CLI trong `app/tools` (ví dụ `uv run storage cleanup` dọn file chưa đính kèm và copy bị bỏ dở), do scheduler hoặc người vận hành gọi, không nằm trong request path.

Đưa hàng đợi hoặc worker ngoài process (Celery hay tương tự) vào dự án cần một quyết định kiến trúc mới được ghi lại trước khi viết code; không tự thêm dependency hay service chạy nền.

### Khi nào chạy ngoài request

Dùng cho tác vụ dài, hoặc tác vụ có thể lỗi riêng và không được kéo request theo:

- Lượt agent (gọi model, tool, ghi checkpoint).
- Chuyển tài liệu Word sang PDF qua Gotenberg (`infrastructure/documents.py`, gọi từ `files/rendering.py` khi chuẩn bị đầu vào của lượt).
- Xử lý file: chuẩn bị file đính kèm cho model, tạo file do agent sinh (`files/generation.py`), copy byte của chat được chia sẻ.
- Export hội thoại (`conversations/export.py`, stream từng chat trong transaction ngắn riêng).
- Đặt tên chat, gửi email, dọn file bỏ dở.
- Quét virus (khi được thêm vào).

Không để tác vụ dài phụ thuộc vào vòng đời của HTTP request: request chỉ là một subscriber của việc đang chạy. Endpoint bắt đầu việc nền mà không stream kết quả trả 202 cùng resource/job ID.

### Payload của việc chạy nền

Dữ liệu đưa vào việc chạy nền phải nhỏ:

- Resource ID.
- Tenant (`workspace_id`/`organization_id`) từ context đã resolve.
- Actor hoặc system context cần thiết.
- Idempotency key/correlation ID (ví dụ `client_request_id`).

Không nhét file binary hoặc toàn bộ object lớn vào Redis hay vào tham số của task nền; truyền ID rồi đọc lại từ database hoặc storage. Dữ liệu đặt vào Redis phải có giới hạn kích thước và TTL (ví dụ live view cắt số event và hết hạn sau khi lượt kết thúc).

### Quy tắc cho việc chạy nền

- Tự mở/đóng database session theo lifecycle riêng (qua `SessionFactory`), không dùng lại session của request đã kết thúc.
- Query lại resource từ database; không tin trạng thái chụp lúc bắt đầu.
- Enforce tenant scope và kiểm lại quyền khi quyền có thể đổi giữa chừng (ví dụ grant bị thu hồi giữa lượt thì tool call bị từ chối).
- Có giới hạn tài nguyên: concurrency, hàng chờ hữu hạn, timeout/trần thời gian, lease.
- Có idempotency: gọi lại cùng `client_request_id` tiếp tục cùng job, constraint ở database chặn bản ghi trùng.
- Retry hữu hạn và phân biệt lỗi retryable với lỗi permanent (ví dụ chuỗi model dự phòng, `ConversionUnavailable` của Gotenberg để nơi gọi quyết định).
- Persist trạng thái cuối (`completed`, `failed`, `cancelled`, `requires_action`) vào PostgreSQL. Event kết thúc chỉ được phát sau khi transaction ghi kết quả đã commit. Database lỗi lúc đó thì ghi lại vài lần (`SAVE_RETRY_SECONDS`), và chỉ ghi lên lượt chưa có kết quả: lần trước có thể đã commit mà không ai báo về.
- Việc chạy trong process không sống sót qua restart: mọi trạng thái "đang chạy" trong database phải có đường phục hồi (ví dụ lượt `running` không còn owner trong Redis bị coi là orphan và `stop` giải phóng nó).
- Lỗi không được mất im lặng: `background.spawn` ghi log `background.task_failed`; Redis lỗi chỉ làm giảm live view, lượt vẫn chạy.
- Không log nội dung nhạy cảm của chat hoặc file nếu không cần.
- Không gọi router; gọi service/handler dùng chung phù hợp.

### Transaction và bắt đầu việc nền

Không bắt đầu việc nền trước khi database transaction tạo resource đã commit, trừ khi dùng outbox pattern. Thư và việc đặt tên chat chỉ chạy sau khi use case đã commit.

Nếu việc nền có thể bị kích hoạt hai lần (client gọi lại, retry), handler phải chịu được lặp.

### Redis

Không dùng Redis làm source of truth cho dữ liệu nghiệp vụ: PostgreSQL giữ kết quả, Redis không giữ lịch sử.

Redis trong dự án này dùng cho:

- Live view của lượt đang chạy (`app/modules/ai/runtime/live.py`): stream event bị cắt độ dài, bundle tại điểm an toàn kèm watermark, và key owner có heartbeat. Key hết hạn ngắn sau khi kết quả đã vào PostgreSQL.
- Stop signal: pub/sub để mọi process nhận yêu cầu dừng và process sở hữu lượt hủy task.
- Rate limit: bộ đếm cửa sổ cố định theo IP hoặc user (`infrastructure/http/rate_limit.py`), tự rơi về đếm trong bộ nhớ từng process khi Redis không trả lời.
- Cache, temporary state hoặc distributed lock khi được thiết kế rõ.

Mọi lệnh Redis trên đường đi của một lượt hay một request phải có giới hạn thời gian (`LIVE_WRITE_SECONDS`, `LIVE_VIEW_SECONDS`, `REDIS_SECONDS`) và có đường dự phòng; Redis chết hoặc không trả lời không được giữ lượt, request hay shutdown. `tests/api/agent/test_redis_failures.py` canh điều này.

Mọi cache key tenant-aware phải chứa organization_id/workspace_id. Key của live view dùng ID lượt; quyền đọc vẫn phải được kiểm qua PostgreSQL/service trước khi đọc Redis.

## 19. Email và external integrations

> **Scope:** Giao tiếp với dịch vụ bên ngoài thông qua abstraction chung, thiết lập timeout, retry hữu hạn và tách biệt khỏi transaction database.
>
> **Keywords:** `external integration`, `email`, `timeout`, `retry`, `circuit breaker`, `domain exception`

Module nghiệp vụ gọi abstraction chung, không phụ thuộc trực tiếp provider SDK.

Quy tắc:

- Timeout rõ ràng.
- Retry hữu hạn.
- Idempotency cho operation có side effect.
- Không giữ DB transaction trong lúc chờ network lâu.
- Log provider request ID, không log secret/body nhạy cảm.
- Circuit breaker chỉ thêm khi có nhu cầu và library/convention rõ.
- External failure phải map thành domain/integration error có kiểm soát.

Client của dịch vụ ngoài đặt trong `app/infrastructure`, mỗi dịch vụ một file hoặc package; chỉ agent dùng thì đặt trong `ai` (mục 15). Không tạo thêm thư mục integrations song song.

## 20. Logging và observability

> **Scope:** Chuẩn mực structured JSON logging, lan truyền context request_id, kiểm soát cardinality của metric/tracing và chống rò rỉ dữ liệu nhạy cảm.
>
> **Keywords:** `structured logging`, `request_id`, `correlation_id`, `PII`, `observability`, `metrics cardinality`

Log phải structured và có context phù hợp:

- request_id/correlation_id.
- organization_id.
- user_id/actor_id.
- module/use_case.
- resource_id khi an toàn.
- job_id cho background task.

Không log:

- Password.
- Token/cookie.
- Authorization header.
- Database DSN có password.
- RustFS secret/access key.
- Nội dung chat, nội dung file người dùng và PII nếu không cần.

Mỗi request phải có request ID. Error response nên trả request_id để support tra cứu.

Không dùng print trong runtime code. Dùng logger được cấu hình chung.

Metric/tracing phải có cardinality hợp lý. Không dùng user_id, email hoặc resource ID làm metric label có cardinality cao.

## 21. Cấu hình và secrets

> **Scope:** Quản lý cấu hình tập trung qua pydantic-settings, nguyên tắc bảo mật file .env/.env.example và kiểm soát production secrets.
>
> **Keywords:** `settings.py`, `pydantic-settings`, `.env`, `.env.example`, `secrets management`, `CORS`

- Settings chỉ được đọc tập trung ở config/settings.py.
- Dependency/module nhận settings qua injection hoặc accessor được chốt.
- .env dùng local dev, không commit.
- .env.example liệt kê biến cần thiết với giá trị giả.
- Production secret đến từ secret manager/environment của deployment.
- Không đặt default không an toàn cho JWT secret, database password hoặc S3 secret.
- CORS origins phải allowlist.
- DEBUG mặc định false ngoài local.
- Docs/OpenAPI exposure ở production theo policy.

RustFS/S3 config hiện tại:

~~~text
STORAGE_ENDPOINT_URL
STORAGE_BROWSER_ENDPOINT_URL
STORAGE_REGION
STORAGE_ACCESS_KEY_ID
STORAGE_SECRET_ACCESS_KEY
STORAGE_BUCKET
STORAGE_PRESIGN_TTL_SECONDS
STORAGE_ADDRESSING_STYLE
~~~

Đây là tên đang được `config/settings.py` sử dụng; không tạo biến `S3_*` song song.
Credential chỉ tồn tại ở backend. Browser chỉ nhận presigned URL ngắn hạn và không được
nhận access key/secret key.

## 22. Security

> **Scope:** Tổng hợp các nguyên tắc phòng thủ bảo mật đa tầng: kiểm tra biên, parameterized SQL, chống SSRF, quét mã độc file và audit.
>
> **Keywords:** `security`, `parameterized SQL`, `SSRF`, `file validation`, `audit logging`, `admin guards`

- Validate mọi input ở boundary.
- Authorize mọi write và sensitive read.
- Tenant scope mọi query.
- Dùng parameterized SQLAlchemy statements; không nối raw SQL từ input.
- Allowlist sort/filter field.
- Không trả stack trace nội bộ.
- Không commit secrets.
- Không tự viết crypto.
- File upload phải validate và scan theo risk.
- Webhook phải verify signature và chống replay.
- URL do người dùng cung cấp phải có SSRF protection trước server-side fetch.
- Export/report phải tenant-scoped.
- Audit action nhạy cảm theo policy.
- Destructive admin tool phải có guard.

Nếu thay đổi auth, authorization, organization context, file access hoặc data export, bắt buộc cập nhật security contract/isolation tests.

## 23. Naming và coding conventions

> **Scope:** Quy ước đặt tên theo chuẩn PEP 8, phân định việc dùng class cho repository/service vs pure function và kỷ luật type annotations.
>
> **Keywords:** `snake_case`, `PascalCase`, `AsyncSession`, `typing`, `Protocol`, `Ruff imports`

### Python naming

- Module/file/function/variable: snake_case.
- Class/Pydantic model: PascalCase.
- Constant: UPPER_SNAKE_CASE.
- Boolean: is_, has_, can_, should_.
- Private attribute/helper: tiền tố underscore khi phù hợp.

### Async

- I/O function dùng async.
- Không đánh dấu async cho pure computation.
- Không gọi blocking network/file SDK trực tiếp trên event loop.
- Không tạo task fire-and-forget trong request nếu lifecycle không được quản lý; dùng `app/infrastructure/background.py` (`spawn` giữ tham chiếu, ghi log lỗi và được `drain` khi shutdown).

### Quy ước class và function

Repository bắt buộc dùng class:

- Mỗi repository nhận `AsyncSession` qua constructor và giữ dưới dạng dependency
  private, ví dụ `self._session`.
- Method repository không nhận lại `session` ở từng lời gọi.
- Repository không dùng module-level async function để thực thi query.
- Không tạo repository không state dưới dạng namespace chứa `@staticmethod`.

~~~python
class UserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(self, *, user_id: UUID):
        ...
~~~

Service/application service ưu tiên class khi có một trong các đặc điểm:

- Có dependency như repository, mailer, storage, Runner hoặc settings.
- Điều phối nhiều query/repository/integration.
- Sở hữu transaction boundary.
- Chứa nhiều use case liên quan trong cùng domain.

Dependency ổn định của service được truyền qua constructor. Router có thể tạo service
theo request từ dependency đã resolve; method service không nhận lại `session` nếu
service đã sở hữu session/repository. Dependency chỉ tồn tại cho một use case, chẳng
hạn mailer tùy chọn cho resend, có thể truyền vào method tương ứng.

~~~python
class UserService:
    def __init__(
        self,
        session: AsyncSession,
        user_repository: UserRepository | None = None,
    ) -> None:
        self._session = session
        self._users = user_repository or UserRepository(session)

    async def create(self, *, payload: UserCreate):
        ...
~~~

Pure domain logic, policy, mapper, validator hoặc utility không giữ state dùng function:

~~~python
def can_cancel_order(order: Order) -> bool:
    return order.status in {OrderStatus.PENDING, OrderStatus.CONFIRMED}
~~~

Không ép pure function thành class, không tạo class chỉ để gom static methods, và không
dùng class khi không có state/dependency/lifecycle cần quản lý.

### Imports

Thứ tự:

1. Standard library.
2. Third-party.
3. app imports.
4. Local module imports.

Ruff chịu trách nhiệm kiểm tra/sắp xếp import.

Không sửa lỗi E402 bằng cách bỏ qua rule nếu nguyên nhân là import đặt sai vị trí. Import phải ở đầu module, trừ trường hợp có lý do kỹ thuật rõ và noqa hẹp kèm giải thích.

### Typing

- Type public function/method.
- Không dùng Any để né thiết kế type.
- Dùng UUID, datetime, Decimal thay vì string/float chung chung khi domain yêu cầu.
- Dùng Protocol khi cần abstraction/injection mà không muốn coupling concrete.
- Không tạo generic abstraction quá sớm.
- Không dùng broad type: ignore. Nếu bất khả kháng, scope hẹp và ghi lý do.

### Function design

- Function có một mục đích rõ.
- Ưu tiên keyword-only arguments cho service/repository method có nhiều tham số.
- Không truyền dictionary không type xuyên nhiều layer nếu schema/dataclass rõ hơn.
- Không dùng boolean flag làm function thực hiện nhiều use case khác nhau.
- Comment giải thích vì sao, không lặp lại code.

## 24. Quy trình bắt buộc trước khi viết code

> **Scope:** Quy trình 8 bước bắt buộc cho mọi developer và AI agent trước khi viết mã nguồn mới hoặc chỉnh sửa chức năng.
>
> **Keywords:** `workflow`, `8 steps`, `survey codebase`, `reuse check`, `schema check`, `verification`

### Bước 1: Đọc repository

~~~bash
pwd
rg --files -g "AGENTS.md" -g "!**/.venv/**"
rg --files backend/src backend/tests | sed -n "1,260p"
~~~

Đọc:

- AGENTS.md áp dụng.
- backend/pyproject.toml.
- README.md và tài liệu liên quan trong `docs/chat_development`.
- Module tương tự gần nhất.
- config/settings.py.
- infrastructure/database/session.py, infrastructure/http.
- common.
- tach.toml, importlinter.toml.
- generated table liên quan.
- tests/conftest.py, tests/fixtures/ và test module tương tự gần nhất.

Không phỏng đoán package, import path, session pattern, error contract hoặc scripts.

### Bước 2: Xác định ownership

Trước khi tạo module/file, trả lời:

- Use case thuộc domain nào?
- Aggregate root là gì?
- Các bảng có cùng lifecycle không?
- Module nền tảng nào đã cung cấp identity/organization/permission?
- Có thật sự cần module mới không?
- Code này là domain-specific hay shared?

### Bước 3: Tìm code có sẵn

Thực hiện reuse-first search ở mục 14. Tìm cả tên, từ đồng nghĩa, behavior, table và endpoint.

### Bước 4: Kiểm tra schema/database

~~~bash
rg -n "<table_name>|<column_name>" backend/src/app/infrastructure/database/generated_tables.py
rg -n "<table_name>|<column_name>" backend
~~~

Xác nhận:

- Table/column tồn tại.
- organization_id và constraints.
- Foreign key.
- Index/unique behavior.
- Generated file không phải nơi cần sửa.

### Bước 5: Kiểm tra API contract

Tìm schema/router/frontend consumer trước khi thay đổi:

~~~bash
rg -n "<endpoint>|<SchemaName>|<field_name>" backend/src backend/tests frontend/src
~~~

### Bước 6: Lập kế hoạch

Với thay đổi không nhỏ, xác định:

- Module và files sẽ sửa.
- Reuse component/helper nào.
- Database/schema change hay không.
- organization isolation và permission policy.
- Transaction boundary.
- API/OpenAPI impact.
- Tests cần thêm/chạy.
- Background/storage side effects.

### Bước 7: Implement nhỏ nhất đúng kiến trúc

Không refactor ngoài phạm vi. Không tạo abstraction chưa có consumer rõ.

### Bước 8: Verify

Chạy `scripts/gate.sh` sau mỗi thay đổi có nghĩa, `scripts/gate.sh full` trước khi báo xong (mục 32).

## 25. Testing — cấu trúc hiện tại

> **Scope:** Cấu trúc phân cấp kiểm thử thực tế (api, architecture, contract, integration, security, unit), quản lý fixture tập trung và quy tắc test tenant isolation.
>
> **Keywords:** `tests structure`, `fixtures`, `api tests`, `integration tests`, `security tests`, `pytest`

Tests được phân loại theo cấp độ và domain:

~~~text
tests/
├── conftest.py
├── fixtures/          # ai, auth, client, database, mail, storage
├── support/           # chat, postgres
├── api/               # theo module, cộng agent/ và tools/
├── architecture/      # sở hữu bảng, cấu hình ranh giới
├── contract/          # gọi thử mọi API: quên đăng nhập, dữ liệu người khác, dữ liệu lạ
├── integration/       # migration, file generated, lệnh CLI, trigger
├── security/          # cách ly workspace và tổ chức, chat riêng tư, quyền quản trị tổ chức
└── unit/
~~~

Chỉ tạo thêm nhánh như `integration/database/`, `integration/repositories/` hoặc
`integration/storage/` khi có test thật sự thuộc loại đó. Không tạo thư mục/file rỗng
chỉ để đủ cây mẫu.

Quy tắc:

- Module mới phải có test tại nhánh phù hợp, ví dụ
  `tests/api/folders/test_folders.py`.
- Đặt test theo loại hành vi, không theo layer implementation một cách máy móc.
- `tests/conftest.py` chỉ đăng ký shared pytest plugins; không tích lũy fixture và
  factory trực tiếp tại đây.
- Tái sử dụng fixture trong `tests/fixtures/`.
- Không copy fixture database/auth cho từng file.
- Không gọi production database/RustFS/Redis thật trong tests.
- Test phải deterministic và độc lập thứ tự chạy: cả bộ chạy song song, mỗi process một database. Test chập chờn là lỗi, phải tìm nguyên nhân.
- Test tenant isolation là bắt buộc cho module có organization_id.

### Phân loại test

Mỗi test phải được đặt theo một cấp độ rõ:

- Unit: pure function, policy, mapper, schema validation, service với dependency fake.
- Integration: repository với PostgreSQL test database, transaction, constraints, RustFS/Redis adapter khi có environment test.
- API: FastAPI route qua HTTPX, dependency wiring, auth, status code và response schema.
- Security: tenant isolation, permissions, auth cookie/token.
- Contract: `test_every_operation.py` tự chạy với mọi API trong OpenAPI, trừ `/auth/`. Route công khai mới phải thêm vào `ANYONE`
  (ví dụ `"GET /api/v1/shares/{token}"`), nếu không test đỏ.
- Architecture: đọc bảng của module khác phải thêm vào `BORROWED` của `test_data_ownership.py`; ghi thì không bao giờ được.

Nếu pytest markers đã được đăng ký trong pyproject.toml, dùng marker phù hợp. Không thêm marker chưa khai báo chỉ để tạo warning.

### Test service

Test:

- Happy path.
- Permission denied.
- Business conflict.
- Not found.
- Invalid state transition.
- Transaction rollback khi một bước thất bại.
- Side effect chỉ xảy ra đúng thời điểm.

### Test repository

Test với PostgreSQL thật/test container hoặc test database tương thích:

- Query/filter/sort.
- organization_id isolation.
- Unique/foreign/check constraint.
- Pagination.
- Lock/concurrency khi liên quan.
- Update/delete không chạm tenant khác.

Không dùng SQLite thay PostgreSQL cho test hành vi phụ thuộc Postgres nếu semantics có thể khác.

### Test API

Test:

- Request validation.
- Authentication.
- Organization resolution.
- Authorization.
- Status code.
- Response model.
- Error contract.
- OpenAPI endpoint nếu contract thay đổi.

### Mocking

- Mock tại external boundary: email, S3/RustFS, AI, external HTTP.
- Không mock repository trong repository integration test.
- Không mock chính function đang test.
- Ưu tiên fake có type/protocol rõ cho unit test.
- Assert behavior quan trọng, không assert implementation detail quá chặt.

### Regression

Mỗi bug fix nên có regression test tái hiện lỗi trước khi sửa ở cấp thấp nhất đáng tin cậy.

## 26. Testing — ownership và mở rộng cấu trúc

> **Scope:** Phân định quyền sở hữu của từng file fixture nền tảng và nguyên tắc mở rộng thư mục kiểm thử mà không phá vỡ test discovery.
>
> **Keywords:** `fixtures/database.py`, `fixtures/auth.py`, `fixtures/client.py`, `fixtures/ai.py`, `test ownership`, `test expansion`

- `tests/fixtures/database.py` sở hữu PostgreSQL test lifecycle và database reset.
- `tests/fixtures/auth.py` sở hữu fixture user, organization, member, role và helper đăng nhập.
- `tests/fixtures/client.py` sở hữu HTTPX client gắn với app (chạy lifespan, nên Runner có thật), trên database đã dọn sạch, và Redis giả (`fakeredis`).
- `tests/fixtures/ai.py` sở hữu model chat giả (`scripted_model`); `storage.py` sở hữu `ObjectStorage` giả; `mail.py` sở hữu hộp thư giả.
- `tests/api/<domain>/` kiểm tra REST contract qua HTTPX.
- `tests/integration/` kiểm tra database, repository, storage hoặc
  operational tool với dependency thật dành cho test.
- `tests/security/` chứa regression suite xuyên module cho authentication,
  authorization, tenant isolation và security contract.
- `tests/unit/common/` hoặc `tests/unit/modules/<domain>/` chỉ được tạo khi có pure
  unit tests tương ứng.

Khi di chuyển hoặc tách test, phải giữ test discovery ổn định, cập nhật import về
`tests.fixtures`, và chạy toàn bộ suite để bảo đảm không thay đổi behavior.

## 27. Test data và factories

> **Scope:** Tiêu chuẩn khởi tạo dữ liệu mẫu, thiết lập tenant A và B cho kiểm thử cô lập, quy tắc dọn dẹp schema và cấm dùng dữ liệu thật.
>
> **Keywords:** `test data`, `factories`, `multi-tenant testing`, `database cleanup`, `deterministic test`

- Dữ liệu test phải có organization A và B khi kiểm tra tenant-aware code.
- Factory phải tạo ID/timestamp có kiểm soát.
- Không phụ thuộc dữ liệu seed từ môi trường developer.
- Test cleanup bằng transaction rollback/schema reset convention hiện có.
- Không truncate/drop database không được xác nhận là test database.
- Password/token fixture không dùng production secret.
- File fixture nhỏ và không chứa PII thật.

## 28. Kiểm thử tác vụ nền và Runner

> **Scope:** Phương pháp kiểm thử việc chạy nền trong process: lượt agent qua `Runner` với model và Redis giả, stop/pause/resume, kết nối lại, thời điểm bắt đầu việc nền sau commit, tính lũy đẳng, giới hạn tài nguyên và xử lý lỗi.
>
> **Keywords:** `Runner tests`, `scripted_model`, `fakeredis`, `idempotency test`, `background.drain`, `server_busy`

Khi thêm hoặc đổi việc chạy nền (Runner, `background.spawn`, job có trạng thái trong database):

- Test qua API bằng fixture có sẵn: `client` (HTTPX gắn với app, chạy lifespan nên Runner thật được dựng), `scripted_model` (`tests/fixtures/ai.py`) thay model thật, `make_redis`/`redis_server` (`tests/fixtures/client.py`, `fakeredis`) thay Redis thật, `storage` (`tests/fixtures/storage.py`) thay RustFS. Không gọi model, Redis hay storage thật.
- Với việc kéo dài, dùng `word_delay` của `scripted_model` để giữ lượt đang chạy rồi mới stop, kết nối lại hoặc đổi trạng thái giữa chừng, như `tests/api/conversations/test_stop.py`.
- Test kết quả cuối được lưu đúng: trạng thái `completed`, `failed`, `cancelled` hoặc `requires_action`, nội dung một phần khi bị dừng, và event kết thúc chỉ đến sau khi kết quả đã vào database.
- Test dừng và phục hồi: stop giữ nội dung một phần, stop sau khi lượt đã xong không đổi gì, stop giải phóng lượt orphan sau restart (`test_stop.py`); pause hỏi người dùng rồi resume từ checkpoint đã lưu (`test_pause_resume.py`).
- Test live view và kết nối lại: nối giữa lượt không lặp event, Redis mất dữ liệu thì chỉ còn snapshot đã lưu, stop đến được process đang chạy lượt (`tests/api/conversations/test_connect.py`, `tests/unit/test_live.py`).
- Test giới hạn tài nguyên: Runner đầy trả 503 `server_busy` kèm `Retry-After` và không lưu gì để câu hỏi gửi lại được; lượt vượt trần thời gian thất bại và trả lại slot; rate limit đếm trong Redis (`tests/api/agent/test_operations.py`, `test_model_fallback.py`).
- Test retryable/permanent error: model lỗi thì chuyển sang model dự phòng, mọi model lỗi thì lượt `failed`, lỗi của việc nền được log chứ không mất.
- Test việc sau commit: dùng `background.drain()` để chờ việc nền xong trước khi assert, như `tests/api/conversations/test_titles.py`; test việc chạy sau commit và không chạy khi use case thất bại.
- Test duplicate request/idempotency cho job có trạng thái (copy chat: cùng `client_request_id` tiếp tục cùng job; copy chưa xong thì ẩn và bị dọn, xem `tests/api/shares/test_shares.py`).
- Test tenant isolation và quyền: việc chạy nền không xử lý nhầm workspace, quyền bị thu hồi giữa chừng thì tool call bị từ chối (`tests/api/agent/test_tool_permissions.py`).
- Mock AI/email/S3 ở external boundary; không mock Runner hay chính hàm đang test.
- Test chạy trên Runner, Redis và storage giả không thay được kiểm tra với Redis hoặc RustFS thật. Test dùng dependency thật chỉ thêm khi môi trường test đã khai báo rõ (mục 25).

## 29. Database migration rules

> **Scope:** Quy trình viết và áp dụng migration SQL thuần bằng dbmate, diễn tập trên database dùng một lần, đánh giá nguy cơ DDL lock, chiến lược backfill dữ liệu lớn và tái sinh file generated.
>
> **Keywords:** `dbmate`, `dry run`, `SQL thuần`, `schema_migrations`, `DDL locks`, `backfill`, `roll-forward`

### Công cụ và phân vai

Không dùng Alembic, không dùng ORM autogenerate. Mỗi công cụ có đúng một việc,
không chồng lấn:

| Công cụ | Việc | Không được dùng để |
|---|---|---|
| dbmate | Tạo file migration, apply, rollback, theo dõi version | Sinh `db/schema/schema.sql` |
| `uv run db export --clean` | Sinh `db/schema/schema.sql` | Apply migration |
| `uv run db generate` | Sinh `src/app/infrastructure/database/generated_tables.py` | Apply migration |

dbmate ghi version đã chạy vào bảng `schema_migrations`. Thư mục migration là
`db/migrations` — đúng mặc định của dbmate nên không cần `--migrations-dir`.

**Không dùng linter schema ngoài.** Atlas đã được thử trên repo này rồi bỏ. Schema
cố ý dùng cột `GENERATED`, `ltree`, trigger và partial index nhiều cột, và đó đúng
là vùng mù của nó:

- Migration xoá rồi tạo lại một cột sinh để đổi biểu thức — cách duy nhất
  PostgreSQL cho phép — làm Atlas hard-error ngay khi dựng diff
  (`changing the generation expression for a column "level" is not supported`),
  nên `-- atlas:nolint` cũng không tới lượt chạy.
- Nó đọc `UNIQUE (organization_id, LOWER(code)) WHERE code IS NOT NULL` thành
  unique một cột `organization_id` rồi cảnh báo trùng lặp không có thật.

Một cổng kiểm tra mà lần nào cũng phải bỏ qua thì dạy người ta quen bỏ qua. Vai
trò "soi DDL nguy hiểm trước khi chạy" chuyển sang bước diễn tập ở dưới, chạy trên
PostgreSQL thật nên không có mô hình nội bộ nào để hiểu sai.

### Sáu điều dễ sai, đã kiểm chứng trên repo này

1. **dbmate không đọc được `DATABASE_URL` của backend.** Biến đó là
   `postgresql+psycopg://...` cho SQLAlchemy, còn dbmate báo
   `unsupported driver: postgresql+psycopg`. dbmate cần URL libpq
   (`postgres://user:pass@host:port/db?sslmode=...`), nên phải có một biến riêng
   như `DBMATE_DATABASE_URL` bên cạnh `DATABASE_URL`. Thêm nữa, `--env-file` của
   dbmate mặc định là `.env` trong thư mục đang đứng, mà lệnh dbmate chạy từ gốc
   repository nên nó không tự đọc `backend/.env`. Phải chỉ rõ:
   `dbmate --env-file backend/.env -e DBMATE_DATABASE_URL ...`, hoặc truyền
   thẳng `--url`.

2. **Luôn truyền `--no-dump-schema`.** Mặc định `dbmate up` và `dbmate rollback`
   tự ghi schema file, và bản dump của dbmate chứa meta-command của psql
   (`\restrict`, `\unrestrict`) cùng phần `INSERT INTO schema_migrations`. Test
   fixture nạp `db/schema/schema.sql` bằng psycopg, mà psycopg gặp `\restrict`
   là `SyntaxError`. `db/schema/schema.sql` chỉ được sinh bằng
   `uv run db export --clean`.

3. **File migration không tự mở transaction.** dbmate đã bọc mỗi migration
   trong một transaction, nên không viết `BEGIN;`/`COMMIT;` trong file. Câu lệnh
   không chạy được trong transaction (ví dụ `CREATE INDEX CONCURRENTLY`) thì khai
   báo `-- migrate:up transaction:false` và tự chịu trách nhiệm về tính nguyên tố.

4. **Ràng buộc cũ chặn chính bước backfill của mình.** Schema có nhiều CHECK và
   unique index nhiều cột, và chúng có thể chặn cả những bước trung gian hợp lệ.
   Hai dạng hay gặp (minh họa chung, không phải migration của repo này):

   - Một CHECK buộc hai cột đi cùng nhau (ví dụ `folder_id` chỉ hợp lệ khi đi kèm
     `workspace_id` khớp) sẽ chặn đúng câu `UPDATE` điền cột còn thiếu cho các dòng cũ.
   - Một unique index coi `NULL` là bằng nhau (`NULLS NOT DISTINCT`) sẽ chặn câu
     `INSERT` một dòng mới trùng với dòng có sẵn ngay lúc chèn.

   Phải **gỡ ràng buộc trước khi backfill** rồi dựng lại y nguyên ở cuối bước;
   đừng gộp `DROP CONSTRAINT` vào câu `ALTER TABLE` cuối cùng. Lỗi loại này chỉ
   lộ khi có dữ liệu, nên nó là lý do tồn tại của bước diễn tập.

5. **`dbmate new` đóng dấu thời gian theo UTC, và nó có thể nhỏ hơn migration
   đã có.** Máy phát triển ở UTC+7, nên lúc 16:36 giờ máy `dbmate new` sinh
   `20261102093605`. Những migration đặt tay trong repo này lại dùng giờ địa
   phương làm số tròn (`20261102100000`), nên file mới sắp xếp **trước** file cũ
   — vi phạm đúng quy tắc thứ tự ở phần dưới, và dbmate không cảnh báo. Sau
   `dbmate new`, luôn so tên file mới với `ls db/migrations | tail -2` và đổi tên
   nếu cần; chỉ đổi được khi file **chưa** chạy ở đâu.

6. **Không sinh `schema.sql` từ database dev đã dùng lâu.** PostgreSQL lưu biểu
   thức `CHECK` đã parse từ lúc tạo ràng buộc và **không** viết lại khi nâng cấp
   máy chủ, nên database dev dựng từ thời PG cũ dump ra khác database dựng mới
   trên PG hiện tại — khác ở cặp ngoặc trong, ví dụ
   `CHECK (((a >= 3) AND (a <= 63) AND …))` so với
   `CHECK ((((a >= 3) AND (a <= 63)) AND …))`. `tests/integration/test_migrations.py`
   dựng database sạch rồi so với `db/schema/schema.sql`, nên export từ dev làm CI
   đỏ ở một chỗ không liên quan gì tới thay đổi của mình (gặp thật 2026-10-26).
   Luôn sinh lại từ database sạch:

   ~~~bash
   psql "$ADMIN_URL" -c "DROP DATABASE IF EXISTS chat_schema_check" \
                     -c "CREATE DATABASE chat_schema_check OWNER <user>"
   dbmate --url "postgres://…/chat_schema_check?sslmode=disable" \
          --migrations-dir db/migrations --no-dump-schema up
   DATABASE_URL="postgresql+psycopg://…/chat_schema_check" uv run db export --clean
   DATABASE_URL="postgresql+psycopg://…/chat_schema_check" uv run db generate
   ~~~

   Rồi chạy `uv run pytest tests/integration/test_migrations.py` trước khi push:
   nó bắt đúng lỗi này trong 2 giây, thay vì 20 phút chờ CI.

### Định dạng file migration

~~~sql
-- migrate:up
-- Vì sao cần thay đổi này, và những đánh đổi đã cân nhắc.
ALTER TABLE ... ;

-- migrate:down
-- Cách đảo, hoặc một dòng nói rõ vì sao không đảo được.
~~~

Tên file do `dbmate new` sinh, dạng `<timestamp>_<tên>.sql`. Không đổi tên file
đã chạy: dbmate nhận diện migration bằng phần timestamp của tên file.

### Quy tắc

- Chiến lược là **roll-forward**: muốn đảo một thay đổi đã chạy thì viết migration
  mới, không sửa và không chạy lùi migration cũ ở môi trường shared.
- `-- migrate:down` vẫn phải viết, để `dbmate rollback` dùng được trong lúc phát
  triển cục bộ. Thay đổi không đảo được **không được để block rỗng**: dbmate sẽ
  coi là rollback thành công và xoá version khỏi `schema_migrations` trong khi
  schema vẫn nguyên, tức là nói dối. Thay vào đó cho nó fail có lý do:

  ~~~sql
  -- migrate:down
  DO $$ BEGIN RAISE EXCEPTION 'khong dao duoc: <ly do>'; END $$;
  ~~~

  dbmate chạy down trong một transaction nên exception làm rollback thất bại và
  giữ nguyên cả schema lẫn version row.
- Không sửa migration đã chạy ở shared/production environment; tạo migration mới.
- Migration mới phải có timestamp lớn hơn mọi migration đã chạy. Chen một file có
  timestamp nhỏ hơn vào giữa sẽ làm thứ tự tên file khác thứ tự apply thực tế ở
  những môi trường đã đi trước.
- Data migration phải có batching khi dataset có thể lớn.
- Migration có bước backfill hoặc DDL phá huỷ phải được diễn tập trên database
  dùng một lần có dữ liệu trước khi apply vào bất kỳ môi trường nào.
- DDL lock risk phải được đánh giá.
- Add non-null column cần rollout an toàn cho bảng lớn.
- Index lớn cân nhắc `CONCURRENTLY` theo deployment policy, kèm
  `transaction:false`.
- Backfill phải idempotent hoặc có checkpoint khi cần.
- organization_id phải được backfill/validate trước khi enforce constraint.
- Sau khi apply: `uv run db export --clean` rồi `uv run db generate`. Hai file
  generated phải được commit cùng migration sinh ra chúng.
- Cập nhật test schema/bootstrap.

Không chạy migration destructive trên database không xác định rõ target.

### schema_migrations và hai file generated

Bảng `schema_migrations` là của dbmate và là trạng thái của từng môi trường: dev, staging, production mỗi nơi một khác. Không bao giờ commit nó.
`uv run db export --clean` và `uv run db generate` đã loại bảng này; `--no-dump-schema` chặn dbmate ghi bản dump của nó (bản đó có kèm
`INSERT INTO schema_migrations`). Repository không đọc hay ghi bảng này.

`db/schema/schema.sql` dùng để bootstrap database test và để review schema. Nó
không phải cách dựng database phát triển: database phát triển dựng bằng
`dbmate up` để `schema_migrations` có đúng các version. Nạp schema.sql rồi chạy
`dbmate up` sẽ khiến dbmate tưởng chưa apply gì và chạy lại từ đầu.

### Kiểm chứng bộ migration

`tests/fixtures/database.py` bootstrap từ `db/schema/schema.sql` để suite chạy
nhanh, nên chuỗi migration không được thực thi trong suite thường. Bù lại bằng
một test dựng database rỗng, apply toàn bộ `db/migrations`, export rồi so với
`db/schema/schema.sql` đã commit. Test đó chứng minh cùng lúc ba điều: migration
apply được từ đầu, thứ tự hiện tại hợp lệ, và `schema.sql` đúng là sản phẩm của
bộ migration chứ không phải ảnh chụp một database lạ. Test này fail nghĩa là có
drift, phải sinh lại file generated chứ không sửa tay cho khớp.

Test đó là `tests/integration/test_migrations.py`, và nó cần `dbmate` trên PATH
như mọi binary khác mà suite đã cần (`initdb`, `pg_ctl`, `pg_dump`).

### Diễn tập migration có dữ liệu

Test ở trên chạy từ database **rỗng**, nên nó chỉ chứng minh DDL hợp lệ và không
drift. Nó không bao giờ chạm vào các nhánh backfill — mà đó chính là nơi migration
hay vỡ. Hai bước kiểm chứng này bù cho nhau:

| Bước | Xuất phát | Bắt được |
|---|---|---|
| `test_migrations.py` | database rỗng | DDL sai, thứ tự sai, `schema.sql` drift |
| Diễn tập | `schema.sql` + dữ liệu seed | backfill sai, constraint chặn backfill, dữ liệu biên |

Seed **không** phải dữ liệu tối thiểu cho chạy được, mà là dữ liệu **khó**: đúng
các trường hợp biên mà migration phải xử lý. Với migration đụng cây `turns` của hội
thoại thì nghĩa là nhiều nhánh sửa hoặc tạo lại dưới cùng một cha, cây đủ sâu,
và đủ mọi giá trị của cột sắp bị bỏ.

Chạy trong một transaction: lỗi thì rollback sạch, sửa rồi chạy lại ngay trên
chính container đó, không phải dựng lại. Lệnh cụ thể ở mục 32.

## 30. Performance

> **Scope:** Hướng dẫn tối ưu hóa hiệu năng truy vấn SQL, loại bỏ N+1 query, streaming tệp lớn và chiến lược caching scoped theo organization.
>
> **Keywords:** `performance`, `SQL query optimization`, `N+1 queries`, `file streaming`, `caching strategy`

- Filter, sort, pagination trong SQL.
- Tránh N+1 query.
- Chọn column cần thiết cho list/query lớn.
- Không load file binary vào memory nếu có thể stream/presigned.
- Không giữ transaction khi gọi external network.
- Có timeout cho database/external calls.
- Batch insert/update khi phù hợp.
- Index theo tenant + access pattern.
- Không cache trước khi xác định invalidation.
- Cache key chứa organization_id.
- Không tối ưu phỏng đoán bằng abstraction phức tạp; đo hoặc có risk rõ.

## 31. Code quality và dependency management

> **Scope:** Quản lý gói phụ thuộc bằng công cụ uv, kiểm soát nghiêm ngặt file uv.lock và nguyên tắc bảo đảm chất lượng mã nguồn.
>
> **Keywords:** `uv`, `pyproject.toml`, `uv.lock`, `dependency management`, `code quality`

Trước khi thêm dependency:

~~~bash
rg -n "^\[project\]|dependencies|dev-dependencies|dependency-groups" backend/pyproject.toml
uv tree
~~~

Quy tắc:

- Dùng uv add/remove theo convention repository.
- Không sửa uv.lock bằng tay.
- Không dùng pip/npm thay uv cho backend.
- Không thêm hai library cùng chức năng.
- Pin/range version theo policy hiện có.
- Đánh giá security/license/bundle chỉ ở mức phù hợp.

Không chạy auto-format/fix toàn repository nếu task chỉ sửa ít file và có thay đổi người dùng chưa commit. Chỉ format phạm vi đã sửa.

## 32. Lệnh kiểm tra

> **Scope:** Một lệnh cho mọi kiểm tra, quy tắc khi cổng đỏ và các lệnh database.
>
> **Keywords:** `gate.sh`, `uv sync`, `ruff`, `pyrefly`, `tach`, `lint-imports`, `pytest`, `dbmate`, `dry run`

Các lệnh kiểm tra của dự án:

~~~bash
cd backend
uv sync --frozen

scripts/gate.sh        # format, lint, kiểu, ranh giới module: vài giây
scripts/gate.sh full   # thêm toàn bộ test, độ phủ của dòng vừa đổi, so OpenAPI
~~~

Pre-commit và CI chạy đúng file này. Trong vòng lặp nhanh, chạy test liên quan:

~~~bash
uv run pytest tests/api/folders/test_folders.py -q
uv run pytest tests/security/test_workspace_isolation.py -q
~~~

Quy tắc:

1. Chạy `scripts/gate.sh` sau mỗi thay đổi có nghĩa, `scripts/gate.sh full` trước khi báo xong.
2. Bằng chứng là dòng cuối `ĐẠT: commit ..., 0 file chưa commit`: commit trước rồi mới chạy lần cuối. Không có dòng đó thì chưa xong.
3. Cổng đỏ thì sửa code. Không giảm ngưỡng, không thêm ngoại lệ, không skip test. Tin rằng cả một luật là sai thì dừng lại và hỏi. Khai báo
   module mới hay symbol công khai mới ở `tach.toml` (mục 6) là việc thiết kế, không phải nới cổng.
4. Luật đúng nhưng báo nhầm ở một dòng thì tắt đúng dòng, đúng mã, kèm lý do: `# noqa: BLE001 -- the provider's error is the answer here`.
5. Sửa lỗi thì viết test đỏ trước.
6. Không thêm công cụ kiểm tra mới khi chưa được hỏi. Lý do chọn từng công cụ ở
   [docs/backend_refactor/12-cong-chat-luong.md](../docs/backend_refactor/12-cong-chat-luong.md).

`uv run ruff check --fix` và `uv run ruff format` tự sửa phần sửa được; xem lại diff sau đó.

API đổi có chủ ý thì cổng đỏ ở bước so OpenAPI: chạy `pnpm --dir frontend generate:api` từ gốc repository rồi commit file sinh ra.

Database, chạy từ gốc repository vì `db/migrations` là đường dẫn tương đối:

~~~bash
DBM="dbmate --env-file backend/.env -e DBMATE_DATABASE_URL"

$DBM status
$DBM --no-dump-schema up
$DBM --no-dump-schema rollback
$DBM new <ten_migration>
~~~

`DBMATE_DATABASE_URL` là URL libpq (`postgres://...`) và là biến riêng, không
dùng chung với `DATABASE_URL` của backend.

Diễn tập migration trước khi apply, trên một PostgreSQL dùng một lần, không bao
giờ trỏ vào database của dự án:

~~~bash
MIG=db/migrations/<timestamp>_<ten>.sql

docker rm -f pg_dryrun 2>/dev/null
docker run -d --name pg_dryrun \
  -e POSTGRES_PASSWORD=x -e POSTGRES_DB=probe postgres:18
until docker exec pg_dryrun pg_isready -q; do sleep 1; done

# 1. Nạp schema đã commit = trạng thái ngay trước migration.
docker cp db/schema/schema.sql pg_dryrun:/schema.sql
#    pg_dump xếp hàm SQL trước bảng mà hàm đọc, nên tắt kiểm tra thân hàm.
docker exec -e PGOPTIONS="-c check_function_bodies=off" pg_dryrun \
  psql -U postgres -d probe -q -v ON_ERROR_STOP=1 -f /schema.sql

# 2. Seed dữ liệu biên mà migration phải xử lý (xem mục 29).
docker cp seed.sql pg_dryrun:/seed.sql
docker exec pg_dryrun psql -U postgres -d probe -q -v ON_ERROR_STOP=1 -f /seed.sql

# 3. Chạy phần -- migrate:up trong một transaction.
awk '/^-- migrate:up/{f=1;next} /^-- migrate:down/{f=0} f' "$MIG" > up.sql
docker cp up.sql pg_dryrun:/up.sql
docker exec pg_dryrun psql -U postgres -d probe -q -v ON_ERROR_STOP=1 \
  --single-transaction -f /up.sql

# 4. Kiểm chứng kết quả và các ràng buộc mới bằng SQL, rồi dọn.
docker rm -f pg_dryrun
~~~

Ảnh `postgres:18` phải khớp phiên bản nền của dự án: schema dùng `uuidv7()`, bản
thấp hơn sẽ không nạp được `schema.sql`.

Bước 4 không bỏ được: apply thành công mới chỉ là không có exception. Phải soi
bằng SQL rằng dữ liệu đã chuyển đúng, và thử ghi vào những đường mà constraint hay
trigger mới phải chặn — chặn được mới coi là xong.

Tính toàn vẹn của thư mục migration do `tests/integration/test_migrations.py` bảo
đảm, không do một file checksum nào cả.

Sinh lại file generated sau khi apply, chạy trong `backend`:

~~~bash
uv run db export --clean
uv run db generate
~~~

Cả hai lệnh chỉ đọc từ database mà `DATABASE_URL` trỏ tới và ghi ra file; chúng
không apply gì cả. Chạy chúng trên một database chưa apply đủ migration sẽ tạo ra
file generated lệch với repo.

## 33. Definition of Done

> **Scope:** Bảng kiểm tra toàn diện các tiêu chí bắt buộc phải đạt được trước khi đánh dấu hoàn thành bất kỳ task nào trong backend.
>
> **Keywords:** `Definition of Done`, `checklist`, `quality gates`, `verification`, `DoD`

Trước khi báo hoàn thành, agent phải xác nhận:

- [ ] Đã đọc AGENTS.md, pyproject.toml và module tương tự.
- [ ] Đã tìm code/helper/dependency hiện có trước khi tạo mới.
- [ ] Use case nằm đúng module/aggregate.
- [ ] Không tạo module theo từng bảng một cách máy móc.
- [ ] Router chỉ chứa HTTP concern.
- [ ] Service chứa business rule, permission và transaction.
- [ ] Repository chứa query và không commit.
- [ ] Schema API tách khỏi database table.
- [ ] Không tạo ORM model trùng generated table.
- [ ] Không sửa generated_tables.py bằng tay.
- [ ] Mọi query tenant-aware có organization_id.
- [ ] Insert dùng trusted organization context.
- [ ] Permission và ownership được kiểm tra ở backend.
- [ ] Không tạo lại user/organization/member/role foundation.
- [ ] API/error/status code nhất quán.
- [ ] Nếu contract đổi, OpenAPI/frontend generated client đã được xem xét.
- [ ] Nếu schema đổi: migration SQL đã diễn tập trên database dùng một lần rồi apply bằng dbmate, và `db/schema/schema.sql` cùng `generated_tables.py` đã sinh lại.
- [ ] Transaction boundary rõ và không giữ transaction qua external call lâu.
- [ ] RustFS được dùng qua S3-compatible shared adapter.
- [ ] Không lưu binary/secret/presigned URL lâu dài trong PostgreSQL.
- [ ] File relation tham chiếu `stored_files.id`; metadata kỹ thuật dùng đúng contract `stored_files`.
- [ ] Object key do backend tạo bằng trusted IDs, đúng `public/` hoặc `private/` prefix.
- [ ] Upload complete đã HEAD/validate object trước khi persist và có cleanup khi lỗi.
- [ ] Public URL chỉ dành cho public file; private download đã authorize và ký ngắn hạn.
- [ ] Việc chạy nền (Runner, `background.spawn`) tenant-aware và idempotent khi cần.
- [ ] Có test happy path và failure/security path phù hợp.
- [ ] Có tenant isolation test cho module mới.
- [ ] Module mới hoặc phụ thuộc mới đã khai báo ở `tach.toml`, `importlinter.toml`; không có ngoại lệ mới nào thiếu lý do.
- [ ] Bảng mới đã có chủ trong `OWNED`; route công khai mới đã có trong `ANYONE`.
- [ ] `scripts/gate.sh full` in dòng `ĐẠT: commit ..., 0 file chưa commit`.
- [ ] Không log/commit secret hoặc PII nhạy cảm.
- [ ] Không sửa file ngoài phạm vi không cần thiết.

Nếu một bước không thể chạy, agent phải nói rõ bước nào chưa chạy và lý do. Không báo pass nếu command chưa chạy hoặc đã thất bại.

## 34. Anti-pattern bị cấm

> **Scope:** Danh mục chi tiết các mẫu thiết kế sai lầm (anti-patterns), hành vi cấm kỵ về kiến trúc, bảo mật và chất lượng code.
>
> **Keywords:** `anti-patterns`, `forbidden practices`, `architectural violations`, `security risks`

- Tổ chức toàn bộ backend thành routers/, services/, repositories/, schemas/ chứa mọi domain.
- Mỗi table thành một module dù cùng aggregate.
- Router viết SQL hoặc business logic.
- Router gọi repository trực tiếp cho use case nghiệp vụ.
- Repository kiểm tra HTTP permission hoặc raise HTTPException.
- Repository commit transaction.
- Service tự tạo database session/engine.
- Module định nghĩa models.py để lặp lại generated tables.
- Sửa generated_tables.py bằng tay.
- Dùng metadata.create_all thay migration production.
- Query tenant data thiếu organization_id.
- Tin organization_id/role từ request body.
- Check resource bằng UUID nhưng không tenant scope.
- Hard-code role thay permission policy ở nhiều nơi.
- Module nghiệp vụ tạo lại user/workspace/organization/membership/role.
- Import repository private của module khác, kể cả import trễ trong hàm hay dưới `TYPE_CHECKING`.
- Đặt logic trong `__init__.py`.
- Thêm ngoại lệ vào `tach.toml`, `importlinter.toml` hoặc cấu hình cổng để check pass.
- Circular dependency giữa modules.
- Copy shared helper rồi đổi tên.
- Biến common thành utils.py khổng lồ.
- Đọc environment trực tiếp rải rác.
- Dùng RustFS/S3 SDK trực tiếp trong từng module.
- Lưu file binary lớn hoặc credentials trong PostgreSQL.
- Lưu presigned URL/public URL vào database hoặc dùng URL làm định danh file.
- Nhận bucket/object key từ client hoặc dùng filename người dùng làm object key.
- Dùng `uploaded_by` thay cho ownership, tenant scope hoặc authorization.
- Mở anonymous access cho toàn bucket thay vì chỉ prefix `public/`.
- Tạo row `stored_files` hợp lệ trước khi object upload được xác minh.
- Trả anonymous URL cho object dưới `private/`.
- Bắt đầu việc nền (`background.spawn`, Runner) trước khi transaction tạo resource commit mà không có outbox/idempotency.
- Giữ DB transaction khi chờ AI/email/storage lâu.
- Dùng Redis làm source of truth cho nghiệp vụ.
- Catch Exception rồi im lặng.
- Trả raw SQLAlchemy Row/internal field cho API.
- Dùng Any, type ignore hoặc noqa rộng chỉ để check pass.
- Thêm package trùng chức năng mà chưa kiểm tra.
- Tự ý di chuyển test sang unit/integration/api trong task không liên quan.
- Test bằng production database/storage.
- Bỏ qua tenant isolation/security regression.

## 35. Mẫu báo cáo cuối task

> **Scope:** Mẫu khung định dạng chuẩn dùng để báo cáo kết quả hoàn thành task, bao gồm kết quả, kiến trúc, API/DB, files, kiểm tra và lưu ý.
>
> **Keywords:** `report format`, `task summary`, `verification report`, `final report`

Khi hoàn thành task backend, báo cáo ngắn gọn:

~~~text
Kết quả
- Use case/behavior đã thêm hoặc sửa.

Kiến trúc
- Module và aggregate.
- Shared code đã tái sử dụng.
- Transaction và organization scope.

API/Database
- Endpoint/schema/migration/generated table thay đổi.
- OpenAPI/frontend impact.

Files
- Các file chính đã thay đổi.

Kiểm tra
- scripts/gate.sh full: dòng ĐẠT, hoặc bước nào đỏ/chưa chạy và vì sao
- Phần chưa kiểm được: thử tay, Redis/RustFS/model thật

Lưu ý
- Rủi ro, migration, deployment hoặc bước tiếp theo.
~~~

Báo cáo phải dẫn đầu bằng kết quả và phản ánh verification thực tế. Không liệt kê dài dòng mọi thao tác nội bộ.
