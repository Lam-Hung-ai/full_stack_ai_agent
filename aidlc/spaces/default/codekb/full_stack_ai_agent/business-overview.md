# Business Overview

## Mục đích

`full_stack_ai_agent` là một ứng dụng chat với agent AI nhiều người dùng, nhiều tổ chức. Người dùng đăng nhập, trò chuyện với agent (có công cụ, tải tệp lên, tìm web, kỹ năng), chia sẻ hoặc sao chép cuộc trò chuyện, và quản trị tổ chức, thành viên, vai trò, mô hình LLM. Backend là FastAPI modular monolith dùng LangGraph qua giao thức AG-UI; frontend là Next.js (App Router, Feature-Based). Nguồn: `backend/pyproject.toml` (mô tả "Chat agent backend: FastAPI + LangGraph behind the AG-UI protocol"), `README.md`.

## Chức năng chính (theo module backend)

| Chức năng | Module | Ghi chú |
|---|---|---|
| Đăng ký, đăng nhập, phiên cookie, đặt lại mật khẩu | `auth`, `users` | cookie HttpOnly do backend giữ |
| Không gian làm việc (workspace) cá nhân và tổ chức | `workspaces`, `organizations` | tenant isolation theo `organization_id` |
| Thành viên, lời mời, vai trò, quyền | `members`, `authorization` | catalog quyền ở `authorization/catalog.py` |
| Cuộc trò chuyện, lượt hỏi/đáp, nhánh, tìm kiếm, xuất | `conversations`, `folders` | lượt chạy agent nằm ở `conversations/turns.py` |
| Tệp đính kèm, tệp do agent sinh | `files` | lưu trên object storage tương thích S3 |
| Chia sẻ công khai hoặc trong tổ chức, sao chép | `shares` | snapshot bất biến, job sao chép |
| Quản trị mô hình LLM và kết nối nhà cung cấp | `llm` | khóa API mã hóa (`llm/crypto.py`) |
| Chạy agent, công cụ, kỹ năng, quan sát | `ai` | LangGraph, checkpoint PostgreSQL, Langfuse, OpenTelemetry |

Danh sách thành phần và phụ thuộc: xem `component-inventory.md` và `architecture.md`.

## Liên quan đến intent `module-boundary-refactor`

Intent là một refactor: bỏ chu trình `conversations` <-> `files`, thay import `repository` của module khác bằng service công khai, thêm kiểm tra ranh giới tự động. Hành vi nghiệp vụ không đổi; bộ test hiện có (xem `code-quality-assessment.md`) phải xanh. Các quy tắc ranh giới do chính dự án định nghĩa ở `backend/AGENTS.md` mục 6 (dòng 304-388) và `frontend/AGENTS.md` mục 7 (dòng 452-476).

## Sources

- `README.md`, `backend/pyproject.toml`, `backend/AGENTS.md`, `frontend/AGENTS.md`
- `backend/src/app/main.py:92-106` (danh sách router)
