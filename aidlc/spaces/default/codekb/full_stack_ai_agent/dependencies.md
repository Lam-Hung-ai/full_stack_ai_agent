# Dependencies

## Phụ thuộc bên ngoài

Danh sách đầy đủ và ràng buộc phiên bản ở `technology-stack.md`. Điểm đáng chú ý: thư viện AI không pin (`>=`, khóa bằng `uv.lock`), `pymupdf==1.28.2` pin có lý do (`backend/pyproject.toml`); frontend dùng ràng buộc `^` trong `frontend/package.json`, riêng `next`, `react`, `react-dom` pin chính xác.

## Phụ thuộc giữa package trong repo

- `frontend` -> `backend` ở thời điểm sinh client: `generate:api` chạy `uv run --directory ../backend openapi` (`frontend/package.json`); job `contract` của CI so client commit với kết quả sinh.
- Không có workspace đa package: `frontend/pnpm-workspace.yaml` chỉ cấu hình pnpm, `backend` là một gói `agent-backend`.

## Phụ thuộc nội bộ giữa module backend

Bảng cạnh đầy đủ có bằng chứng tệp:dòng nằm ở `architecture.md`, mục "Đồ thị module backend"; không lặp lại ở đây. Tóm tắt dạng danh sách kề:

```text
auth           -> users, workspaces
authorization  -> workspaces
organizations  -> authorization, workspaces
folders        -> workspaces
conversations  -> ai, authorization, files, folders, llm, workspaces
files          -> authorization, conversations, workspaces      # chu trình với conversations
members        -> ai, auth, authorization, conversations, workspaces
shares         -> authorization, conversations, files, workspaces
ai             -> llm
users, workspaces, llm -> (không có)
common.dependencies -> auth, workspaces                          # lớp chung import module
```

Chu trình: `conversations` <-> `files` (`conversations/turns.py:50`, `files/service.py:29`). Cạnh `common.dependencies` <-> `auth`/`workspaces` là chu trình giữa lớp chung và module (`common/dependencies/auth.py:12`, `auth/router.py:3`). Bảy `service.py` (`conversations`, `files`, `folders`, `llm`, `members`, `organizations`, `shares`) import `app.common.dependencies.auth` (để lấy `Principal`), nên phụ thuộc gián tiếp vào `auth.repository`; `shares/copies.py:18` và `conversations/turns.py:18` cũng vậy. Công cụ kiểm ranh giới phải xử lý cạnh này (cho phép, hoặc dời `Principal` ra nơi không import `auth`).

## Phụ thuộc nội bộ giữa feature frontend

```text
admin          -> auth
auth           -> workspaces (chỉ kiểu, server.ts:7)
chat           -> workspaces
organizations  -> auth, workspaces
shares         -> auth, chat, workspaces
workspaces     -> (không có)
```

Không có chu trình giữa feature. `shares -> chat` (`features/shares/components/shared-chat-screen.tsx:11`, `features/shares/utils/branch.ts:1`) qua `index.ts` của `chat`. Các import đi vòng `index.ts` được liệt kê ở `architecture.md`.
