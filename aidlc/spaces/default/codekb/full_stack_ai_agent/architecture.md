# Architecture

## Architecture Analysis

### System Overview

Hệ thống gồm hai ứng dụng trong một monorepo: backend FastAPI (modular monolith) và frontend Next.js. Backend phát sự kiện giao thức AG-UI qua Server-Sent Events; frontend dùng `@ag-ui/client` để đọc. Lượt trả lời của agent chạy bằng một `Runner` trong chính tiến trình backend (QD-15), độc lập với kết nối HTTP của người dùng: đóng trình duyệt chỉ tách người nghe, lượt vẫn chạy xong và được lưu. PostgreSQL là nguồn sự thật; Redis giữ trạng thái sống của lượt đang chạy; S3-tương-thích (RustFS khi dev) giữ tệp.

### Architectural Style

**Modular monolith** ở backend, mỗi module đóng gói `router.py`, `schemas.py`, `service.py`, `repository.py` (bằng chứng: `backend/src/app/modules/*/`, `backend/AGENTS.md`). Quy tắc lớp: router chỉ lo HTTP, service giữ nghiệp vụ, phân quyền và ranh giới transaction, repository chỉ dựng truy vấn trên bảng sinh tự động `generated_tables.py`. Ở frontend là **Feature-Based** trên App Router (`frontend/src/features/<module>/{api,components,hooks,schemas,types,utils}`), nhưng thực tế gần với ứng dụng client-rendered (xem Key Design Decisions). Không có microservice, không có hàng đợi worker riêng: Celery chưa dùng.

### Component Relationships

```mermaid
flowchart LR
  Browser["Trình duyệt"]
  subgraph Next["Next.js frontend"]
    Pages["App Router pages (Client Components)"]
    Feat["features/*: chat, auth, organizations, admin, shares, workspaces"]
    Api["lib/api: client, refresh, ApiError"]
    ChatAgent["ChatAgent (HttpAgent AG-UI)"]
    Rewrite["rewrite /api/v1 -> BACKEND_URL"]
  end
  subgraph Back["FastAPI backend"]
    Routers["Routers /api/v1"]
    Deps["common/dependencies: auth, workspace, rate_limit, storage"]
    Services["Services theo module"]
    Repos["Repositories + generated_tables"]
    Runner["ai/runtime: Runner, RunStream, LiveStore"]
    Agent["ai/agents + tools + models (LangGraph)"]
  end
  PG[("PostgreSQL: chat_app, langgraph_checkpoints")]
  RD[("Redis: Streams, pub/sub, rate limit")]
  S3[("Object storage S3: RustFS")]
  LLM["Nhà cung cấp LLM (OpenRouter, OpenAI...)"]
  WEB["SearXNG / Tavily / Exa / crawl4ai"]
  GOT["Gotenberg"]
  SMTP["SMTP / Mailpit"]
  LF["Langfuse"]
  OTEL["OTLP: Grafana LGTM"]

  Browser --> Pages
  Pages --> Feat --> Api
  Feat --> ChatAgent
  Api --> Rewrite
  ChatAgent --> Rewrite
  Rewrite --> Routers
  Routers --> Deps --> Services --> Repos --> PG
  Services --> Runner --> Agent
  Agent --> LLM
  Agent --> WEB
  Runner --> RD
  Deps --> RD
  Services --> S3
  Services --> GOT
  Services --> SMTP
  Runner --> LF
  Back --> OTEL
```

Text fallback: trình duyệt gọi `/api/v1` trên origin của Next; Next chuyển tiếp (rewrite) sang FastAPI. Router đi qua dependency xác thực và workspace, vào service, rồi repository, rồi PostgreSQL. Service giao lượt chat cho Runner; Runner chạy agent LangGraph, gọi LLM và công cụ web, phản chiếu mọi sự kiện sang Redis. Service còn dùng S3 (tệp), Gotenberg (Word sang PDF), SMTP (thư). Langfuse và OTLP nhận telemetry.

### Data Flow

