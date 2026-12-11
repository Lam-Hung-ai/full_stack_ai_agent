# Yêu cầu: gỡ vòng phụ thuộc `conversations` ↔ `files` và thêm kiểm tra ranh giới

## Phân tích ý định

Yêu cầu gốc của người dùng: "gỡ vòng phụ thuộc conversations ↔ files và thêm kiểm tra ranh giới".

Mục tiêu thật sự: backend Modular Monolith và frontend Feature-Based phải tuân thủ ranh giới mà chính dự án đã viết ra (`backend/AGENTS.md` mục 6, `frontend/AGENTS.md` mục 7), và ranh giới đó phải được công cụ kiểm tra tự động, không chỉ là quy ước. Đây là refactor: hành vi nghiệp vụ, API và dữ liệu không đổi; bộ test hiện có phải giữ xanh.

Hiện trạng (từ bộ tri thức code `aidlc/spaces/default/codekb/full_stack_ai_agent/`, xem `architecture.md`, `code-structure.md`, `business-overview.md`):

- Có 1 chu trình giữa các module: `conversations/turns.py:50` import `files.service`, và `files/service.py:29` import `conversations.service` (chỉ dùng ở `files/service.py:184`, hàm `download`).
- Có 10 câu import `repository` của module khác trong 6 tệp, trong đó 2 chỗ ghi dữ liệu của module khác (`conversations/turns.py:417`, `shares/copies.py`).
- `Principal` nằm trong tệp lắp ghép `common/dependencies/auth.py`, nên các tệp service phải import tệp này; tệp này import `auth.repository`.
- Cả 12 `modules/*/__init__.py` đều rỗng; chưa có công cụ kiểm tra ranh giới nào ở backend (`import-linter`) hay frontend (`no-restricted-imports`).
- Frontend có 7 dòng import vào sâu một feature thay vì qua `index.ts`.

Các quyết định đã chốt với người dùng ở `requirements-analysis-questions.md`: Q1 A, Q2 A, Q3 A, Q4 A.

## Yêu cầu chức năng

Mức ưu tiên: Must trừ khi ghi khác. Tiêu chí chấp nhận viết theo Given/When/Then.

### FR1. Gỡ chu trình `conversations` ↔ `files` (Q1 A)

- **FR1.1** Module `files` không import bất kỳ thành phần nào của module `conversations`. `files/service.py` không còn dùng `ConversationService`.
  - Given mã nguồn sau refactor, When tìm mọi câu import `app.modules.conversations` trong `backend/src/app/modules/files/`, Then không có kết quả.
- **FR1.2** Endpoint `GET /conversations/{conversation_id}/files/{file_id}` (hiện ở `files/router.py`, hàm `download_file`) được chuyển sang router của module `conversations`. `conversations` kiểm tra quyền sở hữu hội thoại (`require_owned`) rồi gọi một thao tác công khai của `FileService` chỉ lo phần tệp (tìm tệp thuộc hội thoại, tạo liên kết tải).
  - Given người dùng sở hữu hội thoại và tệp thuộc hội thoại đó, When gọi endpoint, Then nhận 200 với `url` và `expires_at`.
  - Given người dùng không sở hữu hội thoại, When gọi endpoint, Then nhận 404 (như hiện tại: người khác nhận 404).
  - Given tệp không thuộc hội thoại, When gọi endpoint, Then nhận 404 với mã `file_not_found`.
  - Given kho lưu trữ không sẵn sàng, When gọi endpoint, Then nhận 503 với mã `storage_unavailable`.
- **FR1.3** Sau refactor không còn chu trình nào giữa các module trong `backend/src/app/modules/*` (chu trình `conversations` ↔ `files` là chu trình duy nhất đã được xác minh).
- **FR1.4** Endpoint được chuyển vẫn giữ `tags=["Files"]` và `operationId` hiện có, để schema OpenAPI và client Orval trong `frontend/src/generated/api` không đổi.
  - Given schema OpenAPI sinh trước và sau refactor, When so sánh, Then phần của endpoint này (đường dẫn, tham số, phản hồi, tag, `operationId`) giống hệt nhau.

### FR2. Không import `repository` của module khác (Q2 A)

- **FR2.1** Không tệp nào trong `modules/<A>/` import `app.modules.<B>.repository` với `B` khác `A`. Phạm vi gồm 10 câu import trong 6 tệp: `conversations/export.py:25`, `conversations/turns.py:49`, `members/service.py:23,25`, `shares/service.py:23,27`, `shares/copies.py:25-28,30,34` và `common/dependencies/auth.py:12`.
  - Given mã nguồn sau refactor, When tìm `from app.modules.<B>.repository` trong `modules/<A>/` với `A` khác `B`, Then không có kết quả.
