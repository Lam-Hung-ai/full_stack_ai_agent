# Nhật ký dự án phát triển chat

Nhật ký **dùng chung cho mọi sprint** của dự án phát triển chat ([kế hoạch](../ke-hoach-sprint.md)).

- File này giữ **dòng thời gian**: mỗi sự kiện của dự án ghi một dòng, trỏ tới chi tiết.
- Chi tiết nằm ở các file chuyên đề dưới đây.

| File | Ghi gì | Mã | Ai ghi |
| --- | --- | --- | --- |
| [thay-doi.md](./thay-doi.md) | Thay đổi phạm vi, thiết kế, API, schema, ID/event contract, lịch | `TD-xxx` | Người làm task gây ra thay đổi |
| [loi.md](./loi.md) | Lỗi: phát hiện khi rà soát, khi làm, khi kiểm thử, sau phát hành | `L-xx` | Người phát hiện |
| [quyet-dinh.md](./quyet-dinh.md) | Quyết định kiến trúc và sản phẩm (ADR rút gọn), câu hỏi chờ chốt | `QD-xx`, `Q-xx` | Người đề xuất; trạng thái "Chốt" chỉ khi người dùng (PO) đồng ý |
| [rui-ro.md](./rui-ro.md) | Rủi ro, nợ kỹ thuật đang theo dõi | `RR-xx` | Bất kỳ ai |

**Quan hệ với tài liệu thiết kế**
- Quyết định chi tiết vẫn nằm ở tài liệu thiết kế (`database-decisions.md`, `chat-agent-api-contract.md`, `conversation-message-run-id-decisions.md`…). Nhật ký chỉ ghi mã, tóm tắt và trỏ tới đó, không chép lại nội dung.
- Mã use case `C0x`, `D0x`, `T0x`, `O0x` ở [chat-use-cases-and-organization-access.md](../chat-use-cases-and-organization-access.md) là mã **của tài liệu use case**. Nhật ký trỏ tới chúng, không đánh số lại.

## Luật ghi

1. **Ghi khi phát sinh**, không dồn tới cuối sprint. Một dòng ở dòng thời gian, chi tiết ở file chuyên đề.
2. **Mỗi mục có**: ngày (dd/mm/yyyy), sprint, mã task (`CH-S<n>-<lớp>-<số>`), và commit hoặc MR nếu có.
3. **Chỉ thêm, không sửa lịch sử.**
   - Được cập nhật cột *Trạng thái* của lỗi, rủi ro và quyết định.
   - Nội dung đã ghi sai thì thêm mục mới, ghi "thay cho …".
4. **Mã tăng dần**, không dùng lại mã đã xoá: `TD-001`, `L-01`, `QD-01`, `Q-01`, `RR-01`.
5. **Liên kết hai chiều.** Task trong file sprint ghi mã nhật ký; mục nhật ký ghi mã task.
6. **Thay đổi làm lệch tài liệu thiết kế** trong `docs/chat_development/` hoặc `docs/database_decisions/` thì sửa luôn file đó trong cùng thay đổi và ghi `TD` kèm tên file đã sửa.
7. **Không ghi** mật khẩu, token, API key, nội dung chat thật của người dùng hay dữ liệu cá nhân. Cần ví dụ thì dùng dữ liệu demo.
8. **Câu hỏi `Q-xx` chặn sprint** phải được chốt trước ngày đầu sprint đó. Chưa chốt thì ghi `THAY ĐỔI` (dời task) ở dòng thời gian.

## Mức độ dùng chung

| Mức | Lỗi | Rủi ro |
| --- | --- | --- |
| **Nghiêm trọng** | Lộ chat riêng hoặc file cho người không có quyền, lẫn dữ liệu giữa workspace; chạy tool không có quyền; mất dữ liệu đã commit | Có thể chặn phát hành |
| **Cao** | Hai execution cùng chạy một assistant; mất partial đáng lẽ đã lưu ở terminal/pause; trạng thái message sai làm kẹt conversation; resume nhầm checkpoint | Có thể trễ sprint |
| **Trung bình** | Reconnect thiếu hoặc lặp nội dung; UI báo sai trạng thái (pending/running/requires_action/terminal); hiển thị chéo conversation | Cần theo dõi |
| **Thấp** | Hiển thị, chữ, tài liệu, bất nhất tên | Ghi nhận |

## Dòng thời gian

Định dạng: `dd/mm/yyyy | Sprint | Loại | Mã | Tóm tắt | Mã task / MR`.

