# Code Structure

## Bố cục repo

```text
backend/            Python 3.14, uv, gói `app` (src layout)
  src/app/main.py             lắp router `/api/v1`, vòng đời ứng dụng
  src/app/modules/<module>/   12 module: router, schemas, service, repository (+ tệp theo use case)
  src/app/common/             dependencies, exceptions, schemas, storage, redis, email, documents...
  src/app/config/             settings.py, security.py
  src/app/database/           session.py, generated_tables.py (sinh tự động, ruff loại trừ)
  src/app/tools/              CLI: database, iam, openapi, storage, loadtest, chat_eval, clean_schema
  tests/{api,unit,security,integration,fixtures,support}
frontend/           Next.js 16, pnpm
  src/app/            route groups (app), (auth), (public); providers.tsx, proxy.ts ở src/
  src/features/<f>/   {api,components,hooks,schemas,types,utils,stores,agent} + index.ts
  src/components/     ui (shadcn), ai-elements, layout, shared
  src/{lib,hooks,stores,config}/   mã dùng chung
  src/generated/api/  client Orval + openapi.json (sinh tự động, ESLint loại trừ)
  e2e/                Playwright + backend giả
db/                 migrations (dbmate) và schema.sql
deploy/             Grafana, SearXNG
docs/               tài liệu kiến trúc, quyết định, sprint
```

## Bố cục module backend

Mỗi module theo `backend/AGENTS.md` mục 7 (`router.py`, `schemas.py`, `service.py`, `repository.py`). Module lớn tách theo use case:

- `conversations/`: `service.py` (conversation), `turns.py` (718 dòng, lượt hỏi/đáp), `connect.py`, `export.py`, `search.py`, `titles.py`, `tree.py`, `context.py`, `interactions.py`, `repository.py` (399 dòng).
- `files/`: `service.py`, `policy.py`, `model_input.py` (388 dòng), `generated.py`, `cleanup.py`, `repository.py`.
- `shares/`: `service.py`, `copies.py`, `links.py`, `repository.py`.
- `members/`: `service.py`, `letters.py`, `repository.py`; `auth/`: `letters.py` thêm.
- `ai/`: package con `agents`, `memory`, `models`, `observability`, `prompts`, `runtime`, `skills`, `tools`, và `dependencies.py`.

Quy ước import: `from app.modules.<module>.<tệp> import ...` (đường dẫn tuyệt đối). Cả 12 `modules/*/__init__.py` rỗng, nên import luôn trỏ vào tệp nội bộ (chi tiết ở `architecture.md`, mục hợp đồng công khai).

## Phân loại tệp (theo vai trò)

| Vai trò | Vị trí |
|---|---|
| Controller | `modules/*/router.py` |
| Model/DTO | `modules/*/schemas.py`, `common/schemas/` |
| Service/use case | `modules/*/service.py`, `conversations/turns.py`, `shares/copies.py`, `files/model_input.py` |
| Repository | `modules/*/repository.py` (SQLAlchemy Core, bảng từ `generated_tables.py`) |
| Middleware/dependency | `common/dependencies/{auth,csrf,organization,workspace,rate_limit,storage}.py` |
| Configuration | `config/settings.py`, `config/security.py`, `compose.yaml` |
| Migration | `db/migrations/*.sql`, `db/schema/schema.sql` |
| Test | `backend/tests/**`, `frontend/src/**/*.test.*`, `frontend/e2e/*` |

## Bố cục feature frontend

`features/chat` (71 tệp) lớn nhất: `agent/` (client AG-UI), `api/`, `components/` (kể cả `tool-cards/`), `hooks/`, `stores/`, `types/`, `utils/`. Các feature khác 7-21 tệp. Mỗi feature xuất qua `index.ts`; `features/auth` có thêm `server.ts` (`import "server-only"`). Số tệp theo `git ls-files`.

## Mẫu mã đáng chú ý

- Repository nhận `AsyncSession` ở constructor và không commit; service mở rộng giao dịch (`backend/AGENTS.md` mục 8).
- Service tự khởi tạo service/repository của module khác ngay trong thân hàm (ví dụ `FileService(self._session)` ở `conversations/turns.py:397`, `ConversationService(self._session)` ở `files/service.py:184`), nên phụ thuộc chéo module là phụ thuộc cứng, không qua DI.
- Test và công cụ import nhiều ký hiệu nội bộ (xem `code-quality-assessment.md`, mục rủi ro cho refactor).