- **FR2.2** Mỗi thao tác đang gọi repository của module khác (cả đọc lẫn ghi) được thay bằng một method của service công khai của module sở hữu dữ liệu; thêm method vào service đó khi chưa có. Gồm hai chỗ ghi: liên kết tệp vào lượt (`conversations/turns.py:417`, `FileRepository.link`) và sao chép chia sẻ (`shares/copies.py`: tạo hội thoại, lượt, tệp và đọc workspace).
- **FR2.3** `shares/copies.py` chỉ điều phối qua service của `conversations`, `files` và `workspaces`; không tự ghi vào bảng của module khác.
  - Given một lượt sao chép cuộc chia sẻ thành công, When đối chiếu kết quả với trước refactor, Then hội thoại, lượt và tệp được tạo giống hệt nhau (cùng số lượng và cùng nội dung).
  - Given một lỗi giữa chừng khi sao chép, When lỗi xảy ra, Then không để lại hội thoại, lượt hay tệp dở dang (toàn bộ vẫn nằm trong một giao dịch như hiện tại).

### FR3. Gỡ phụ thuộc của `common/dependencies` vào repository (Q3 A)

- **FR3.1** Kiểu `Principal` được định nghĩa dưới `app/common/` (kiểu dữ liệu thuần, không import module nào). Các tệp `service.py`, `shares/copies.py` và `conversations/turns.py` import `Principal` từ đó, không import từ `common/dependencies/auth.py`.
  - Given mã nguồn sau refactor, When tìm `from app.common.dependencies.auth import ... Principal` trong `backend/src/app/modules/`, Then không có kết quả.
- **FR3.2** `common/dependencies/auth.py` dựng `Principal` qua `AuthService` thay vì `AuthRepository`. Hành vi xác thực giữ nguyên: cookie HttpOnly, Bearer và kiểm tra CSRF.
  - Given một yêu cầu mang cookie phiên hợp lệ, When đi qua dependency, Then `Principal` có cùng `id` và quyền như trước.
  - Given cookie phiên không hợp lệ hoặc hết hạn, When đi qua dependency, Then nhận cùng mã lỗi như trước.
- **FR3.3** Phần `common/dependencies` còn import service của module nền tảng `auth` và `workspaces` được ghi nhận là ngoại lệ chính thức của lớp lắp ghép, kèm lý do, trong cấu hình kiểm tra ranh giới và trong `backend/AGENTS.md` (mục 6). Ngoại lệ chỉ gồm các cạnh đó và không mở rộng sang module khác.

### FR4. Kiểm tra ranh giới backend bằng `import-linter` (Q4 A)

- **FR4.1** Thêm `import-linter` vào nhóm dependency phát triển của `backend/pyproject.toml` (kèm `uv.lock`) và cấu hình các contract: (a) cấm module import `repository` của module khác; (b) cấm chu trình giữa các module trong `app.modules`; (c) `app.common` không import module feature, trừ ngoại lệ ở FR3.3.
- **FR4.2** Một lệnh duy nhất chạy toàn bộ contract (dự kiến `uv run lint-imports`). Lệnh phải pass trên cây mã sau refactor và phải fail khi tái hiện từng loại vi phạm.
  - Given cây mã sau refactor, When chạy lệnh, Then thoát với mã 0.
  - Given một câu import repository chéo module được thêm tạm vào một tệp, When chạy lệnh, Then thoát khác 0 và thông báo nêu tệp và contract bị vi phạm.
  - Given một chu trình mới giữa hai module được thêm tạm, When chạy lệnh, Then thoát khác 0.
- **FR4.3** CI backend chạy lệnh này cùng `ruff check`, `pyrefly check` và `pytest -q`, và làm job đỏ khi vi phạm.
- Danh sách ngoại lệ trong cấu hình chỉ gồm ngoại lệ chính thức ở FR3.3; không có ngoại lệ tạm cho vi phạm hiện có.

### FR5. Kiểm tra ranh giới frontend bằng ESLint (Q4 A)

