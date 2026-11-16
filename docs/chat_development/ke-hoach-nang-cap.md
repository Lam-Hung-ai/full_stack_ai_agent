# Kế hoạch nâng cấp từ hr-ai (S13 → S20)

Đợt thứ hai của chat: đưa về base những cải tiến **dùng chung** mà dự án kế thừa hr-ai (`/home/lamhung/code/hr-ai`, `backend/src/app/modules/chat`, tài liệu `docs/chat`) đã làm sau khi chép code từ đây ở commit `122f26e` (03/11/2026). Khảo sát ngày 16/11/2026 (TD-023).

**Trạng thái**: xong 16/11/2026 (S13 → S20 đã commit trên `main`). Làm thẳng trên `main` (QD-36). Q-15 → Q-18 đã chốt theo đề xuất (QD-37 → QD-40).

**Quy ước** như [ke-hoach-sprint.md](./ke-hoach-sprint.md): ngày dự kiến cho một người làm tuần tự, ước lượng bằng **nc**, mã task `CH-S<sprint>-<lớp>-<số>`, Definition of Done ở [ke-hoach-sprint.md §4](./ke-hoach-sprint.md#4-definition-of-done-chung).

**Cách lấy code từ hr-ai**
- hr-ai đặt chat dưới `app.modules.chat.*` và dựa trên nền của hr-ai. Khi lấy code về, đổi import theo bảng ngược của [hr-ai docs/chat/03 §2](../../../hr-ai/docs/chat/03-kien-truc-backend.md): `app.modules.chat.{ai,conversations,files,…}` → `app.modules.{…}`, `chat_tables` → `generated_tables`, `ChatPermissions` → `AuthorizationService`, `OrganizationContext` → `WorkspaceContext`, `organization_id` → `workspace_id`.
- **Không lấy** phần riêng của hr-ai: tenant chỉ là tổ chức (hr-ai QD-01), bỏ link chia sẻ công khai (hr-ai QD-10), checkpoint tự lưu trên asyncpg (hr-ai QD-02; base giữ `AsyncPostgresSaver`), 20 tool nghiệp vụ HR, `labels.py`, `drafts`, `actor.py`, prompt chỉ làm HR (hr-ai QD-37), nội dung skill HR, bộ component `chat-ui` radix, khung Trợ lý AI trong dashboard, `platform_audit_logs`.
- Mã của hr-ai ghi kèm tiền tố `HR/` (ví dụ `HR/QD-30`) để không lẫn với mã ở đây.

## 1. Lộ trình

| Sprint | Thời gian (dự kiến) | Chủ đề | Kết quả thấy được | Nguồn hr-ai | Ước lượng |
| --- | --- | --- | --- | --- | --- |
| [S13](./sprints/sprint-13-do-ben-luot-va-model.md) | 16/11 – 18/11/2026 | Độ bền lượt, model, sửa lỗi đã biết | Model treo hay Redis treo không giữ chỗ chạy: lượt có trần thời gian, model có timeout và chuyển model dự phòng ngay, model đã hỏng không bị gọi lại trong lượt. Model chỉ cấu hình ở `/admin/llm`. Sao chép và đính kèm chạy được khi mở app qua HTTP | `241a57a7` (S13), `727ba47b`, `d0a94369`, `36c38f91`, `15454400`, `1f32246f`, `d59bacf1` | 2,5 nc |
| [S14](./sprints/sprint-14-lam-sach-backend.md) | 19/11 – 23/11 | Làm sạch backend theo AGENTS.md | `TurnService` tách khỏi `conversations/service.py` (941 dòng); repository ghi theo chủ; log thành sự kiện `chat.*`; tên chat chạy nền được chờ khi tắt máy; tuỳ chọn che nội dung trace Langfuse | `250e6316` (S15), `7a7e1bd1` (S17) | 3 nc |
| [S15](./sprints/sprint-15-khung-tool.md) | 24/11 – 26/11 | Khung tool | `ToolSpec` (`requires`, `requires_any`, `available`), lọc tool hai lớp; lỗi tool thành kết quả lỗi cho model thay vì làm hỏng lượt; helper kết quả; mô tả từng tham số; `get_current_time` theo múi giờ kèm `day_label`; khung test tool | `03a9910a` (9A), `244bbb48` (S14) | 3 nc |
| [S16](./sprints/sprint-16-dinh-kem-toi-model.md) | 27/11 – 01/12 | Đính kèm tới model | Model xem PDF (và Word nếu Q-17 chọn) dưới dạng ảnh từng trang, đọc Excel dạng CSV; kết quả chuyển đổi giữ cạnh tệp cho lượt sau | `03ddb561` (`HR/QD-30`) | 3 nc |
| [S17](./sprints/sprint-17-skill.md) | 02/12 – 03/12 | Skill | Skill là thư mục `ai/skills/<tên>/SKILL.md`; prompt chỉ liệt kê tên và mô tả, agent đọc bằng `read_skill` khi cần; một skill mẫu dùng chung | `5831f192`, `a65392b6` | 2 nc |
| [S18](./sprints/sprint-18-tim-kiem-web.md) | 04/12 – 09/12 | Tìm kiếm web | `search_web`, `read_web_page` có chuyển nhà cung cấp, chặn đọc mạng nội bộ; câu trả lời dẫn nguồn bằng chip trích dẫn và "Tham khảo N nguồn" | `39cb710c`, `f98aadcf` | 4 nc |
| [S19](./sprints/sprint-19-trai-nghiem-chat.md) | 10/12 – 14/12 | Trải nghiệm chat | Kéo thả tệp vào cả cửa sổ có lớp phủ; link tương đối trong câu trả lời chuyển trang bằng router; cơ chế thẻ kết quả tool (`TOOL_CARDS`) | `9f4a3eac`, `bc2bf7c5`, `ChatLink`, `tool-cards/` | 2,5 nc |
| [S20](./sprints/sprint-20-danh-gia-agent.md) | 15/12 – 16/12 | Đánh giá agent và tổng kết | Lệnh `chat_eval` chấm đúng tool, lẫn ngôn ngữ, link bịa, token; đo tải lại; kiểm toàn bộ; tài liệu khớp code | `514054e9`, `0dc22db3` | 2 nc |
| | | | | **Tổng** | **22 nc** |

```mermaid
flowchart LR
    S13["S13: độ bền lượt, model"] --> S14["S14: làm sạch backend"]
    S14 --> S15["S15: khung tool"]
    S14 --> S16["S16: đính kèm tới model"]
    S15 --> S17["S17: skill"]
    S15 --> S18["S18: tìm kiếm web"]
    S15 --> S19["S19: trải nghiệm chat"]
    S18 --> S19
    S16 --> S20["S20: đánh giá, tổng kết"]
    S17 --> S20
    S19 --> S20
```

**Ràng buộc**
1. **S13 trước mọi sprint**: tool và skill sau này gọi model nhiều lần mỗi lượt; cần timeout và dự phòng trước.
2. **S14 trước S15, S16**: hai sprint sau sửa phần lượt; làm sau khi `turns.py` đã tách để không sửa hai lần.
3. **S15 trước S17, S18**: skill và tool web dùng `ToolSpec.available`, `requires`, `ToolError`.
4. **S18 trước S19**: `ChatLink` của S19 phải giữ chip trích dẫn của S18.

**Làm song song được**: S16 với S15 (khác module: `files` và `ai/tools`); S17 với S18.

## 2. Đối chiếu nguồn

| Việc | File hr-ai (`backend/src/app/modules/chat/…`, `frontend/src/…`) | Ở base |
| --- | --- | --- |
| Timeout, dự phòng model | `llm/catalog.py::init_model`, `ai/models/fallback.py`, `ai/models/__init__.py`, `ai/runtime/runner.py` (`asyncio.timeout`) | `modules/llm/catalog.py`, `modules/ai/models/`, `modules/ai/runtime/runner.py` |
| Tách lượt | `conversations/turns.py` | Tách từ `modules/conversations/service.py` |
| Khung tool | `ai/tools/registry.py`, `ai/tools/results.py`, `ai/tools/permissions.py`, `ai/tools/__init__.py` | `modules/ai/tools/` |
| Đính kèm | `files/model_input.py`, `files/policy.py` | Thay `resolve_files` trong `modules/files/service.py` |
| Skill | `ai/skills/__init__.py`, `ai/tools/skills.py`, `ai/agents/chat.py::system_prompt` | `modules/ai/skills/` (mới) |
| Web | `ai/tools/web.py`, `ai/tools/public_url.py`; `features/chat/components/web-sources.tsx`, `utils/web-sources.ts`, `utils/citation-groups.ts` | `modules/ai/tools/`, `features/chat/` |
| Sửa lỗi frontend | `lib/clipboard.ts`, `newRequestId()`, `features/chat/utils/sidebar.ts::isSearchShortcut` | `frontend/src/lib/`, `features/chat/` |
| Trải nghiệm | `features/chat/components/chat-drop-zone.tsx`, `chat-link.tsx`, `tool-cards/index.ts` | `features/chat/components/` |
| Đánh giá | `app/tools/chat_eval.py`, `chat_eval_questions.json` | `app/tools/` |

Mô tả chi tiết của hr-ai: `hr-ai/docs/chat/03-kien-truc-backend.md` (cấu hình §7), `08-tim-kiem-web.md`, `09-skill.md`, `06-van-hanh.md` (§5 đo `chat_eval`).

## 3. Câu hỏi đã chốt

Chi tiết và trạng thái ở [nhat-ky/quyet-dinh.md](./nhat-ky/quyet-dinh.md#câu-hỏi-chờ-chốt).

| Mã | Câu hỏi | Đề xuất | Chặn | Chốt |
| --- | --- | --- | --- | --- |
| Q-15 | Bỏ hẳn `OPENROUTER_*`, model chỉ cấu hình trong database? | Có, như `HR/QD-32`: một nơi cấu hình; chưa gán model thì 503 `model_not_configured`; `AGENT_FAKE_MODEL` vẫn chạy không cần model | S13 | Theo đề xuất (QD-37) |
| Q-16 | Câu lỗi của tool trả cho model (từ chối quyền, `ToolError`) viết tiếng Việt hay tiếng Anh? | Tiếng Việt như hr-ai: model chép gần nguyên văn vào câu trả lời cho người dùng Việt | S15 | Theo đề xuất (QD-38) |
| Q-17 | Model xem tệp Word: thêm Gotenberg vào `compose.yaml` để đổi Word sang PDF? | Có: Gotenberg nhẹ (một container), thiếu thì tệp Word chỉ thành dòng báo "không đọc được", PDF, Excel, ảnh vẫn chạy | S16 | Theo đề xuất (QD-39) |
| Q-18 | Tìm kiếm web chạy bằng gì: SearXNG và crawl4ai trong compose, hay chỉ Tavily, Exa (API key)? | Cả hai như hr-ai, mỗi bên tuỳ chọn: thiếu cấu hình thì tool tự ẩn. Dev chạy SearXNG (nhẹ); crawl4ai cần ít nhất 4 GB RAM nên để profile compose riêng | S18 | Theo đề xuất (QD-40) |

## 4. Nhánh và commit

Thay cho [ke-hoach-sprint.md §5](./ke-hoach-sprint.md#5-nhánh-và-commit) trong đợt này (QD-36):
- Làm và commit **thẳng trên `main`**, không tạo nhánh, không MR.
- Xong mỗi sprint: chạy kiểm tra cho phần đã đổi, gộp thành **một commit** "Sprint <n>: <chủ đề>", không cần hỏi, ghi `PHÁT HÀNH` ở dòng thời gian, làm tiếp sprint sau.
- Quyết định nhỏ: tự quyết, ghi `QD` (uỷ quyền) hoặc `TD`. Quyết định kiến trúc thì hỏi.
- **Hỏi trước khi push.**
- Vì không có nhánh để bỏ, mỗi commit phải để `main` ở trạng thái chạy được: lint, typecheck, test của phần đã đổi xanh; migration `up`/`down`/`up` sạch nếu có.

Nghi thức mỗi sprint như [ke-hoach-sprint.md §6](./ke-hoach-sprint.md#6-nghi-thức-mỗi-sprint).

## 5. Mốc

| Mốc | Sau sprint | Điều kiện |
| --- | --- | --- |
| **M-F: Lượt bền** | S14 | Model treo thì chuyển model sau trong `MODEL_TIMEOUT_SECONDS`; lượt quá `TURN_TIMEOUT_SECONDS` kết thúc `failed`; `conversations/service.py` không còn phần lượt |
| **M-G: Agent mở rộng được** | S17 | Thêm tool chỉ cần `ToolSpec` + quyền; thêm skill chỉ cần một thư mục; PDF, Excel tới model được |
| **M-H: Hoàn thiện đợt** | S20 | Web search dẫn nguồn; `chat_eval` có số đo đầu; backend, frontend kiểm toàn bộ xanh; tài liệu khớp code |

## 6. Rủi ro

Theo dõi ở [nhat-ky/rui-ro.md](./nhat-ky/rui-ro.md).

| Mã | Rủi ro | Giảm thiểu |
| --- | --- | --- |
| RR-19 | Code hr-ai lấy về mang theo giả định của hr-ai (chỉ tổ chức, asyncpg, giờ Việt Nam cố định, quyền nghiệp vụ HR) | Mỗi task ghi file nguồn; đọc diff trước khi chép; test cô lập workspace cá nhân và tổ chức ở mỗi sprint |
| RR-20 | `read_web_page` bị lừa đọc mạng nội bộ (SSRF); chữ trên trang web xúi agent gọi tool (prompt injection) | Kiểm địa chỉ trước và sau redirect (`public_url.py`), mạng Docker riêng cho crawl4ai, prompt coi chữ trang web là dữ liệu; còn hở DNS rebinding (như `HR/RR-13`) |
| RR-21 | Commit thẳng `main`: một sprint hỏng làm `main` hỏng | Kiểm tra phần đã đổi trước mỗi commit; mỗi sprint một commit để `git revert` được nguyên sprint |
| RR-22 | Đổi PDF thành ảnh từng trang làm tăng token và thời gian lượt | Giới hạn 20 trang, 50 ảnh, 20 MB mỗi lượt; giữ kết quả chuyển đổi; đo ở S20 |

## Lịch sử cập nhật

| Ngày | Nội dung | Commit |
| --- | --- | --- |
| 16/11/2026 | Tạo kế hoạch từ khảo sát hr-ai: S13 → S20, 22 nc; làm thẳng trên `main` (QD-36); Q-15 → Q-18 (TD-023) | — |
| 16/11/2026 | PO chốt Q-15 → Q-18 theo đề xuất (QD-37 → QD-40) | — |
| 16/11/2026 | Hết đợt: S13 → S20 xong; số đo ở `van-hanh.md` §6, §7 | — |
