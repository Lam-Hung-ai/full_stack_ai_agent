# Mô hình thực thể: gỡ vòng phụ thuộc và thêm kiểm tra ranh giới

Refactor không thêm bảng cơ sở dữ liệu và không đổi lược đồ (ràng buộc ở `requirements.md`). "Thực thể" ở đây là các phần tử thiết kế mà refactor tạo ra hoặc di chuyển: module và lớp của nó, thao tác công khai mới trên service, giá trị trung lập truyền giữa module, quy tắc kiểm tra ranh giới và ngoại lệ chính thức. Bảng và aggregate hiện có của từng module giữ nguyên chủ sở hữu.

```yaml
entities:
  - name: Module
    description: Một module nghiệp vụ hoặc nền tảng dưới backend/src/app/modules, sở hữu aggregate và bảng của riêng nó. Có một vị trí cố định trong thứ tự lớp.
    attributes:
      - { name: name, type: string, required: true, unique: true, allowed_values: [members, shares, conversations, ai, files, folders, organizations, auth, authorization, llm, users, workspaces] }
      - { name: layer_index, type: integer, required: true, unique: true, min: 1, max: 12, description: "1 là lớp trên cùng (members), 12 là lớp dưới cùng (workspaces)" }
      - { name: role, type: string, required: true, allowed_values: [domain, foundation] }
      - { name: public_surface, type: list, required: true, description: "Các tệp mà module khác được phép import: service và schemas (cùng policy, tree hoặc catalog đã được import hiện nay, xem giả định A4 trong requirements)" }
      - { name: private_surface, type: list, required: true, description: "Tệp repository; không module nào khác được import trực tiếp" }
    constraints:
      - "Module ở layer_index nhỏ hơn được import module có layer_index lớn hơn, không được ngược lại (BR4.1)"
      - "Không module nào import trực tiếp repository của module khác (BR2.1, BR4.2)"
    relationships:
      - { to: PublicOperation, cardinality: "1..n", direction: "Module sở hữu nhiều PublicOperation" }
      - { to: BoundaryContract, cardinality: "n..n", direction: "nhiều contract kiểm tra một module" }

  - name: PublicOperation
    description: Một thao tác công khai trên service của module sở hữu dữ liệu, thay cho một lời gọi repository chéo module (hoặc, với F5, thay cho thao tác tải tệp có kiểm quyền). Có 14 thao tác, liệt kê trong bảng bên dưới.
    attributes:
      - { name: id, type: string, required: true, unique: true, allowed_values: [F1, F2, F3, F4, F5, C1, C2, C3, WS1, WS2, A1, A2, A3, Z1] }
      - { name: owner_module, type: reference, required: true, references: Module }
      - { name: service_method, type: string, required: true, description: "Tên method trên service của module sở hữu" }
      - { name: kind, type: string, required: true, allowed_values: [read, write] }
      - { name: replaces, type: list, required: true, description: "Lời gọi repository chéo module bị thay (tệp và dòng)" }
      - { name: transaction_rule, type: string, required: true, default: "dùng phiên của nơi gọi, không commit (BR2.3)" }
      - { name: precondition, type: string, required: false, description: "Điều kiện nơi gọi phải bảo đảm trước (ví dụ F5, C3)" }
    constraints:
      - "Mọi thao tác dùng AsyncSession đã truyền cho service khi khởi tạo; không mở phiên mới, không commit (BR2.3)"
      - "Thao tác thay thế không nới lỏng kiểm quyền hay phạm vi tenant (BR2.4)"

  - name: CopiedTurn
    description: Giá trị trung lập mô tả một lượt cần chèn khi sao chép hội thoại. `shares` dựng nó từ snapshot; `conversations` chèn nó. Định nghĩa trong schemas của conversations.
    attributes:
      - { name: id, type: uuid, required: true, unique: true, description: "id lượt mới" }
      - { name: parent_id, type: uuid, required: false, references: CopiedTurn, description: "id lượt cha mới; rỗng ở lượt gốc" }
      - { name: role, type: string, required: true, allowed_values: [user, assistant] }
      - { name: status, type: string, required: true, description: "trạng thái cuối của lượt sau khi sao chép" }
      - { name: content, type: json, required: true, description: "nội dung lượt đã được remap id (remap_bundle)" }
      - { name: file_ids, type: list, required: true, default: "[]", description: "id tệp mới cần liên kết với lượt này" }
    constraints:
      - "Danh sách CopiedTurn được truyền theo thứ tự cha trước con (BR2.7)"
      - "Lượt có file_ids không rỗng được chèn pending rồi liên kết rồi đặt status cuối (BR2.6)"
    relationships:
      - { to: CopiedTurn, cardinality: "0..1", direction: "mỗi lượt có tối đa một cha" }

  - name: CopySource
    description: Giá trị trung lập mô tả tệp nguồn khi sao chép một tệp sang không gian đích (đối số của F4). `shares` dựng nó từ dòng snapshot; `files` không biết hình dạng dòng truy vấn của shares. Định nghĩa trong schemas của files.
    attributes:
      - { name: bucket, type: string, required: true }
      - { name: original_name, type: string, required: true }
      - { name: content_type, type: string, required: true }
      - { name: size_bytes, type: integer, required: true, min: 0 }
      - { name: checksum_sha256, type: string, required: true }
    constraints:
      - "Tệp mới luôn ở chế độ private và có khóa đối tượng tính bởi file_key(workspace_id, file_id) bên trong files (BR2.7)"

  - name: Principal
    description: Người dùng đã xác thực của một yêu cầu. Giá trị bất biến, chuyển từ common/dependencies/auth.py sang app/common/principal.py.
    attributes:
      - { name: id, type: uuid, required: true }
      - { name: family_id, type: uuid, required: true, description: "gia đình token của phiên" }
      - { name: name, type: string, required: true }
      - { name: email, type: string, required: true }
      - { name: is_superuser, type: boolean, required: true }
    constraints:
      - "Không mang workspace; workspace được xác định theo yêu cầu hoặc theo tài nguyên"
      - "Không import module nào (BR3.1)"

  - name: BoundaryContract
    description: Một contract của import-linter trong backend/pyproject.toml.
    attributes:
      - { name: id, type: string, required: true, unique: true }
      - { name: type, type: string, required: true, allowed_values: [layers, forbidden] }
      - { name: scope, type: string, required: true, description: "app.modules.* (layers, forbidden repository) hoặc app.common (không import module)" }
      - { name: allow_indirect_imports, type: boolean, required: true, description: "true với contract cấm import repository trực tiếp (BR4.2); layers mặc định kiểm cả import gián tiếp" }
      - { name: ignore_imports, type: list, required: false, description: "chỉ gồm BoundaryException của backend (BR4.6)" }
    constraints:
      - "Toàn bộ contract chạy bằng một lệnh uv run lint-imports (BR4.3)"
      - "Contract chỉ áp dụng cho backend/src/app; tests và app.tools nằm ngoài (giả định A2)"
    relationships:
      - { to: Module, cardinality: "n..n", direction: "contract kiểm tra các module" }
      - { to: BoundaryException, cardinality: "0..n", direction: "contract có thể mang ngoại lệ chính thức" }

  - name: BoundaryException
    description: Một ngoại lệ chính thức, có lý do, của kiểm tra ranh giới. Không có ngoại lệ tạm.
    attributes:
      - { name: id, type: string, required: true, unique: true }
      - { name: side, type: string, required: true, allowed_values: [backend, frontend] }
      - { name: from, type: string, required: true, description: "nơi import, ví dụ app.common.dependencies.auth" }
      - { name: to, type: string, required: true, description: "đích import, ví dụ app.modules.auth.service" }
      - { name: reason, type: string, required: true }
    constraints:
      - "Danh sách đầy đủ gồm đúng 6 mục: năm cạnh backend theo từng tệp (BR3.4) và một mục frontend (BR5.3)"
      - "Mục mới phải được duyệt khi review; không thêm mục tạm cho vi phạm hiện có (BR4.6)"

  - name: FrontendBoundaryRule
    description: Cấu hình ESLint cấm import sâu vào feature ngoài index.ts.
    attributes:
      - { name: forbidden_pattern, type: string, required: true, default: "@/features/*/*" }
      - { name: allowed_exceptions, type: list, required: true, default: "[@/features/auth/server]" }
      - { name: applies_to, type: string, required: true, description: "frontend/src/** trừ src/generated" }
      - { name: own_feature_allowed, type: boolean, required: true, default: true, description: "tệp trong feature F được import sâu vào chính F" }
    constraints:
      - "Chạy trong pnpm lint, nên cả hai pipeline CI đều chạy (BR5.6)"
    relationships:
      - { to: BarrelExport, cardinality: "1..n", direction: "rule bắt buộc dùng barrel" }

  - name: BarrelExport
    description: Một ký hiệu được export qua index.ts của feature để nơi ngoài feature dùng thay cho đường dẫn sâu.
    attributes:
      - { name: feature, type: string, required: true, allowed_values: [auth, workspaces, chat, shares] }
      - { name: symbol, type: string, required: true, allowed_values: [sessionKey, WorkspaceList, chatKeys, getSharedConversation, shareKey] }
      - { name: kind, type: string, required: true, allowed_values: [value, type] }
      - { name: server_safe, type: boolean, required: true, default: true, description: "module thuần, không kéo mã chỉ chạy phía client (BR5.2)" }
    constraints:
      - "Mỗi ký hiệu được export đúng một lần qua index.ts của feature sở hữu (không export *, theo frontend/AGENTS.md mục 7)"
```