1. **Yêu cầu thường**: `Request -> Router -> current_user (JWT) -> current_workspace (kiểm thành viên mỗi request) -> Service -> Repository -> PostgreSQL`. Lỗi đi qua `DomainError` (`fail(status, code)`) thành `{"error": {code, message, details, request_id}}`.
2. **Lượt trả lời**: Service chèn hàng `turns` (user rồi assistant `pending`), commit, rồi giao cho `Runner.start`. Runner chạy agent, mỗi sự kiện AG-UI đi tới người nghe cục bộ (`RunStream`) và được ghi vào Redis Stream. Khi kết thúc, `finalize` lưu nội dung vào PostgreSQL trong một transaction, rồi mới phát `RUN_FINISHED`/`RUN_ERROR`.
3. **Tạm dừng**: khi agent gọi `interrupt` (`ask_user` hoặc công cụ cần duyệt), trạng thái `requires_action`, checkpoint từ `TurnSaver` (RAM) được xuất xuống schema `langgraph_checkpoints` cùng transaction. `resume` nạp lại checkpoint vào saver mới rồi chạy tiếp.
4. **Tệp**: tải lên bằng URL ký sẵn lên S3, `complete` kiểm tra kích thước và loại theo byte đầu; trước khi chạy lượt, `model_input` đổi tệp thành phần mô hình đọc được.
5. **Phiên**: refresh token xoay vòng trong cookie HttpOnly SameSite=Strict giới hạn đường dẫn `/api/v1/auth`; access token là JWT ngắn hạn giữ trong bộ nhớ trình duyệt.

### Key Design Decisions

- **Runner trong tiến trình thay Celery (QD-15)**: giảm hạ tầng; đổi lại sức chứa gắn với `MAX_CONCURRENT_TURNS`/`MAX_QUEUED_TURNS` và tắt máy phải chờ `shutdown_grace_seconds`.
- **Redis chỉ là trạng thái sống**: stream sự kiện có giới hạn độ dài, `view` tại điểm an toàn (watermark), `owner` có heartbeat; không có lịch sử. `connect` chỉ gửi snapshot khi dữ liệu sống có khoảng trống (RR-02).
- **Checkpoint chỉ ghi khi tạm dừng**: `TurnSaver` giữ RAM, durability `"exit"`; lượt hoàn tất hoặc lỗi không để lại checkpoint (`ai/memory/checkpoints.py`).
- **Một driver psycopg 3** cho SQLAlchemy và saver để ghi checkpoint và message trên cùng kết nối (QD-17).
- **Schema PostgreSQL là nguồn sự thật**: migration SQL thuần bằng dbmate, `generated_tables.py` và `db/schema/schema.sql` sinh lại từ DB đã migrate; nhiều ràng buộc nghiệp vụ nằm ở trigger (cây turn, bản chụp chia sẻ, phạm vi workspace, chủ sở hữu tổ chức).
- **Cây turn**: sửa và tạo lại thêm anh em dưới cùng cha, không ghi đè (`conversations/tree.py`, trigger `check_turn_tree`).
- **Danh mục quyền trong mã** (`authorization/catalog.py`) đồng bộ vào DB bằng `uv run iam sync-permissions`; mỗi công cụ là một quyền `tool.<tên>`.
- **Chuỗi mô hình có dự phòng**: `TurnModelFallback` không thử lại mô hình đã hỏng trong cùng lượt; mô hình và khoá API cấu hình ở `/admin/llm`, khoá mã hoá Fernet.
- **Frontend**: access token chỉ ở bộ nhớ (`lib/auth/session.ts`), `AuthGate` khởi tạo phiên từ cookie bằng `POST /auth/session`; mọi trang là Client Component; `compress: false` để SSE không bị đệm; `cacheComponents` và `partialPrefetching` bật. So với quyết định ghi trong memory dự án (BFF, Server Component, Orval), mã hiện tại chưa có BFF/`proxy.ts` và dùng `openapi-typescript`.

### Improvement Opportunities

- Thêm CI (lint, typecheck, test) và E2E; chưa có pipeline nào.
- Ràng buộc sức chứa theo từng tiến trình: cân nhắc hàng đợi ngoài tiến trình nếu cần scale ngang lớn.
- Dọn danh sách phụ thuộc OpenTelemetry không dùng và cân nhắc pin phiên bản thư viện AI (rủi ro RR-09).
- Đồng bộ lại `backend/AGENTS.md` (còn mô tả Celery, module tuyển dụng) và tách mã vendor UI khỏi đo lường chất lượng.
- Cân nhắc chuyển một số màn hình sang Server Component nếu muốn khớp quyết định BFF.

## Interaction Diagrams

### 1. Gửi một câu hỏi và nhận câu trả lời dạng luồng