- **FR5.1** Cấu hình ESLint (`frontend/eslint.config.mjs`) cấm import vào sâu một feature (đường dẫn `@/features/<tên>/...`) từ `app/` hoặc từ feature khác, chỉ cho phép import qua `@/features/<tên>` (tức `index.ts`). Riêng `@/features/auth/server` được phép vì có `import "server-only"` nên không thể nằm trong `index.ts` dùng phía client.
- **FR5.2** Sửa các dòng vi phạm hiện có để lint pass, bằng cách export những thứ cần dùng qua `index.ts` tương ứng: `app/(app)/layout.tsx:8` (`session-key`), `app/(app)/layout.tsx:12` (`workspace-keys`), `app/(app)/c/[conversationId]/page.tsx:5` (`chat-keys`), `app/(public)/s/[token]/page.tsx:6,7` (`shares-api`, `share-key`) và `features/auth/server.ts:7` (kiểu từ `workspaces`). Dòng `app/(app)/layout.tsx:7` (`@/features/auth/server`) là ngoại lệ chính thức.
  - Given cây mã frontend sau refactor, When chạy lint, Then không có lỗi từ rule này.
  - Given một import sâu mới được thêm tạm vào một tệp ngoài feature đó, When chạy lint, Then báo lỗi nêu tệp và dòng.
- **FR5.3** CI frontend chạy lint với rule này và làm job đỏ khi vi phạm; không có danh sách ngoại lệ tạm.

### FR6. Giữ nguyên hành vi và bộ test (refactor an toàn)

- **FR6.1** Trước khi đổi mã, chạy toàn bộ test để lấy mốc (số test đạt, hỏng, bỏ qua, độ phủ); sau refactor chạy lại và so sánh. Không có hồi quy mới.
  - Given mốc trước và kết quả sau refactor, When so sánh, Then không có test nào từ đạt chuyển sang hỏng và không có test bị xóa hoặc làm yếu để vượt qua.
- **FR6.2** Các test đang patch hoặc import tên nội bộ được cập nhật theo vị trí mới mà giữ nguyên ý nghĩa kiểm tra. Cần rà soát ít nhất: `turns.SPECS_BY_NAME` và `chat.TOOLS` (`backend/tests/api/tools/conftest.py`), các hằng số `model_input` và `generated` trong `backend/tests/api/files/*`, và các test import `*.repository`.

### FR7. Ghi quyết định ranh giới (mức Should)

- **FR7.1** (Should) Cập nhật `backend/AGENTS.md` mục 6 và `frontend/AGENTS.md` mục 7 cho khớp với cấu hình kiểm tra: nêu rõ các contract, ngoại lệ chính thức (FR3.3 và `@/features/auth/server`) và lệnh chạy kiểm tra cục bộ. Nguồn gốc: người dùng hỏi cách ghi quyết định kiến trúc về cấu trúc thư mục và kiểm tra lại (cuộc trao đổi trước khi tạo workflow này).

## Yêu cầu phi chức năng

- **NFR1. Không đổi hành vi.** Toàn bộ test hiện có đạt sau refactor: `pytest -q` (api, unit, security, integration) ở backend; lint, typecheck, test và build ở frontend. Ngưỡng độ phủ và các ngưỡng chất lượng đã có không bị hạ.
- **NFR2. Hợp đồng API không đổi.** Schema OpenAPI sinh ra trước và sau refactor giống nhau về `paths`, `parameters`, `responses` và `operationId`; `frontend/src/generated/api/openapi.json` không thay đổi nội dung.
- **NFR3. Bảo mật và tenant isolation không suy giảm.** Mọi kiểm quyền hiện có ở từng API (qua `Depends` và `require_owned`) giữ nguyên, kể cả sau khi chuyển endpoint ở FR1.2; các test trong `backend/tests/security/` (cách ly theo workspace, tổ chức và quyền riêng tư hội thoại) đều đạt. Dữ liệu của workspace hoặc tổ chức khác vẫn không truy cập được.
- **NFR4. Toàn vẹn dữ liệu và giao dịch.** Ranh giới giao dịch hiện có không đổi: service sở hữu giao dịch, repository không commit. Các thao tác chạy cùng `AsyncSession` như trước, nên sao chép chia sẻ và gửi lượt chat có tệp vẫn nguyên tử.
- **NFR5. Dễ chẩn đoán.** Mỗi kiểm tra ranh giới chạy được cục bộ bằng một lệnh cho mỗi phía (backend và frontend), và thông báo lỗi nêu rõ tệp, dòng hoặc chuỗi import vi phạm.
- **NFR6. Kiểu và lint.** `ruff check` (rule `E`, `F`, `I`) và `pyrefly check` không có lỗi mới ở backend; `eslint` và `tsc` không có lỗi mới ở frontend.

## Ràng buộc

