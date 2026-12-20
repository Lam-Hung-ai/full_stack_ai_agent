# Knowledge index

<!-- kg:generated:start, không sửa tay. MVP: chưa có generator (kg build ở P1). -->
Chưa có unit nào được duyệt.
<!-- kg:generated:end -->

## Bố cục

| Thư mục | Loại | Tiền tố ID |
| --- | --- | --- |
| `system/architecture/` | Architecture | `ARCH-` |
| `system/conventions/` | Convention | `CV-` |
| `cross-module/` | Cross-module | `XM-` |
| `modules/<m>/contracts/` | Contract | `CON-<M>-` |
| `modules/<m>/rules/` | Business rule | `BR-<M>-` |
| `modules/<m>/invariants/` | Invariant | `INV-<M>-` |
| `modules/<m>/patterns/`, `anti-patterns/` | Pattern | `PAT-<M>-`, `ANTI-<M>-` |
| `_archive/` | Unit đã bị supersede | |

Frontmatter theo `.agent/schemas/unit.schema.json` (schema 3). Unit chỉ vào đây qua PR có code owner
duyệt (`approval_ref`), và chỉ **effective** sau khi merge và người vận hành ghi
`ach kg-approve <ID> --pr <ref> --by <tên>` (event `KNOWLEDGE_APPROVAL_RECORDED` khớp digest trên nhánh chính).
`ach kg-check` chặn: sai schema, ID trùng, `enforced_by`/`behaviors`/`relationships` trỏ tới thứ không có,
`access_class: restricted` (pilot không có dữ liệu restricted), unit không có trong mục lục này.

Agent không ghi trực tiếp: executor ghi candidate vào handoff, retro và bootstrap ghi vào session của chúng;
mọi candidate nằm trong `runtime/` của ACH (không ở `.agent/candidates/`), người vận hành quyết định qua
`ach curate` chuyển thành check (ưu tiên), unit, hoặc bỏ.

Unit `retrieval.mode: mandatory`: host resolve lúc `ach freeze` theo `activation.paths` chồng `allowed_paths` của
node và ghi vào `/ach/feedback/context.md` của executor; selector không phải path (symbols, contracts, events,
behaviors) là `unknown`, người vận hành xác nhận bằng `--ack-unknown-units`.

Quy ước code chi tiết vẫn nằm ở `backend/AGENTS.md` và `frontend/AGENTS.md`.