```mermaid
sequenceDiagram
  participant U as Người dùng
  participant FE as ChatAgent (frontend)
  participant API as FastAPI router
  participant TS as TurnService
  participant DB as PostgreSQL
  participant RN as Runner
  participant AG as Agent LangGraph
  participant RD as Redis

  U->>FE: Nhập câu hỏi
  FE->>API: POST /conversations/{id}/turns (Bearer JWT)
  API->>TS: send(user, data)
  TS->>DB: khoá hội thoại, chèn turn user, chèn turn assistant pending
  TS->>DB: commit
  TS->>RN: start(assistant_id, input, tools, models)
  API-->>FE: SSE (subscribe RunStream)
  RN->>AG: run(input) với TurnSaver trong RAM
  loop mỗi sự kiện AG-UI
    AG-->>RN: event (text, reasoning, tool call)
    RN-->>FE: phát qua RunStream
    RN->>RD: XADD events (và view tại điểm an toàn)
  end
  RN->>DB: finalize: lưu bundle, trạng thái completed
  RN-->>FE: RUN_FINISHED
  RN->>RD: end (TTL ngắn)
```

Text fallback: frontend gửi câu hỏi; service chèn hai hàng turn rồi commit; Runner chạy agent và vừa phát sự kiện cho người nghe vừa ghi vào Redis; khi xong, nội dung được lưu vào PostgreSQL trước, rồi mới phát sự kiện kết thúc.

### 2. Tạm dừng để hỏi người dùng rồi tiếp tục

```mermaid
sequenceDiagram
  participant FE as Frontend
  participant TS as TurnService
  participant RN as Runner
  participant AG as Agent
  participant DB as PostgreSQL

  AG->>RN: interrupt (ask_user hoặc công cụ cần duyệt)
  RN->>DB: finalize: status requires_action, pending_action, xuất checkpoint (cùng transaction)
  RN-->>FE: activity user_interaction, RUN_FINISHED (outcome interrupt)
  FE->>TS: POST /turns/{turn}/resume (câu trả lời)
  TS->>DB: kiểm tra trả lời, kiểm quyền tool, nạp checkpoint, claim turn sang running
  TS->>RN: start(resume_from checkpoint)
  RN->>AG: Command(resume) trên TurnSaver đã seed
  AG-->>FE: tiếp tục luồng sự kiện cùng một turn
```

Text fallback: khi agent dừng, checkpoint và câu hỏi được lưu cùng giao dịch; khi người dùng trả lời, service kiểm tra hợp lệ và quyền, đặt turn về running, nạp checkpoint cho Runner mới và agent chạy tiếp trên cùng hàng turn.

### 3. Kết nối lại và dừng lượt từ tiến trình khác

```mermaid
sequenceDiagram
  participant FE as Frontend (tab khác)
  participant CN as ConnectService
  participant DB as PostgreSQL
  participant RD as Redis
  participant RN2 as Runner (tiến trình sở hữu)

  FE->>CN: POST /conversations/{id}/connect
  CN->>DB: snapshot nhánh hiện tại
  CN->>RD: đọc view và watermark
  CN-->>FE: MESSAGES_SNAPSHOT rồi các sự kiện sau watermark
  FE->>CN: POST /turns/{turn}/stop
  CN->>RD: PUBLISH chat:stop (nếu có chủ sở hữu khác)
  RD-->>RN2: yêu cầu dừng
  RN2->>RN2: cancel task, lưu cancelled kèm nội dung dở
```

Text fallback: `connect` đọc snapshot từ DB cộng view trong Redis rồi phát tiếp các sự kiện; `stop` đi qua kênh pub/sub tới tiến trình đang sở hữu lượt, tiến trình đó huỷ và lưu nội dung đã có.

### 4. Làm mới phiên khi tải trang

```mermaid
sequenceDiagram
  participant B as Trình duyệt
  participant AG as AuthGate
  participant API as /auth/session
  participant DB as PostgreSQL

  B->>AG: mở trang
  AG->>API: POST /api/v1/auth/session (cookie refresh)
  API->>API: kiểm tra origin tin cậy
  API->>DB: xoay refresh token trong cùng family
  API-->>AG: access JWT, hồ sơ, danh sách workspace + cookie mới
  AG->>AG: setAccessToken (chỉ bộ nhớ)
```

Text fallback: khi tải trang, `AuthGate` gọi `/auth/session` bằng cookie refresh; backend kiểm tra origin, xoay token và trả access token cùng hồ sơ; token chỉ nằm trong bộ nhớ.
