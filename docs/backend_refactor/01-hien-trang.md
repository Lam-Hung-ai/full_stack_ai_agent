# 01. Hiện trạng đã đo

Số liệu lấy từ commit `70e40c4` bằng cách phân tích AST toàn bộ import, phân tích câu lệnh ghi bảng, và chạy
Tach 0.35.3. Mã `H-xx` được dùng lại ở các file sau.

## Phần đã đúng, giữ nguyên

- Chia theo nghiệp vụ, mỗi module có `router`, `schemas`, `service`, `repository`.
- Service giữ transaction, repository không commit.
- Không gọi storage, model hay email khi đang mở transaction.
- Kiểm tra quyền nằm ở service, không chỉ ở HTTP.
- Checkpoint và trạng thái lượt chat được ghi trong cùng transaction.
- Migration SQL có phiên bản, có test chạy lại toàn bộ.

## Điểm lệch

| Mã | Điểm lệch | Vị trí | Quy tắc kit |
| --- | --- | --- | --- |
| H-01 | Vòng `conversations ↔ files` | `modules/files/service.py:29`, dùng ở dòng 184 | A03 |
| H-02 | `common` import module nghiệp vụ | `common/dependencies/{auth,workspace,organization}.py` | A06 |
| H-03 | `config` import ngược `common` | `config/security.py:19` | A06 |
| H-04 | Dùng repository của module khác | 6 file, xem bảng dưới | A03, A08 |
| H-05 | `member_role_assignments` có hai nơi ghi | `members/repository.py`, `authorization/repository.py` | A08 |
| H-06 | `users` không ghi bảng `users`; `auth` ghi | `modules/users/`, `modules/auth/repository.py` | A02, A08 |
| H-07 | `files` trộn kho file với đính kèm của chat | `files/{model_input,generated,repository,policy}.py` | A02 |
| H-08 | Tổ chức, thành viên, vai trò là một khối nhưng tách ba module | xem dưới | A02 |
| H-09 | Import module là tạo engine database và đọc cấu hình | `database/session.py:13` | Profile FastAPI §2, §3 |
| H-10 | Không đóng engine khi tắt app | `main.py`, hàm `lifespan` | A17 |
| H-11 | Logic nằm trong `__init__.py` | `ai/{agents,models,tools,skills}/__init__.py` | A04 |
| H-12 | Service lấy thẳng `SessionLocal` toàn cục | `members/service.py:21` | A11 |
| H-13 | Không có gì trong CI chặn các lỗi trên | `.github/workflows/ci.yml`, `.gitlab-ci.yml` | A18 |

`backend/AGENTS.md` đã cấm phụ thuộc vòng (§6) và cấm ghi qua repository của module khác (§34). Các vi phạm trên vẫn
lọt vì chỉ dựa vào người đọc.

### H-04: repository của module khác

| File | Repository mượn | Đọc hay ghi |
| --- | --- | --- |
| `common/dependencies/auth.py` | `AuthRepository` | Đọc |
| `conversations/export.py` | `FileRepository` | Đọc |
| `conversations/turns.py` | `FileRepository` | **Ghi** `turn_files` |
| `members/service.py` | `AuthRepository`, `AuthorizationRepository` | **Ghi** `users` |
| `shares/service.py` | `TurnRepository`, `FileRepository` | Đọc |
| `shares/copies.py` | `ConversationRepository`, `TurnRepository`, `FileRepository`, `WorkspaceRepository` | **Ghi** `conversations`, `turns`, `stored_files`, `turn_files` |

### H-08: vì sao tổ chức là một khối

- Trigger `check_organization_owner` kiểm tra `organization_members`, `member_role_assignments` và `organization_roles`
  cùng lúc để bảo đảm tổ chức luôn còn owner.
- Trigger `lock_organization_mutation` dùng chung một khóa theo tổ chức cho cả ba bảng.
- Trigger `provision_organization` tạo workspace, thành viên, vai trò và gán vai trò trong một lần.
- `MemberRepository` có bốn truy vấn thẳng vào bảng vai trò; `AuthorizationRepository` xóa bảng gán vai trò.
- Frontend đã gom tất cả vào một feature `organizations`.

### H-09: hệ quả thấy được

Khi không có `backend/.env`, chạy riêng `pytest tests/unit/test_ask_user.py` bị lỗi thiếu `DATABASE_URL` và `JWT_SECRET`,
dù test này không đụng database. Chuỗi import là: fixture rate limit → `common/dependencies/auth.py` →
`database/session.py` → đọc cấu hình và tạo engine. Sau refactor, test này chạy được mà không cần biến môi trường.

## Ghi nhận thêm

| Mã | Nội dung |
| --- | --- |
| G-01 | `ruff format --check` báo 7 file chưa đúng định dạng với ruff 0.17.6 đang khóa. CI không chạy lệnh này nên chưa ai thấy |
| G-02 | `AGENTS.md` ghi cả suite backend mất khoảng 25 phút. Đo được 3 phút 21 giây chạy tuần tự, 49 giây khi chia 7 nhóm song song (máy 12 nhân) |
| G-03 | `AuthorizationService.allowed_actions` và `AuthorizationRepository.member_actions` không có nơi gọi |
| G-04 | `docs/chat_development/hien-thi-lam-viec-agent.md` ghi lỗi giới hạn 5 tệp mỗi lượt có thể bị vượt khi model gọi song song. Refactor này không sửa và không làm nặng thêm |

## Lịch sử thay đổi nói gì

Chỉ có 25 commit chạm `backend/src/app/modules`, nên đây là dấu hiệu phụ:

- `conversations` có mặt trong 17 commit, 11 commit sửa riêng nó: khối này gắn kết, không nên tách.
- `files` có mặt trong 5 commit, 3 commit sửa cùng `conversations`: khớp với H-07.
- `authorization` có 2 commit, đều đi cùng `ai` (thêm quyền cho tool), không đi cùng `members`: khớp với việc giữ danh
  mục quyền riêng khỏi quản trị vai trò.
