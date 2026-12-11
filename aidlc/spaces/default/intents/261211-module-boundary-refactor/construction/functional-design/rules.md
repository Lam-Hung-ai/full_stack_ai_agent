# Quy tắc nghiệp vụ và quy tắc thiết kế: gỡ vòng phụ thuộc và thêm kiểm tra ranh giới

Refactor này không thêm quy tắc nghiệp vụ mới cho người dùng cuối. Các quy tắc dưới đây là ràng buộc thiết kế mà mã sau refactor phải thỏa, cùng với quy tắc nghiệp vụ hiện có phải được giữ nguyên (ghi rõ ở BR1.3, BR2.5, BR2.6, BR3.3). Nguồn là các FR và NFR trong `requirements.md`.

```yaml
rules:
  # --- Nhóm 1: tải tệp của hội thoại, gỡ chu trình conversations <-> files (FR1) ---
  - id: BR1.1
    statement: Module `files` không import bất kỳ thành phần nào của module `conversations`.
    category: constraint
    applies_to: backend/src/app/modules/files/**
    trigger: mọi thay đổi mã trong module files
    logic: IF một tệp trong files có câu import app.modules.conversations THEN vi phạm.
    violation: kiểm tra ranh giới (BR4.1) thất bại; CI đỏ.
    source: [FR1.1, FR1.3]
  - id: BR1.2
    statement: Endpoint GET /conversations/{conversation_id}/files/{file_id} nằm trong module `conversations`, trên một router riêng có tag `Files`, hàm tên `download_file`, và được lắp ở `main.py` bên cạnh router của conversations. Đường dẫn, mô hình phản hồi và mã trạng thái không đổi.
    category: constraint
    applies_to: backend/src/app/modules/conversations/router.py, backend/src/app/modules/files/router.py, backend/src/app/main.py
    trigger: dời endpoint tải tệp
    logic: IF endpoint được dời THEN router mới mang tags=["Files"] (không gộp vào router có tag Conversations, vì operationId lấy tag đầu tiên của route).
    violation: operationId hoặc tag đổi làm client Orval đổi tên hàm; job `contract` trong CI đỏ (BR1.5).
    source: [FR1.2, FR1.4]
  - id: BR1.3
    statement: Luồng tải tệp giữ nguyên thứ tự và mã lỗi. Bước 1, `ConversationService.require_owned` (404 `conversation_not_found` khi người gọi không sở hữu hội thoại). Bước 2, thao tác của `files` (404 `file_not_found` khi tệp không được liên kết với hội thoại hoặc đã xóa; 503 `storage_unavailable` khi kho lưu trữ lỗi).
    category: authorization
    applies_to: endpoint tải tệp của hội thoại
    trigger: mỗi lần gọi endpoint
    logic: IF người dùng không sở hữu hội thoại THEN 404 conversation_not_found và KHÔNG chạm tới tệp; ELSE tra tệp theo hội thoại; IF không có THEN 404 file_not_found; ELSE tạo liên kết tải (có hạn); IF kho lưu trữ lỗi THEN 503 storage_unavailable.
    violation: test API và test bảo mật hiện có thất bại.
    source: [FR1.2]
  - id: BR1.4
    statement: Thao tác `conversation_file_link` của `FileService` không tự kiểm tra quyền sở hữu hội thoại; điều kiện tiên quyết "người gọi đã chạy require_owned" phải ghi trong docstring, và không router nào được gọi nó mà thiếu bước đó.
    category: authorization
    applies_to: FileService.conversation_file_link và mọi nơi gọi nó
    trigger: thêm hoặc sửa nơi gọi
    logic: IF một nơi gọi conversation_file_link mà không đi sau require_owned THEN đó là lỗ hổng quyền.
    violation: lộ tệp của hội thoại người khác; phát hiện bởi test bảo mật cách ly (NFR3) và khi review.
    source: [FR1.2]
  - id: BR1.5
    statement: Schema OpenAPI của endpoint không đổi sau khi dời: tag `Files`, operationId `files_download_file`, phản hồi `DownloadResponse`, cùng tham số đường dẫn.
    category: constraint
    applies_to: tài liệu OpenAPI sinh từ backend, frontend/src/generated/api
    trigger: sau khi dời endpoint
    logic: IF `pnpm generate:api` sinh ra khác với phần đã commit trong frontend/src/generated THEN dời endpoint chưa đúng.
    violation: job `contract` trong CI đỏ (đã có sẵn ở .github/workflows/ci.yml).
    source: [FR1.4]

  # --- Nhóm 2: không import repository của module khác; luồng sao chép (FR2) ---
  - id: BR2.1
    statement: Không tệp nào trong `modules/<A>/` import `app.modules.<B>.repository` với B khác A.
    category: constraint
    applies_to: backend/src/app/modules/**
    trigger: mọi thay đổi mã
    logic: IF có câu import repository chéo module THEN vi phạm.
    violation: kiểm tra ranh giới (BR4.2) thất bại; CI đỏ.
    source: [FR2.1]
  - id: BR2.2
    statement: Mỗi lời gọi repository chéo module được thay bằng một thao tác công khai trên service của module sở hữu dữ liệu, theo bảng ánh xạ trong functional-spec.md (mục "Ánh xạ 10 import repository"). Các thao tác mới có tên và chữ ký đã chốt trong entities.md.
    category: constraint
    applies_to: 6 tệp trong FR2.1
    trigger: refactor từng nơi gọi
    logic: IF một nơi gọi cần dữ liệu của module khác THEN nó gọi service công khai của module đó, không dựng repository của module đó.
    violation: BR2.1 bị vi phạm.
    source: [FR2.2]
  - id: BR2.3
    statement: Các thao tác công khai mới dùng đúng AsyncSession mà nơi gọi đã truyền cho service khi khởi tạo, không mở phiên mới và không commit. Giao dịch do nơi gọi sở hữu như hiện tại.
    category: constraint
    applies_to: 14 thao tác công khai mới
    trigger: mỗi lần gọi thao tác
    logic: IF thao tác cần ghi THEN nó chỉ thực thi lệnh trên phiên được truyền, và nơi gọi quyết định commit hoặc rollback.
    violation: mất tính nguyên tử của sao chép chia sẻ hoặc của việc gửi lượt có tệp (NFR4).
    source: [FR2.2, FR2.3]
  - id: BR2.4
    statement: Thao tác thay thế mang đủ đầu vào về phạm vi (workspace, chủ sở hữu, tổ chức) như lời gọi repository mà nó thay, và không nới lỏng kiểm quyền. Các kiểm quyền hiện nằm ở nơi gọi (ví dụ `AuthorizationService.require` và `ShareService.readable` trong sao chép) vẫn ở nơi gọi.
    category: authorization
    applies_to: 14 thao tác công khai mới và 6 tệp nơi gọi
    trigger: refactor từng nơi gọi
    logic: IF một kiểm quyền hoặc điều kiện phạm vi tồn tại trước refactor THEN nó vẫn chạy trước thao tác ghi hoặc đọc tương ứng sau refactor.
    violation: rò rỉ dữ liệu giữa workspace hoặc tổ chức; test trong backend/tests/security thất bại (NFR3).
    source: [FR2.2]
  - id: BR2.5
    statement: Luồng sao chép chia sẻ giữ nguyên thứ tự và nằm trong một giao dịch. Thứ tự, một, hội thoại đích; hai, bản ghi job; ba, tệp mới và bản ghi tệp sao chép; bốn, lượt cùng liên kết tệp và trạng thái; năm, lượt hiện tại; sáu, commit.
    category: constraint
    applies_to: shares/copies.py (CopyService._prepare)
    trigger: mỗi yêu cầu sao chép chưa có job
    logic: IF bản ghi job chưa có THEN không được chèn lượt hoặc tệp (ràng buộc guard_copy_scope của cơ sở dữ liệu); IF có lỗi giữa chừng THEN rollback toàn bộ, không để lại dữ liệu dở dang.
    violation: ràng buộc cơ sở dữ liệu từ chối hoặc để lại bản sao dở dang.
    source: [FR2.3]
  - id: BR2.6
    statement: Luật lượt có tệp đính kèm nằm trọn trong `conversations.write_copied_tree`. Lượt có tệp đính kèm được chèn ở trạng thái `pending`, liên kết tệp, rồi đặt về trạng thái gốc. Lượt không có tệp được chèn thẳng với trạng thái gốc.
    category: constraint
    applies_to: ConversationService.write_copied_tree
    trigger: mỗi lượt được sao chép
    logic: IF lượt có tệp THEN chèn pending, liên kết qua FileService.link_to_turn, đặt trạng thái gốc; ELSE chèn với trạng thái gốc. Cơ sở dữ liệu từ chối liên kết tệp vào lượt đã hoàn tất.
    violation: cơ sở dữ liệu từ chối liên kết; sao chép thất bại.
    source: [FR2.3]
  - id: BR2.7
    statement: Dữ liệu đi từ `shares` sang module khác là các giá trị trung lập, không phải dòng truy vấn của `shares`. Với lượt, `CopiedTurn` (id mới, id cha mới, vai trò, trạng thái, nội dung, tệp đính kèm) định nghĩa trong schemas của conversations. Với tệp, `CopySource` (bucket, original_name, content_type, size_bytes, checksum_sha256) định nghĩa trong schemas của files, dùng cho `add_copy_of`. `shares` dựng chúng từ snapshot (lượt qua `remap_bundle` như hiện nay); `conversations` và `files` không biết bảng hay hình dạng dòng của shares.
    category: constraint
    applies_to: shares/copies.py, conversations/schemas.py
    trigger: dựng danh sách lượt để sao chép
    logic: IF shares cần ghi lượt THEN nó truyền danh sách CopiedTurn theo thứ tự cha trước con; conversations chèn theo đúng thứ tự đó.
    violation: conversations phụ thuộc ngược vào shares (vi phạm thứ tự lớp ở BR4.1).
    source: [FR2.3]
  - id: BR2.8
    statement: Việc chọn không gian làm việc đích vẫn là chính sách của `shares`. `WorkspaceService` chỉ cung cấp hai truy vấn, không gian cá nhân của người dùng và không gian của một tổ chức mà người dùng còn là thành viên đang hoạt động (trả về rỗng khi không có), giữ nguyên ngữ nghĩa truy vấn hiện có.
    category: policy
    applies_to: shares/copies.py (_target_workspace), WorkspaceService
    trigger: chuẩn bị bản sao
    logic: IF chia sẻ ở chế độ công khai THEN đích là không gian cá nhân của người đọc; ELSE đích là không gian của tổ chức đó, và IF người đọc không phải thành viên THEN 404 share_not_found.
    violation: bản sao nằm sai không gian hoặc sai tổ chức.
    source: [FR2.2]
  - id: BR2.9
    statement: Phần tính khóa quyền từ danh sách vai trò của `members` chuyển sang `AuthorizationService.permissions_of_roles` với ngữ nghĩa không đổi (danh sách vai trò rỗng cho tập rỗng; nếu không, các khóa quyền của những vai trò được chọn).
    category: calculation
    applies_to: members/service.py (_permissions_of_roles), AuthorizationService
    trigger: kiểm tra vai trò khi thêm hoặc sửa thành viên
    logic: IF role_ids rỗng THEN trả tập rỗng; ELSE lấy các vai trò của tổ chức và gộp khóa quyền của vai trò có id trong role_ids.
    violation: kiểm tra cấp quyền cho thành viên cho kết quả khác.
    source: [FR2.2]
  - id: BR2.10
    statement: `AuthService.mark_email_verified` không commit; `members.accept` vẫn commit sau khi hoàn tất các bước như hiện tại. `AuthService.account_exists` chỉ đọc.
    category: constraint
    applies_to: members/service.py (accept, preview), AuthService
    trigger: chấp nhận lời mời, xem trước lời mời
    logic: IF mark_email_verified được gọi trong accept THEN việc đánh dấu và việc chấp nhận lời mời cùng nằm trong một giao dịch.
    violation: email đã đánh dấu xác minh dù lời mời không được chấp nhận hoặc ngược lại.
    source: [FR2.2]

  # --- Nhóm 3: Principal và common/dependencies (FR3) ---
  - id: BR3.1
    statement: Kiểu `Principal` (id, family_id, name, email, is_superuser; bất biến) được định nghĩa ở `app/common/principal.py`. Mọi tệp trong modules import từ đó. `common/dependencies/auth.py` import lại tên này để dùng nội bộ, nên đường import cũ trong test vẫn hoạt động.
    category: constraint
    applies_to: modules/**/*.py, common/dependencies/auth.py
    trigger: dời Principal
    logic: IF một tệp trong modules cần Principal THEN import từ app.common.principal.
    violation: modules phụ thuộc vào tệp lắp ghép common/dependencies/auth.py.
    source: [FR3.1]
  - id: BR3.2
    statement: `AuthService.session_principal(user_id, family_id)` trả `Principal` khi người dùng tồn tại, đang hoạt động và phiên còn sống; ngược lại trả rỗng. Dependency ánh xạ kết quả rỗng thành 401 `session_revoked`.
    category: authorization
    applies_to: AuthService, common/dependencies/auth.py (_authenticate)
    trigger: mỗi yêu cầu có token
    logic: IF người dùng không có, không hoạt động, hoặc phiên không còn sống THEN 401 session_revoked; ELSE trả Principal với cùng các trường như trước.
    violation: người dùng đã đăng xuất vẫn xác thực được, hoặc ngược lại.
    source: [FR3.2]
  - id: BR3.3
    statement: Thứ tự xác thực không đổi. Đọc token (header Bearer thắng cookie), kiểm tra CSRF (Origin và Sec-Fetch-Site) với cookie ở phương thức thay đổi trạng thái, rồi giải mã token, rồi tra Principal. Kiểm tra CSRF chạy trước giải mã, nên yêu cầu khác nguồn mang token sai vẫn nhận lỗi CSRF như hiện tại. Hành vi của `optional_user` cho cookie hết hạn (coi như chưa đăng nhập) giữ nguyên.
    category: authorization
    applies_to: common/dependencies/auth.py
    trigger: mỗi yêu cầu
    logic: IF token đến từ cookie và phương thức không an toàn THEN require_same_origin chạy trước khi giải mã token và trước khi tra người dùng.
    violation: lỗ hổng CSRF hoặc đổi mã lỗi; test auth và security thất bại.
    source: [FR3.2]
  - id: BR3.4
    statement: Phần `common/dependencies` còn import module nền tảng là lớp lắp ghép, chỉ gồm `auth.service` (từ auth.py), `workspaces.service` và `workspaces.schemas` (từ workspace.py, organization.py). Đây là ngoại lệ chính thức, ghi bằng `ignore_imports` có chú thích lý do; không mở rộng sang module khác.
    category: policy
    applies_to: common/dependencies/{auth,workspace,organization}.py
    trigger: thêm import từ common sang modules
    logic: IF common có import tới một module mà không nằm trong danh sách ngoại lệ THEN vi phạm.
    violation: kiểm tra ranh giới thất bại (BR4.1, BR4.2).
    source: [FR3.3]

  # --- Nhóm 4: kiểm tra ranh giới backend (FR4) ---
  - id: BR4.1
    statement: Cấu hình `import-linter` trong backend/pyproject.toml gồm contract `layers` trên các module `app.modules.*` theo thứ tự cố định từ trên xuống, members, shares, conversations, ai, files, folders, organizations, auth, authorization, llm, users, workspaces. Module trên được import module dưới, không được ngược lại.
    category: constraint
    applies_to: backend/src/app/modules/**
    trigger: chạy lint-imports
    logic: IF một import (kể cả gián tiếp) đi từ module dưới lên module trên THEN contract thất bại. Cạnh hợp lệ theo chiều ngược phải đổi thứ tự có chủ đích trong cấu hình.
    violation: lint-imports thoát khác 0; CI đỏ.
    source: [FR1.3, FR4.1]
  - id: BR4.2
    statement: Với mỗi module M trong 11 module có tệp `repository.py` (tất cả trừ `ai`, module này không có repository) có một contract cấm các module còn lại import trực tiếp `app.modules.M.repository` (không tính import gián tiếp qua service của M, vốn hợp lệ). Module `ai` không cần contract loại này.
    category: constraint
    applies_to: backend/src/app/modules/**
    trigger: chạy lint-imports
    logic: IF module X khác M import trực tiếp app.modules.M.repository THEN contract thất bại; import gián tiếp qua M.service thì cho phép.
    violation: lint-imports thoát khác 0.
    source: [FR4.1, FR2.1]
  - id: BR4.3
    statement: Một lệnh duy nhất, `uv run lint-imports` chạy từ thư mục backend, thực thi toàn bộ contract. Thoát 0 khi đạt; khi vi phạm thoát khác 0 và thông báo nêu contract cùng chuỗi import (tệp và dòng).
    category: constraint
    applies_to: backend/
    trigger: chạy cục bộ hoặc trong CI
    logic: IF toàn bộ contract đạt THEN mã thoát là 0; ELSE khác 0 kèm chuỗi import vi phạm.
    violation: không có phản hồi rõ ràng cho người phát triển (NFR5).
    source: [FR4.2]
  - id: BR4.4
    statement: Trước khi coi là xong, tái hiện từng loại vi phạm trên bản mã thử (không commit) và xác nhận lệnh thất bại. Một câu import repository chéo module, một import đi ngược thứ tự lớp (chu trình mới), và một câu import từ `app.common` (ngoài các tệp trong danh sách ngoại lệ) tới một module.
    category: validation
    applies_to: quy trình nghiệm thu của Code Generation
    trigger: sau khi thêm cấu hình
    logic: IF lệnh vẫn thoát 0 trên mã vi phạm THEN cấu hình chưa đủ chặt.
    violation: kiểm tra ranh giới không bảo vệ được thứ nó hứa.
    source: [FR4.2]
  - id: BR4.5
    statement: Cả hai pipeline CI chạy `uv run lint-imports` sau `pyrefly check` ở job backend và làm job đỏ khi thất bại: `.github/workflows/ci.yml` (thêm một bước `run`) và `.gitlab-ci.yml` (thêm vào chuỗi `bash -c` của job backend).
    category: constraint
    applies_to: .github/workflows/ci.yml, .gitlab-ci.yml
    trigger: đẩy mã hoặc mở yêu cầu hợp nhất
    logic: IF một trong hai pipeline không chạy lint-imports THEN vi phạm có thể hợp nhất qua pipeline đó.
    violation: kiểm tra ranh giới không chặn được hợp nhất ở pipeline còn lại.
    source: [FR4.3]
  - id: BR4.6
    statement: Danh sách ngoại lệ trong cấu hình chỉ gồm ngoại lệ chính thức ở BR3.4 (các cạnh từ `app.common.dependencies` tới service và schemas của `auth` và `workspaces`). Cạnh `auth.py` tới `auth.service` cần cho cả contract `layers` (vì đường `workspaces.router`, qua `common.dependencies.auth`, tới `auth.service` là một import gián tiếp đi ngược lên) và contract của `app.common` (BR4.9); các cạnh tới `workspaces` chỉ cần cho contract của `app.common` (chúng chỉ đi xuống nên `layers` không chặn). Không có ngoại lệ tạm cho vi phạm hiện có.
    category: policy
    applies_to: cấu hình import-linter
    trigger: thêm mục vào ignore_imports
    logic: IF một mục ngoại lệ không phải một trong các cạnh ở BR3.4 THEN bị từ chối khi review.
    violation: ngoại lệ tạm tồn tại lâu, trái Q4 A.
    source: [FR3.3, FR4.1]
  - id: BR4.7
    statement: `import-linter` được thêm vào nhóm dependency phát triển trong backend/pyproject.toml và `uv.lock` được cập nhật (uv lock) cùng một lần thay đổi.
    category: constraint
    applies_to: backend/pyproject.toml, backend/uv.lock
    trigger: thêm công cụ
    logic: IF pyproject và uv.lock lệch nhau THEN `uv sync --frozen` trong CI thất bại.
    violation: CI đỏ ở bước cài đặt.
    source: [FR4.1]
  - id: BR4.8
    statement: Thứ tự lớp ở BR4.1 được kiểm bằng cách chạy công cụ. Nếu công cụ báo một cạnh ngược không có trong bảng phụ thuộc của architecture.md thì coi đó là phát hiện, báo lại cho người dùng và quyết định cùng nhau, không tự đảo thứ tự. Khả năng của công cụ (loại contract, ký tự đại diện, ignore_imports) cũng được kiểm ở đây; nếu không đủ, dùng công cụ tương đương và báo lại.
    category: validation
    applies_to: Code Generation
    trigger: lần chạy đầu của lint-imports
    logic: IF lint-imports báo vi phạm ngoài danh sách đã biết THEN dừng và báo; ELSE tiếp tục.
    violation: thứ tự lớp sai được hợp thức hóa im lặng.
    source: [FR4.1]
  - id: BR4.9
    statement: Có một contract cấm `app.common` import trực tiếp bất kỳ module nào dưới `app.modules`, trừ các cạnh trong danh sách ngoại lệ chính thức ở BR3.4 và BR4.6. Contract này chỉ xét import trực tiếp.
    category: constraint
    applies_to: backend/src/app/common/**
    trigger: chạy lint-imports
    logic: IF một tệp dưới app.common (không phải ba tệp của lớp lắp ghép common/dependencies/{auth,workspace,organization}.py với đúng các cạnh đã liệt kê) có câu import app.modules THEN contract thất bại.
    violation: lint-imports thoát khác 0; CI đỏ. Quy tắc dự án `backend/AGENTS.md:1087` (common không import module feature) chỉ còn là quy ước nếu thiếu contract này.
    source: [FR4.1]

  # --- Nhóm 5: kiểm tra ranh giới frontend (FR5) ---
  - id: BR5.1
    statement: `frontend/eslint.config.mjs` có rule `no-restricted-imports` cấm đường dẫn sâu `@/features/<tên>/...` ngoài `index.ts`, ngoại trừ `@/features/auth/server`. Với tệp nằm trong chính feature đó, đường dẫn sâu vào feature của nó vẫn được phép.
    category: constraint
    applies_to: frontend/src/** (trừ src/generated)
    trigger: chạy pnpm lint
    logic: IF một tệp ngoài feature F import `@/features/F/<đường dẫn sâu>` (khác `@/features/auth/server`) THEN lỗi lint.
    violation: pnpm lint thất bại; CI đỏ ở cả hai pipeline.
    source: [FR5.1]
  - id: BR5.2
    statement: Những thứ cần dùng từ ngoài feature được export qua `index.ts` tương ứng, đều là module thuần, an toàn cho cả server component. Cần thêm, `sessionKey` (auth), kiểu `WorkspaceList` (workspaces; `workspaceKeys` đã có), `chatKeys` (chat), `getSharedConversation` và `shareKey` (shares).
    category: constraint
    applies_to: features/{auth,workspaces,chat,shares}/index.ts
    trigger: chuyển nơi gọi sang đường import qua index.ts
    logic: IF một ký hiệu được export qua index.ts THEN nó không được kéo theo mã chỉ chạy phía client trong lúc server component đánh giá.
    violation: lỗi build hoặc lỗi hydrate.
    source: [FR5.2]
  - id: BR5.3
    statement: `@/features/auth/server` là đường dẫn sâu duy nhất được phép vì tệp có `import "server-only"` nên không thể nằm trong `index.ts` dùng phía client.
    category: policy
    applies_to: frontend/src/features/auth/server.ts và nơi import nó
    trigger: thêm import tới features/auth/server
    logic: IF nơi import là server component hoặc mã phía server THEN cho phép; việc dùng ở client component bị `server-only` chặn lúc build.
    violation: lỗi build.
    source: [FR5.1]
  - id: BR5.4
    statement: 6 dòng vi phạm hiện có chuyển sang đường import qua index.ts. `app/(app)/layout.tsx:8` dùng `@/features/auth`, `app/(app)/layout.tsx:12` dùng `@/features/workspaces`, `app/(app)/c/[conversationId]/page.tsx:5` dùng `@/features/chat`, `app/(public)/s/[token]/page.tsx:6,7` dùng `@/features/shares`, `features/auth/server.ts:7` dùng `@/features/workspaces` (import kiểu). Dòng `app/(app)/layout.tsx:7` giữ nguyên (BR5.3).
    category: constraint
    applies_to: 4 tệp nơi gọi
    trigger: sửa vi phạm
    logic: IF lint chạy trên cây mã sau sửa THEN không còn lỗi từ BR5.1.
    violation: pnpm lint thất bại.
    source: [FR5.2]
  - id: BR5.5
    statement: Nghiệm thu frontend gồm `pnpm lint`, `pnpm typecheck`, `pnpm test`, `pnpm build` và `pnpm e2e` đều đạt, và một import sâu được thêm tạm vào tệp ngoài feature (không commit) làm lint báo lỗi nêu tệp và dòng.
    category: validation
    applies_to: quy trình nghiệm thu của Code Generation
    trigger: sau khi sửa frontend
    logic: IF lint vẫn im lặng trên import sâu thử nghiệm THEN rule chưa đúng.
    violation: kiểm tra ranh giới frontend không chặn được thứ nó hứa.
    source: [FR5.3]
  - id: BR5.6
    statement: Hai pipeline CI đã chạy `pnpm lint` ở job frontend, nên rule mới tự áp dụng và không cần sửa cấu hình CI ở phía frontend.
    category: constraint
    applies_to: .github/workflows/ci.yml, .gitlab-ci.yml
    trigger: thêm rule ESLint
    logic: IF pnpm lint chạy trong cả hai pipeline THEN vi phạm làm cả hai đỏ.
    violation: không có (đã thỏa sẵn).
    source: [FR5.3]

  # --- Nhóm 6: giữ nguyên hành vi (FR6) ---
  - id: BR6.1
    statement: Lấy mốc test trước khi đổi mã và so sánh sau khi đổi, trong cùng một môi trường tương đương CI. Backend, `uv run pytest -q` với PostgreSQL 18 (initdb và pg_ctl trên PATH) và dbmate; frontend, `pnpm lint`, `pnpm typecheck`, `pnpm test`, `pnpm build`. Ghi số test đạt, hỏng, bỏ qua và độ phủ vào ghi chú mốc trong kế hoạch Code Generation.
    category: validation
    applies_to: Code Generation, Build and Test
    trigger: trước thay đổi mã đầu tiên và sau thay đổi cuối
    logic: IF một test từ đạt chuyển sang hỏng THEN đó là hồi quy và phải sửa trước khi đi tiếp.
    violation: hồi quy không được phát hiện (NFR1).
    source: [FR6.1]
  - id: BR6.2
    statement: Không xóa hoặc làm yếu test để vượt qua. Test cần cập nhật theo vị trí mới giữ nguyên ý nghĩa kiểm tra và ngưỡng chất lượng đã có (độ phủ, rule lint) không bị hạ.
    category: constraint
    applies_to: backend/tests/**, frontend/src/**/*.test.*
    trigger: cập nhật test
    logic: IF một assertion bị bỏ hoặc nới THEN cần lý do ghi lại và sự đồng ý của người dùng.
    violation: chất lượng bị hạ để vượt qua, trái org.md (Testing Posture).
    source: [FR6.2]
  - id: BR6.3
    statement: Rà soát test trước khi sửa. Hiện tại chỉ có `backend/tests/api/tools/conftest.py` patch tên nội bộ (`turns.SPECS_BY_NAME`, `chat.TOOLS`), thuộc về thành phần không đổi chỗ; ba test import repository (`test_pause_resume.py`, `test_model_input.py`, `test_conversation_privacy.py`) và `test_operations.py` import `Principal` từ đường cũ vẫn hợp lệ vì nằm ngoài phạm vi kiểm tra ranh giới (BR4.2) và nhờ BR3.1. Cần xác nhận lại bằng cách chạy bộ test, không dựa trên ước đoán.
    category: validation
    applies_to: backend/tests/**
    trigger: trước và sau refactor
    logic: IF một test hỏng sau refactor THEN xác định có phải do import hay patch trỏ tới tên đã đổi và sửa trỏ cho đúng.
    violation: test hỏng vì lý do không liên quan hành vi.
    source: [FR6.2]

  # --- Nhóm 7: ghi quyết định ranh giới (FR7) ---
  - id: BR7.1
    statement: Cập nhật `backend/AGENTS.md` mục 6 và `frontend/AGENTS.md` mục 7 cho khớp với cấu hình kiểm tra: nêu các contract, thứ tự lớp, ngoại lệ chính thức (BR3.4 và `@/features/auth/server`) và lệnh chạy cục bộ (`uv run lint-imports`, `pnpm lint`).
    category: policy
    applies_to: backend/AGENTS.md, frontend/AGENTS.md
    trigger: sau khi cấu hình kiểm tra được xác nhận chạy đúng
    logic: IF cấu hình thay đổi THEN tài liệu thay đổi cùng lần.
    violation: tài liệu quy chuẩn lệch với công cụ ép buộc.
    source: [FR7.1]
```

