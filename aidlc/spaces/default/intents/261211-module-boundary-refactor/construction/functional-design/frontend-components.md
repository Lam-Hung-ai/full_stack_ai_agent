# Thiết kế frontend: ranh giới feature và rule ESLint

Refactor không thêm hay đổi component, props, state, biểu mẫu hay điểm gọi API. Phần frontend chỉ gồm hai việc: cho các feature một bề mặt công khai đủ dùng qua `index.ts`, và thêm rule ESLint để ép bề mặt đó (FR5.1 đến FR5.3; BR5.1 đến BR5.6).

## Phân cấp component, props, state, biểu mẫu, API

- Phân cấp component: không đổi.
- Props và state: không đổi.
- Quy tắc xác thực biểu mẫu: không đổi (Zod ở frontend, Pydantic ở backend vẫn giữ).
- Điểm gọi API: không đổi. Client Orval trong `src/generated/api` giữ nguyên nội dung, vì endpoint tải tệp được dời ở backend vẫn giữ `operationId` `files_download_file` (BR1.5).

## Bề mặt công khai cần bổ sung (BarrelExport)

| Feature | Ký hiệu thêm vào `index.ts` | Loại | Nguồn hiện tại | Dùng ở |
|---|---|---|---|---|
| `auth` | `sessionKey` | giá trị | `features/auth/utils/session-key.ts` | `app/(app)/layout.tsx:8` |
| `workspaces` | `WorkspaceList` | kiểu | `features/workspaces/types/workspace.types.ts` | `features/auth/server.ts:7` (import kiểu) |
| `chat` | `chatKeys` | giá trị | `features/chat/utils/chat-keys.ts` | `app/(app)/c/[conversationId]/page.tsx:5` |
| `shares` | `getSharedConversation` | giá trị | `features/shares/api/shares-api.ts` | `app/(public)/s/[token]/page.tsx:6` |
| `shares` | `shareKey` | giá trị | `features/shares/utils/share-key.ts` | `app/(public)/s/[token]/page.tsx:7` |

`workspaceKeys` đã được `features/workspaces/index.ts` export, nên `app/(app)/layout.tsx:12` chỉ cần đổi đường import. Mỗi ký hiệu export riêng lẻ, không dùng `export *` (theo `frontend/AGENTS.md` mục 7). Các ký hiệu này đều nằm trong module thuần, không kéo mã chỉ chạy phía client (BR5.2).

## Thay đổi nơi gọi (6 dòng)

| Tệp:dòng | Từ | Sang |
|---|---|---|
| `app/(app)/layout.tsx:8` | `@/features/auth/utils/session-key` | `@/features/auth` |
| `app/(app)/layout.tsx:12` | `@/features/workspaces/utils/workspace-keys` | `@/features/workspaces` |
| `app/(app)/c/[conversationId]/page.tsx:5` | `@/features/chat/utils/chat-keys` | `@/features/chat` |
| `app/(public)/s/[token]/page.tsx:6` | `@/features/shares/api/shares-api` | `@/features/shares` |
| `app/(public)/s/[token]/page.tsx:7` | `@/features/shares/utils/share-key` | `@/features/shares` |
| `features/auth/server.ts:7` | `@/features/workspaces/types/workspace.types` | `@/features/workspaces` (import kiểu) |

Dòng `app/(app)/layout.tsx:7` (`@/features/auth/server`) giữ nguyên: tệp có `import "server-only"` nên không thể nằm trong `index.ts` mà client component dùng (BR5.3).

## Thiết kế rule ESLint

Cấu hình trong `frontend/eslint.config.mjs`, thêm các khối `no-restricted-imports` ở mức `error`, áp cho `src/**/*.{ts,tsx}` (`src/generated` đã bị loại bởi `globalIgnores`). Mô tả logic, không phải mã hoàn chỉnh:

```text
Khối 1, áp cho mọi tệp ngoài src/features/**:
  patterns: nhóm ["@/features/*/*", "!@/features/auth/server"]
  thông báo: chỉ import feature qua "@/features/<tên>" (index.ts)

Khối 2..7, mỗi khối áp cho src/features/<F>/**, với F lần lượt là
  admin, auth, chat, organizations, shares, workspaces:
  patterns: nhóm ["@/features/*/*", "!@/features/auth/server", "!@/features/<F>/*"]
  thông báo: như trên (tệp trong F được import sâu vào chính F)
```

Ghi chú thiết kế:

- Mẫu phủ định theo cú pháp gitignore của `no-restricted-imports`; cần kiểm bằng một import sâu thử nghiệm (BR5.5) trước khi coi là xong.
- Rule chỉ bắt đường dẫn bí danh `@/features/...`. Import tương đối đi xuyên feature (`../../<feature>/...`) không bị bắt; hiện chưa có trường hợp nào và không thuộc phạm vi lần này.
- Không cần sửa CI vì cả hai pipeline đã chạy `pnpm lint` ở job frontend (BR5.6).

## Nghiệm thu frontend

- `pnpm lint`, `pnpm typecheck`, `pnpm test`, `pnpm build` đều đạt.
- `pnpm e2e` đạt: build và e2e xác nhận server component import từ barrel không làm hỏng việc đánh giá phía server.
- Một import sâu thêm tạm vào tệp ngoài feature làm `pnpm lint` báo lỗi nêu tệp và dòng (không commit).
- `pnpm generate:api` không đổi nội dung `src/generated/api` (job `contract` trong CI).