Loại: `BẮT ĐẦU`, `KẾT THÚC`, `LỖI`, `SỬA`, `THAY ĐỔI`, `QUYẾT ĐỊNH`, `CÂU HỎI`, `RỦI RO`, `PHÁT HÀNH`.

| Ngày | Sprint | Loại | Mã | Tóm tắt | Task / MR |
| --- | --- | --- | --- | --- | --- |
| 29/10/2026 | — | QUYẾT ĐỊNH | QD-01 → QD-07 | Ghi nhận các quyết định đã chốt trong tài liệu thiết kế (database 1–4, ID, API, ChatAgent, không CopilotKit, bỏ dedup, checkpoint chỉ khi pause) | — |
| 29/10/2026 | — | LỖI | L-01 | Use case C04 ghi stop theo `messageId + runId`, trái quyết định ID | — |
| 29/10/2026 | — | SỬA | L-01, TD-001 | Bỏ `runId`/dedupe khỏi tài liệu use case | — |
| 29/10/2026 | — | THAY ĐỔI | TD-002 | Tạo `nhat-ky/`, `ke-hoach-sprint.md`, `sprints/` (mẫu) | — |
| 29/10/2026 | — | CÂU HỎI | Q-01 → Q-08 | Câu hỏi cần chốt trước khi bắt đầu code theo sprint | — |
| 29/10/2026 | — | RỦI RO | RR-01 → RR-09 | Rủi ro và giới hạn đã biết từ tài liệu thiết kế, cùng độ lệch AGENTS.md với code hiện tại | — |
| 29/10/2026 | — | QUYẾT ĐỊNH | QD-08 → QD-13, TD-004 | Người dùng đồng ý đề xuất Q-01, Q-02, Q-03, Q-04, Q-05, Q-07; auth theo mẫu hr-ai | — |
| 29/10/2026 | — | THAY ĐỔI | TD-003 | Rà phân bổ sprint: thêm S6 tổ chức và quyền, S2 thành lát dọc, quyền tool vào S3, vận hành vào S9; lịch dự kiến 02/11/2026 – 19/03/2027 | — |
| 29/10/2026 | — | CÂU HỎI | Q-06 | Đề xuất runner trong process cho S2, chờ người dùng chốt | — |
| 29/10/2026 | — | RỦI RO | RR-10, RR-11 | Runner trong process; access token hết hạn với stream | — |
| 29/10/2026 | — | QUYẾT ĐỊNH | QD-14, TD-005 | File S3 theo mẫu storage của hr-ai | — |
| 29/10/2026 | — | QUYẾT ĐỊNH | QD-15, QD-16 | Người dùng chốt runner trong process (Q-06); uỷ quyền quyết định nhỏ, tự commit mỗi sprint, chỉ test phần liên quan | — |
| 29/10/2026 | S0 | BẮT ĐẦU | — | Bắt đầu Sprint 0 trên nhánh `chat` | CH-S0-DOC-01 |
| 29/10/2026 | S0 | QUYẾT ĐỊNH | QD-17 | psycopg 3 cho cả SQLAlchemy và saver | CH-S0-BE-02 |
| 29/10/2026 | S0 | THAY ĐỔI | TD-006 | PostgreSQL dev bằng compose; chi tiết baseline và công cụ database | CH-S0-DB-01, BE-03 |
| 29/10/2026 | S0 | RỦI RO | RR-12 | Lỗi lint có sẵn trong component vendor | CH-S0-FE-01 |
| 29/10/2026 | S0 | KẾT THÚC | — | Xong 9/9 task; backend 8 test, frontend 14 test xanh | — |
| 29/10/2026 | S0 | PHÁT HÀNH | — | Commit Sprint 0 trên `chat` | `d8a6fc4` |
| 29/10/2026 | S1 | BẮT ĐẦU | — | Bắt đầu Sprint 1 | CH-S1-DOC-01 |
| 29/10/2026 | S1 | THAY ĐỔI | TD-007 | Route auth, users, workspaces; rewrite `/api/v1` qua Next | CH-S1-BE-02, FE-01 |
| 29/10/2026 | S1 | LỖI | L-02, L-03 | Phiên bị thu hồi ngay sau đăng nhập; id trùng giữa hai form | CH-S1-FE-02 |
| 29/10/2026 | S1 | QUYẾT ĐỊNH | QD-18 | Ân hạn 10 giây cho token refresh vừa xoay | CH-S1-BE-02 |
| 29/10/2026 | S1 | SỬA | L-02, L-03 | Bỏ abort signal khi xoay token, xóa thay vì reset query session; `useId` cho form | CH-S1-FE-02 |
| 29/10/2026 | S1 | KẾT THÚC | — | Xong 9/9 task; backend 28 test, frontend 29 test xanh; 5 kịch bản chạy thật đạt | — |
| 29/10/2026 | S1 | PHÁT HÀNH | — | Commit Sprint 1 trên `chat` | `69ea9aa` |
| 29/10/2026 | S2 | BẮT ĐẦU | — | Bắt đầu Sprint 2 | CH-S2-DOC-01 |
| 29/10/2026 | S2 | LỖI | L-04 | Baseline mất danh mục permission | CH-S2-BE-01 |
| 30/10/2026 | S2 | LỖI | L-05, L-06 | SSE bị gom qua proxy Next; reasoning cũ mở bung khi tải lại | CH-S2-FE-02 |
| 30/10/2026 | S2 | SỬA | L-04, L-05, L-06 | Danh mục permission trong code + `iam sync-permissions`; Next tắt compress; reasoning lịch sử đóng sẵn | CH-S2-BE-01, FE-02 |
| 30/10/2026 | S2 | QUYẾT ĐỊNH | QD-19 | Wire API chat: đường dẫn theo workspace, DTO snake_case, event `chat.assistant` | CH-S2-BE-04 |
| 30/10/2026 | S2 | THAY ĐỔI | TD-008 | Route conversation; gỡ `/agent`; tài liệu API cập nhật | CH-S2-BE-02 → BE-05 |
| 30/10/2026 | S2 | RỦI RO | RR-13, RR-14 | Proxy production buffer SSE; mở lại lượt đang chạy chỉ poll | — |
| 30/10/2026 | S2 | KẾT THÚC | — | Xong 9/9 task; backend 47 test, frontend 35 test xanh; 5 kịch bản chạy thật đạt | — |
| 30/10/2026 | S2 | PHÁT HÀNH | — | Commit Sprint 2 trên `chat` | `dc6ad48` |
| 30/10/2026 | S3 | BẮT ĐẦU | — | Bắt đầu Sprint 3 | CH-S3-DOC-01 |
| 30/10/2026 | S3 | LỖI | L-07, L-08 | Lượt chat treo khi dựng agent lỗi; stop làm UI báo mất kết nối | CH-S3-BE-05, BE-03 |
| 30/10/2026 | S3 | SỬA | L-07, L-08 | Dựng agent trong `try`, tập tool là `frozenset`; đóng span đang mở trước `RUN_FINISHED` | CH-S3-BE-03, BE-05 |
| 30/10/2026 | S3 | QUYẾT ĐỊNH | QD-20, QD-21 | Nhánh/stop/folder; registry và kiểm quyền tool | CH-S3-BE-01 → BE-05 |
| 30/10/2026 | S3 | THAY ĐỔI | TD-009 | Route edit/regenerate/stop, folder, bộ lọc sidebar, permission `tool.*`; tài liệu API cập nhật | CH-S3-BE-01 → FE-02, DOC-02 |
| 30/10/2026 | S3 | RỦI RO | RR-15 | Role tổ chức cũ không tự có grant tool mới | CH-S3-BE-05 |
| 30/10/2026 | S3 | KẾT THÚC | — | Xong 9/9 task; backend 66 test, frontend 38 test xanh; 5 kịch bản chạy thật đạt | — |
| 30/10/2026 | S3 | PHÁT HÀNH | — | Commit Sprint 3 trên `chat` | `ef8a519` |
| 30/10/2026 | S4 | BẮT ĐẦU | — | Bắt đầu Sprint 4 | CH-S4-DOC-01 |
| 30/10/2026 | S4 | LỖI | L-09 | SDK chặn lần trả lời sau khi pause | CH-S4-FE-01 |
| 30/10/2026 | S4 | SỬA | L-09 | `ChatAgent` xoá `pendingInterrupts`, chuyển `resume` vào input | CH-S4-FE-01 |
| 30/10/2026 | S4 | QUYẾT ĐỊNH | QD-22 | `ask_user` qua tool, duyệt tool trong middleware, saver RAM theo lượt | CH-S4-BE-01 → BE-04 |
| 30/10/2026 | S4 | THAY ĐỔI | TD-010 | Route resume, event pause, biến `TOOLS_REQUIRING_APPROVAL`; tài liệu API §5 | CH-S4-BE-01 → FE-01, DOC-02 |
| 30/10/2026 | S4 | RỦI RO | RR-16, RR-06 | Checkpoint không được dọn; mapping C1/A1 đã kiểm chứng | CH-S4-BE-04 |
| 30/10/2026 | S4 | KẾT THÚC | — | Xong 8/8 task; backend 77 test, frontend 41 test xanh; 4 kịch bản chạy thật đạt | — |
| 30/10/2026 | S4 | PHÁT HÀNH | — | Commit Sprint 4 trên `chat` | `f3a3008` |
| 30/10/2026 | — | QUYẾT ĐỊNH | QD-23 | Người dùng chốt Q-08: một SSE mỗi tab, quay lại thì connect | — |
| 30/10/2026 | S5 | BẮT ĐẦU | — | Bắt đầu Sprint 5 | CH-S5-DOC-01 |
| 30/10/2026 | S5 | THAY ĐỔI | TD-011 | Route connect, live store Redis, stop qua Redis, `REDIS_URL`; tài liệu API §6, §7 | CH-S5-BE-01 → FE-01, DOC-02 |
| 30/10/2026 | S5 | RỦI RO | RR-14, RR-02, RR-10 | Mở lại thấy phần đang sinh (đã xử lý); cập nhật giảm thiểu | — |
| 30/10/2026 | S5 | KẾT THÚC | — | Xong 7/7 task; backend 84 test, frontend 42 test xanh; 3 kịch bản chạy thật đạt | — |
| 30/10/2026 | S5 | PHÁT HÀNH | — | Commit Sprint 5 trên `chat` | `95dd134` |
| 30/10/2026 | S6 | BẮT ĐẦU | — | Bắt đầu Sprint 6; không có câu hỏi chặn | CH-S6-DOC-01 |
| 30/10/2026 | S6 | QUYẾT ĐỊNH | QD-24, QD-25, QD-26 | Vai trò owner khoá và đủ quyền, chống leo thang; lời mời và rời tổ chức; gửi thư sau commit | CH-S6-BE-01 → BE-06 |
| 30/10/2026 | S6 | THAY ĐỔI | TD-012 | Route tổ chức, thành viên, lời mời, vai trò, xác minh email, đặt lại mật khẩu; `SMTP_*`, `FRONTEND_URL`; tài liệu API §2 | CH-S6-BE-01 → FE-03, DOC-02 |
| 30/10/2026 | S6 | RỦI RO | RR-15 | Vai trò owner nhận quyền mới khi đồng bộ (đã xử lý) | CH-S6-BE-05 |
| 30/10/2026 | S6 | LỖI | L-10 | Trang mời không đổi sau khi đăng xuất | CH-S6-FE-03 |
| 30/10/2026 | S6 | SỬA | L-10 | Tải lại trang sau khi đăng xuất | CH-S6-FE-03 |
| 30/10/2026 | S6 | KẾT THÚC | — | Xong 11/11 task; backend 106 test, frontend 49 test xanh; 5 kịch bản chạy thật đạt | — |
| 30/10/2026 | S6 | PHÁT HÀNH | — | Commit Sprint 6 trên `chat` | `44eeb66` |
| 30/10/2026 | S7 | BẮT ĐẦU | — | Bắt đầu Sprint 7; không có câu hỏi chặn | CH-S7-DOC-01 |
| 30/10/2026 | S7 | QUYẾT ĐỊNH | QD-27 | Tệp chat: presigned upload có xác minh, media part AG-UI trỏ `stored-file:`, byte đọc lại trong lượt | CH-S7-BE-02 → BE-04 |
| 30/10/2026 | S7 | THAY ĐỔI | TD-013 | Route upload/complete/tải tệp, `file_ids`, `STORAGE_*`, RustFS, `uv run storage setup`; tài liệu API §2, §3 | CH-S7-BE-01 → FE-02, DOC-02 |
| 30/10/2026 | S7 | RỦI RO | RR-17 | Tệp không gửi nằm lại storage; đọc lại tệp mỗi lượt | CH-S7-BE-02 |
| 30/10/2026 | S7 | KẾT THÚC | — | Xong 9/9 task; backend 116 test, frontend 57 test xanh; 3 kịch bản chạy thật đạt | — |
| 30/10/2026 | S7 | PHÁT HÀNH | — | Commit Sprint 7 trên `chat` | `94eaae8` |
| 30/10/2026 | S8 | BẮT ĐẦU | — | Bắt đầu Sprint 8; không có câu hỏi chặn | CH-S8-DOC-01 |
| 30/10/2026 | S8 | QUYẾT ĐỊNH | QD-28 | Token share bằng HMAC, snapshot toàn cây có version, copy trong request dưới lease | CH-S8-BE-01 → BE-03 |
| 30/10/2026 | S8 | THAY ĐỔI | TD-014 | Route share, xem share, tệp share, copy; trang `/s/{token}`; tài liệu API §2 | CH-S8-BE-01 → FE-02, DOC-02 |
| 30/10/2026 | S8 | LỖI | L-11 | Trang share giữ kết quả của lúc xem ẩn danh sau khi đăng nhập | CH-S8-FE-02 |
| 30/10/2026 | S8 | SỬA | L-11 | Khoá query gồm người xem | CH-S8-FE-02 |
| 30/10/2026 | S8 | RỦI RO | RR-18 | Copy trong request, job dở không được dọn | CH-S8-BE-03 |
| 30/10/2026 | S8 | KẾT THÚC | — | Xong 7/7 task; backend 122 test, frontend 59 test xanh; 4 kịch bản đạt (3 chạy thật, 1 test API) | — |
| 30/10/2026 | S8 | PHÁT HÀNH | — | Commit Sprint 8 trên `chat` | `c60df17` |
| 30/10/2026 | S9 | BẮT ĐẦU | — | Bắt đầu Sprint 9; không có câu hỏi chặn | CH-S9-DOC-01 |
| 30/10/2026 | S9 | QUYẾT ĐỊNH | QD-29 | Trần hàng đợi lượt, rate limit qua Redis, log lượt, Langfuse tuỳ chọn, dọn checkpoint, model giả cho load test | CH-S9-BE-01 → QA-01 |
| 30/10/2026 | S9 | THAY ĐỔI | TD-015 | 503 `server_busy`, `MAX_QUEUED_TURNS`, `LANGFUSE_*`, `AGENT_FAKE_MODEL`, `uv run loadtest`; `van-hanh.md`; chấm lại use case | CH-S9-BE-01 → DOC-02 |
| 30/10/2026 | S9 | RỦI RO | RR-13, RR-16, RR-10 | SSE qua proxy và dọn checkpoint đã xử lý; runner trong process đủ theo load test | CH-S9-BE-05, BE-06, QA-01 |
| 30/10/2026 | S9 | KẾT THÚC | — | Xong 9/9 task; backend 126 test, frontend 59 test xanh; load test đạt; use case 13 Đạt, 7 Một phần, 12 Sau | — |
| 30/10/2026 | S9 | PHÁT HÀNH | — | Commit Sprint 9 trên `chat` | `aa24411` |
| 30/10/2026 | Sau S9 | BẮT ĐẦU | — | Rà soát lỗi và nợ kỹ thuật toàn bộ S0–S9 (backend chat/agent, tổ chức/tệp/share, frontend) | — |
| 30/10/2026 | Sau S9 | LỖI | L-12 → L-29 | 18 lỗi từ rà soát: upload ghi đè, copy dở hiện ra, connect giữ kết nối DB, stop đè resume, rate limit sau proxy, spam lời mời, mất câu hỏi ở composer, link ảnh hết hạn… Đã sửa, có test | — |
| 30/10/2026 | Sau S9 | QUYẾT ĐỊNH | QD-30 | Cách sửa: bucket rate limit, `storage cleanup` hằng ngày, 20 MB tệp mỗi lượt, toast, sidebar theo trang, lint vendor sửa tại chỗ | — |
| 30/10/2026 | Sau S9 | THAY ĐỔI | TD-016 | Xoá chat dừng lượt; copy dở trả 404; 429/422 mới; `uv run storage cleanup`; `van-hanh.md`, API §2 | — |
| 30/10/2026 | Sau S9 | RỦI RO | RR-05, RR-11, RR-12, RR-17, RR-18 | Bốn mục đã xử lý; RR-18 còn copy trong request và chưa purge dòng | — |
| 30/10/2026 | Sau S9 | KẾT THÚC | — | Backend 135 test, frontend 61 test xanh; lint, typecheck, build sạch; kiểm thử thật composer, stop, huỷ lượt chờ, cleanup | — |
| 30/10/2026 | Sau S9 | PHÁT HÀNH | — | Commit sửa lỗi rà soát trên `chat` | `9151e03` |
| 30/10/2026 | S10 | QUYẾT ĐỊNH | Q-09 → Q-12, QD-31 | PO chốt phạm vi S10: dời T03 và xoá tài khoản; export zip; tệp CSV/MD/TXT/XLSX; tìm theo tên và nội dung | — |
| 30/10/2026 | S10 | THAY ĐỔI | TD-017 | Thêm S10 "Mở rộng chat" vào lộ trình (11 nc) | — |
| 30/10/2026 | S10 | BẮT ĐẦU | — | Bắt đầu S10 mở rộng chat (C01, C09, D06, O08 export); rà rủi ro: chi phí tên tự sinh, index trigram, formula injection, export dài | CH-S10-DOC-01 |
| 30/10/2026 | S10 | LỖI | L-30, L-31, L-32 | Resume không tạo được tệp; tên tệp tải về khó đọc (người dùng báo); sidebar không cập nhật tên tự sinh. Đã sửa | CH-S10-BE-01, BE-03, BE-05 |
| 30/10/2026 | S10 | QUYẾT ĐỊNH | QD-32 | Chi tiết tên chat, index tìm kiếm, `create_file`, export | CH-S10-BE-01 → BE-05 |
| 30/10/2026 | S10 | THAY ĐỔI | TD-018 | Route search và export, migration tìm kiếm, tool `create_file`, `openpyxl` | CH-S10-DB-01 → FE-03 |
| 30/10/2026 | S10 | KẾT THÚC | — | Xong 12/12 task; backend 152 test, frontend 68 test xanh; kịch bản 1–4 đạt; use case 16 Đạt, 4 Một phần, 12 Sau | — |
| 30/10/2026 | S10 | PHÁT HÀNH | — | Commit Sprint 10 trên `chat` | `230f1c9` |
| 02/11/2026 | Sau S10 | THAY ĐỔI | TD-019 | Tái tổ chức module `ai` theo agents/tools/models/prompts/runtime; runtime context thay `ContextVar`; model dự phòng `OPENROUTER_FALLBACK_MODELS` | — |
| 02/11/2026 | — | QUYẾT ĐỊNH | QD-33, QD-34 | Đổi tên message thành turn ở mọi tầng; bảng LLM model lưu key mã hoá, toàn hệ thống, superuser quản lý | — |
| 02/11/2026 | — | THAY ĐỔI | TD-020 | Thêm S11 đổi tên turn và S12 quản lý LLM vào lộ trình | — |
| 02/11/2026 | S11 | BẮT ĐẦU | — | Đổi tên message thành turn (QD-33) | — |
| 02/11/2026 | S11 | THAY ĐỔI | TD-021 | Bảng, cột, hàm, API, event, frontend đổi từ message sang turn | CH-S11-DB-01 → DOC-02 |
| 02/11/2026 | S11 | KẾT THÚC | — | Xong 7/7 task; backend 154 test, frontend 68 test xanh; migration up/down/up khớp; kịch bản đạt | — |
| 02/11/2026 | S12 | BẮT ĐẦU | — | Quản lý LLM model (QD-34) | — |
| 02/11/2026 | S12 | QUYẾT ĐỊNH | QD-35 | Chi tiết quản trị LLM: module `llm`, mục đích chat/title, fallback biến môi trường, cache theo chuỗi model | CH-S12-BE-01, BE-02 |
| 02/11/2026 | S12 | THAY ĐỔI | TD-022 | Bảng LLM, API quản trị, `LLM_ENCRYPTION_KEY`, trang `/admin/llm` | CH-S12-DB-01 → DOC-02 |
| 02/11/2026 | S12 | KẾT THÚC | — | Xong 7/7 task; backend 161 test, frontend 74 test xanh; kịch bản 1–3 đạt | — |
| 02/11/2026 | S11 | PHÁT HÀNH | — | Commit Sprint 11 trên `chat` | `93ef2b2` |
| 02/11/2026 | S12 | PHÁT HÀNH | — | Commit Sprint 12 trên `chat` | `7e934e1` |
| 16/11/2026 | — | THAY ĐỔI | TD-023 | Khảo sát hr-ai; thêm đợt nâng cấp S13 → S20 (22 nc) ở `ke-hoach-nang-cap.md` | — |
| 16/11/2026 | — | QUYẾT ĐỊNH | QD-36 | Người dùng chốt làm đợt nâng cấp thẳng trên `main` | — |
| 16/11/2026 | — | CÂU HỎI | Q-15 → Q-18 | Bỏ `OPENROUTER_*`; ngôn ngữ lỗi tool; Gotenberg; hạ tầng tìm kiếm web | — |
| 16/11/2026 | — | RỦI RO | RR-19 → RR-22 | Giả định của hr-ai, SSRF và prompt injection, commit thẳng `main`, token của ảnh trang | — |
| 16/11/2026 | — | QUYẾT ĐỊNH | QD-37 → QD-40 | PO chốt Q-15 → Q-18 theo đề xuất: bỏ `OPENROUTER_*`, lỗi tool tiếng Việt, Gotenberg, web cả tự host và API | — |
| 16/11/2026 | S13 | BẮT ĐẦU | — | Độ bền lượt, model và sửa lỗi đã biết; rà RR-19, RR-21 | CH-S13-DOC-01 |
| 16/11/2026 | S13 | LỖI | L-33 | Thứ tự test unit trước API làm hỏng fixture `pg` (có từ trước) | — |
| 16/11/2026 | S13 | THAY ĐỔI | TD-024 | Bỏ `OPENROUTER_*`, timeout model và lượt, dự phòng theo lượt, sao chép và đính kèm qua HTTP | CH-S13-BE-01 → DOC-02 |
| 16/11/2026 | S13 | KẾT THÚC | — | Xong 10/10 task; backend 168 test, frontend 23 file test xanh; chạy tay trên trình duyệt dời S20 | — |
| 16/11/2026 | S13 | PHÁT HÀNH | — | Commit Sprint 13 trên `main` | `acf8edd` |
| 16/11/2026 | S14 | BẮT ĐẦU | — | Làm sạch backend theo AGENTS.md | CH-S14-DOC-01 |
| 16/11/2026 | S14 | QUYẾT ĐỊNH | QD-41 | Log `chat.*` theo quy ước `fields`, việc nền qua `common/background`, che trace mặc định | CH-S14-BE-03 → BE-05 |
| 16/11/2026 | S14 | THAY ĐỔI | TD-025 | Tách `turns.py`, ghi theo chủ, log sự kiện, `background`, `LANGFUSE_MASK_CONTENT` | CH-S14-BE-01 → DOC-02 |
| 16/11/2026 | S14 | KẾT THÚC | — | Xong 7/7 task; backend 171 test xanh | — |
| 16/11/2026 | S14 | PHÁT HÀNH | — | Commit Sprint 14 trên `main` | `661013d` |
| 16/11/2026 | S15 | BẮT ĐẦU | — | Khung tool; Q-16 đã chốt (QD-38) | CH-S15-DOC-01 |
| 16/11/2026 | S15 | QUYẾT ĐỊNH | QD-42 | `APP_TIMEZONE`, khung test công cụ, prompt chung | CH-S15-BE-05, QA-01 |
| 16/11/2026 | S15 | THAY ĐỔI | TD-026 | `ToolSpec`, `results.py`, lỗi công cụ tiếng Việt, đồng hồ theo múi giờ | CH-S15-BE-01 → DOC-02 |
| 16/11/2026 | S15 | KẾT THÚC | — | Xong 8/8 task; backend 183 test xanh, frontend lint, typecheck, test xanh | — |
| 16/11/2026 | S15 | PHÁT HÀNH | — | Commit Sprint 15 trên `main` | `01bd0c5` |
| 16/11/2026 | S16 | BẮT ĐẦU | — | Đính kèm tới model; Q-17 đã chốt (QD-39); rà RR-22 | CH-S16-DOC-01 |
| 16/11/2026 | S16 | QUYẾT ĐỊNH | QD-43 | Pin `pymupdf`, kiểm zip Office, tên tệp gửi Gotenberg | CH-S16-BE-01, BE-02, OPS-01 |
| 16/11/2026 | S16 | THAY ĐỔI | TD-027 | Word, Excel; PDF, Word thành ảnh trang; Gotenberg | CH-S16-BE-01 → DOC-02 |
| 16/11/2026 | S16 | KẾT THÚC | — | Xong 8/8 task (BE-03 không cần); backend 195 test xanh; Gotenberg thật đổi được `.docx` | — |
| 16/11/2026 | S16 | PHÁT HÀNH | — | Commit Sprint 16 trên `main` | `86af30b` |
| 16/11/2026 | S17 | BẮT ĐẦU | — | Skill | CH-S17-DOC-01 |
| 16/11/2026 | S17 | QUYẾT ĐỊNH | QD-44 | Skill trong code, quyền `tool.read_skill`, skill mẫu `spreadsheet-report` | CH-S17-BE-01 → BE-04 |
| 16/11/2026 | S17 | THAY ĐỔI | TD-028 | `ai/skills/`, `read_skill`, danh sách skill trong prompt | CH-S17-BE-01 → DOC-02 |
| 16/11/2026 | S17 | KẾT THÚC | — | Xong 8/8 task; backend 209 test xanh | — |
| 16/11/2026 | S17 | PHÁT HÀNH | — | Commit Sprint 17 trên `main` | `60d5a40` |
| 16/11/2026 | S18 | BẮT ĐẦU | — | Tìm kiếm web; Q-18 đã chốt (QD-40); rà RR-20 | CH-S18-DOC-01 |
| 16/11/2026 | S18 | QUYẾT ĐỊNH | QD-45 | Mô tả công cụ chung, nước ưu tiên cấu hình được, crawl4ai theo profile, `ChatLink` ở S18 | CH-S18-BE-02 → FE-02 |
| 16/11/2026 | S18 | THAY ĐỔI | TD-029 | `search_web`, `read_web_page`, SearXNG, crawl4ai, chip trích dẫn | CH-S18-BE-01 → DOC-02 |
| 16/11/2026 | S18 | KẾT THÚC | — | Xong 10/10 task; backend 270 test, frontend 110 test xanh; gọi thật đủ 6 nhà cung cấp | — |
| 16/11/2026 | S18 | PHÁT HÀNH | — | Commit Sprint 18 trên `main` | `ebb67b3` |
| 16/11/2026 | S19 | BẮT ĐẦU | — | Trải nghiệm chat | CH-S19-DOC-01 |
| 16/11/2026 | S19 | QUYẾT ĐỊNH | QD-46 | `TOOL_CARDS` trống, màu lớp phủ, giữ vùng thả riêng | CH-S19-FE-01, FE-03 |
| 16/11/2026 | S19 | THAY ĐỔI | TD-030 | Kéo thả cả trang, thẻ kết quả công cụ | CH-S19-FE-01 → DOC-02 |
| 16/11/2026 | S19 | KẾT THÚC | — | Xong 6/6 task; frontend 119 test xanh | — |
| 16/11/2026 | S19 | PHÁT HÀNH | — | Commit Sprint 19 trên `main` | `47038e9` |
| 16/11/2026 | S20 | BẮT ĐẦU | — | Đánh giá agent và tổng kết; rà RR-19 → RR-22 | CH-S20-DOC-01 |
| 16/11/2026 | S20 | LỖI | L-34 → L-36 | Model không nhận ảnh làm lượt có PDF lỗi; CSS sau `@layer base` không tới trang; model viết link giả tới tệp. L-35, L-36 đã sửa | CH-S20-QA-01 |
| 16/11/2026 | S20 | THAY ĐỔI | TD-031 | `chat-eval`, prompt không link tệp, sửa CSS, test độc lập `.env` | CH-S20-BE-01 → DOC-02 |
| 16/11/2026 | S20 | RỦI RO | RR-19 → RR-22 | RR-19, RR-21 không phát sinh vấn đề; RR-20 còn hở DNS rebinding; RR-22 đo được: token vào ~6–9 nghìn mỗi câu | — |
| 16/11/2026 | S20 | KẾT THÚC | — | Xong 5/5 task; backend 274, frontend 119 test xanh, `pnpm build` qua; `chat-eval` 13/16; đo tải không lỗi | — |
| 16/11/2026 | S20 | PHÁT HÀNH | — | Commit Sprint 20 trên `main`; hết đợt nâng cấp S13 → S20 | `2e579fa` |
| 16/11/2026 | Sau S20 | LỖI | L-37 → L-45 | Rà soát toàn đợt: đọc Excel lạ, tệp hỏng, URL mơ hồ, lỗi Tavily, Redis treo, token `chat-eval`, chip trích dẫn, ghi chú cũ. Đã sửa | TD-032 |
| 16/11/2026 | Sau S20 | THAY ĐỔI | TD-032 | Backend 285, frontend 121 test xanh; `pnpm build` qua | — |
| 27/12/2026 | — | LỖI | L-59 | Công thức toán hiện sai vì lệch phiên bản KaTeX; đã sửa khi nâng 28 gói frontend | — |