## Tóm tắt quy tắc

| Nhóm | Quy tắc | Nội dung chính | Nguồn |
|---|---|---|---|
| Tải tệp | BR1.1 đến BR1.5 | `files` không import `conversations`; endpoint chuyển sang router `Files` trong `conversations`; giữ mã lỗi, quyền và OpenAPI | FR1.1 đến FR1.4 |
| Import repository | BR2.1 đến BR2.10 | Chỉ qua service công khai; cùng phiên và giao dịch; giữ thứ tự và luật của luồng sao chép | FR2.1 đến FR2.3 |
| Principal | BR3.1 đến BR3.4 | `Principal` ra `app/common/principal.py`; dựng qua `AuthService`; ngoại lệ lớp lắp ghép | FR3.1 đến FR3.3 |
| Kiểm tra backend | BR4.1 đến BR4.9 | `layers`, cấm import repository trực tiếp (11 module có repository), contract cho `app.common`; một lệnh; cả hai CI; ngoại lệ chính thức duy nhất | FR1.3, FR2.1, FR3.3, FR4.1 đến FR4.3 |
| Kiểm tra frontend | BR5.1 đến BR5.6 | `no-restricted-imports` cấm đường dẫn sâu; export qua `index.ts`; sửa 6 dòng | FR5.1 đến FR5.3 |
| An toàn refactor | BR6.1 đến BR6.3 | Mốc test cùng môi trường; không làm yếu test | FR6.1, FR6.2 |
| Tài liệu | BR7.1 | Cập nhật AGENTS.md cho khớp công cụ | FR7.1 |
