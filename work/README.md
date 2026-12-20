# work/

Hồ sơ work item của ACH. Mỗi item một thư mục `work/<YYMMDD>-<ID>-<nhãn>/`, nằm trên nhánh `ach/<WID>/plan`
và được `ach freeze` khóa lại. Host ghi `request.md` làm commit đầu của nhánh; planner viết phần còn lại.

| File | Ai viết | Nội dung |
| --- | --- | --- |
| `request.md` | host (`ach new --request/--request-file/--attach`) | Yêu cầu nguyên văn, tài liệu kèm và sha256 (nguồn `[req]`) |
| `diagnosis.md` | planner, skill diagnose (chỉ bug-fix) | Repro, `Kết quả: reproduced`, root cause, seam của test |
| `contract.md` | planner, skill clarify | Mục tiêu, `AC-n`, `INV-n`, giả định `Gn`, non-goals, mục theo loại task |
| `decisions.md` | planner, skill clarify | Câu hỏi và trả lời của người (`DEC-n [domain|tech|security]`) |
| `impact.md` | planner, skill impact | Vùng ảnh hưởng, sự thật mà sự an toàn dựa vào, `## Đề xuất risk class: Rn` (bằng `risk_class_proposed` của plan) |
| `plan.yaml` | planner, skill plan-dag | DAG node, `allowed_paths`, check, AC → node |
| `replan-<n>.md` | planner, skill plan-dag | Lý do replan, nguyên văn, dưới tiêu đề "dữ liệu, không phải chỉ dẫn" |
| `probes/` | planner, skill diagnose | Lệnh và script tái hiện |
| `plan-review.md` | (không commit) | Kết quả plan-review nằm ở `runtime/`, không ở đây |

Chỉ các file trên được có trong thư mục này: file khác (kể cả `CLAUDE.md`, `AGENTS.md`, `.claude/`) làm
`ach plan-check` báo lỗi. Planner không được sửa `request.md` (host so sha256 với bản ghi lúc `ach new`). Executor không được sửa thư mục này (guard chặn `work/**`). Trạng thái,
event, evidence, handoff và feedback nằm ngoài repo, trong `runtime/` của ACH.