## Tóm tắt thực thể

**Mười hai module và thứ tự lớp (trên xuống dưới):** `members`, `shares`, `conversations`, `ai`, `files`, `folders`, `organizations`, `auth`, `authorization`, `llm`, `users`, `workspaces`. Module nền tảng (`auth`, `users`, `workspaces`, `organizations`, `members`, `authorization`) và module miền nằm xen kẽ trong thứ tự này vì thứ tự suy ra từ các cạnh import thực tế chứ không từ vai trò.

**Mười bốn thao tác công khai mới (PublicOperation):**

| Id | Module | Method | Loại | Thay cho |
|---|---|---|---|---|
| F1 | files | `FileService.link_to_turn(turn_id, file_ids)` | ghi | `FileRepository.link` ở `conversations/turns.py:417` (và trong luồng sao chép) |
| F2 | files | `FileService.links_of(conversation_id)` | đọc | `FileRepository.links_of` ở `conversations/export.py:80` và `shares/service.py` (_fill) |
| F3 | files | `FileService.private_by_ids(ids)` | đọc | `FileRepository.by_ids` ở `shares/service.py` (file_link) |
| F4 | files | `FileService.add_copy_of(source: CopySource, workspace_id, uploaded_by)` | ghi | `FileRepository.add` và `file_key` ở `shares/copies.py` |
| F5 | files | `FileService.conversation_file_link(conversation_id, file_id)` | đọc | `FileService.download` (bỏ phần kiểm quyền hội thoại, BR1.4) |
| C1 | conversations | `ConversationService.turn_tree(conversation_id)` | đọc | `TurnRepository.tree` ở `shares/service.py` (publish) |
| C2 | conversations | `ConversationService.create_copy_target(workspace_id, owner_user_id, title)` | ghi | `ConversationRepository.create` ở `shares/copies.py` |
| C3 | conversations | `ConversationService.write_copied_tree(conversation_id, owner_user_id, turns, current_turn_id)` | ghi | `TurnRepository.insert`, `set_status`, `FileRepository.link` và `ConversationRepository.update` ở `shares/copies.py` |
| WS1 | workspaces | `WorkspaceService.personal_workspace_id(user_id)` | đọc | `WorkspaceRepository.list_for_user` ở `shares/copies.py` |
| WS2 | workspaces | `WorkspaceService.organization_workspace_id(user_id, organization_id)` | đọc | `WorkspaceRepository.accessible_by_organization` ở `shares/copies.py` |
| A1 | auth | `AuthService.account_exists(email)` | đọc | `AuthRepository.user_by_email` ở `members/service.py` (preview) |
| A2 | auth | `AuthService.mark_email_verified(user_id)` | ghi | `AuthRepository.mark_email_verified` ở `members/service.py` (accept) |
| A3 | auth | `AuthService.session_principal(user_id, family_id)` | đọc | `AuthRepository.user_by_id` và `session_is_alive` ở `common/dependencies/auth.py` |
| Z1 | authorization | `AuthorizationService.permissions_of_roles(organization_id, role_ids)` | đọc | `AuthorizationRepository.roles` ở `members/service.py` (_permissions_of_roles) |

**Sáu ngoại lệ chính thức (BoundaryException):** năm cạnh backend từ lớp lắp ghép `common/dependencies` tới module nền tảng, tính theo từng tệp (`auth.py` tới `app.modules.auth.service`; `workspace.py` tới `app.modules.workspaces.service` và `app.modules.workspaces.schemas`; `organization.py` tới `app.modules.workspaces.service` và `app.modules.workspaces.schemas`) và một cạnh frontend (`@/features/auth/server`). Danh sách cạnh backend được chốt chính xác khi chạy công cụ (BR4.8) và không được rộng hơn các cạnh này.

**Giá trị trung lập:** `CopiedTurn` (shares gửi, conversations nhận), `CopySource` (shares gửi, files nhận) và `Principal` (chuyển sang `app/common/principal.py`).

**Module không có repository:** `ai` không có tệp `repository.py`, nên không có contract cấm import repository cho `ai`; 11 module còn lại có (BR4.2).