- Quy chuẩn của chính dự án: `backend/AGENTS.md` mục 6 (không import repository nội bộ của module khác, không ghi dữ liệu module khác, không tạo chu trình) và `frontend/AGENTS.md` mục 7 (chiều phụ thuộc một chiều, hạn chế import trực tiếp giữa feature).
- Quyết định đã chốt trong `aidlc/spaces/default/memory/project.md`: backend là FastAPI Modular Monolith (không tách microservice); client frontend sinh từ OpenAPI bằng Orval (không viết tay DTO); phiên bằng cookie HttpOnly do backend giữ và chống CSRF; FastAPI kiểm quyền ở từng API.
- Không thay đổi lược đồ cơ sở dữ liệu (`db/migrations`, `db/schema/schema.sql`, `database/generated_tables.py`).
- Phạm vi refactor là cấu trúc mã; không thêm hay bớt tính năng nghiệp vụ.
- Công cụ: Python và `uv` ở backend, `pnpm` ở frontend; `import-linter` do người dùng yêu cầu cụ thể cho backend.

## Giả định

- **A1.** `import-linter` đủ biểu đạt ba contract ở FR4.1 (cấm import `repository` chéo module, cấm chu trình, ranh giới của `common`). Chưa xác minh với tài liệu của công cụ; kiểm ở Functional Design hoặc Code Generation. Nếu không đủ, dùng công cụ tương đương và báo lại cho người dùng.
- **A2.** Kiểm tra ranh giới backend chỉ áp dụng cho `backend/src/app`, không áp dụng cho `backend/tests` (test hiện import `*.repository` và tên nội bộ hợp lệ để kiểm thử). `app.main` (lắp router) và `app.tools` (CLI) nằm ngoài contract (a) và (b) vì là lớp lắp ráp.
- **A3.** Hai router `files` và `conversations` cùng được lắp dưới tiền tố `/api/v1` ở `backend/src/app/main.py`, nên chuyển endpoint giữa hai router không đổi URL.
- **A4.** Các cạnh chéo module khác không phải repository (import `service`, `schemas`, `policy`, `tree`, `catalog`, `runtime` của module khác) vẫn được phép ở lần này; chỉ cấm `repository` và chu trình (xem Câu hỏi mở OQ3).
- **A5.** Việc đổi nơi đặt `Principal` không làm đổi hành vi hay chữ ký công khai của các endpoint, vì `Principal` chỉ là kiểu dữ liệu dùng nội bộ.

## Ngoài phạm vi

- Cấm import mọi tệp nội bộ khác của module khác (ví dụ `ai.runtime.*`, `files.policy`, `files.model_input`, `conversations.tree`); chỉ `repository` và chu trình bị cấm ở lần này.
- Tạo hợp đồng công khai qua `__init__.py` cho các module (cả 12 tệp hiện rỗng).
- Gộp phần logic trùng giữa `features/chat` (`utils/history.ts`) và `features/shares` (`utils/branch.ts`), và gộp hai tệp `shares-api.ts`.
- Thay đổi `docs/`, `db/`, `deploy/`, client sinh tự động hay `components/ui`.
- Thay đổi hành vi nghiệp vụ, lược đồ dữ liệu hoặc cách phát hành (CI chỉ thêm bước kiểm tra, không đổi chiến lược triển khai).

## Câu hỏi mở (cho các stage sau)

- **OQ1.** Tên và chữ ký các method mới trên service công khai: liên kết tệp vào lượt (`files`), sao chép hội thoại và lượt (`conversations`), đọc workspace (`workspaces`), đọc người dùng và đánh dấu email đã xác minh (`auth`), đọc vai trò (`authorization`), đọc cây lượt (`conversations`). Chốt ở Functional Design.
- **OQ2.** Vị trí chính xác của `Principal` dưới `app/common/` (ví dụ `common/schemas/` hay một tệp riêng) và việc `AuthService` cần thêm method nào để dựng `Principal`. Chốt ở Functional Design.
- **OQ3.** Có cần thắt chặt thêm (cấm import tệp nội bộ khác, hợp đồng công khai qua `__init__.py`) ở lần sau không? Mặc định yêu cầu này coi `service` là hợp đồng công khai và chưa cấm các tệp nội bộ khác (giả định A4).
- **OQ4.** Câu trả lời Q4 nhắc "các ngoại lệ chính thức đã chốt ở Q3 và Q1". Q1 A xóa hẳn chu trình nên không dự kiến có ngoại lệ nào từ Q1; ngoại lệ chính thức duy nhất ở backend là FR3.3 và ở frontend là `@/features/auth/server`.

## Nguồn

- `aidlc/spaces/default/codekb/full_stack_ai_agent/business-overview.md`
- `aidlc/spaces/default/codekb/full_stack_ai_agent/architecture.md`
- `aidlc/spaces/default/codekb/full_stack_ai_agent/code-structure.md`
- `aidlc/spaces/default/intents/261211-module-boundary-refactor/inception/requirements-analysis/requirements-analysis-questions.md`
- `aidlc/spaces/default/memory/project.md` (mục Decided và Mandated)
- `backend/AGENTS.md` mục 6, `frontend/AGENTS.md` mục 7
