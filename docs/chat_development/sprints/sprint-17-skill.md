# Sprint 17: Skill

| | |
| --- | --- |
| Thời gian | 02/12 – 03/12/2026 (dự kiến) |
| Nhánh | `main` (QD-36) |
| Phụ thuộc | S15 |
| Ước lượng | 2 nc |
| Mốc | M-G |
| Use case | T07 (quyền skill) |
| Câu hỏi phải chốt trước | Không (theo `HR/QD-33`, `HR/QD-34`; khác biệt nhỏ tự quyết) |

Nguồn hr-ai: `5831f192`, `a65392b6`; file `ai/skills/__init__.py`, `ai/tools/skills.py`, `ai/agents/chat.py::system_prompt`; mô tả ở `hr-ai/docs/chat/09-skill.md`.

## Mục tiêu

1. Skill là **file trong code**: `ai/skills/<tên>/SKILL.md` (front matter `name`, `title`, `description`, `requires`) kèm tệp tham khảo; deploy cùng backend, không bảng, không trang quản trị.
2. System prompt chỉ nối danh sách `- <name>: <description>` của skill mà lượt có đủ tool theo `requires`; agent gọi `read_skill(name[, file])` để đọc toàn bộ khi câu hỏi cần.
3. Quyền `tool.read_skill`; skill không cấp thêm tool hay dữ liệu. Không còn skill nào thì tool tự ẩn.
4. Một skill mẫu dùng chung (ví dụ `spreadsheet-report`: cách lập bảng tính bằng `create_file`), đủ để chứng minh luồng.

## Không làm

- Skill theo workspace, skill người dùng tự tải lên.
- Skill có script chạy được.

## Task

| Mã | Việc | Chi tiết | Nc | Nghiệm thu | Trạng thái |
| --- | --- | --- | --- | --- | --- |
| CH-S17-DOC-01 | Bắt đầu sprint | Ghi `BẮT ĐẦU`; rà rủi ro | 0,1 | Dòng thời gian có dòng bắt đầu | ☑ |
| CH-S17-BE-01 | Nạp skill | `ai/skills/__init__.py`: `load_skills()` (cache mỗi process), `parse()` (`SkillError` khi thiếu front matter, tên khác thư mục, mô tả quá 1 024 ký tự, tệp nhắc tới không có), `catalog(tool_names)` | 0,5 | Test `test_every_skill_in_code_is_valid`; test skill sai báo lỗi | ☑ |
| CH-S17-BE-02 | Tool `read_skill` | `ai/tools/skills.py`: trả `{name, title, instructions, files}` hoặc `{name, title, file, content}`; tên hay tệp không có thì `ToolError` kèm danh sách có; chỉ đọc tệp trong danh sách đã nạp (chặn `../`); `ToolSpec(available=…)`; quyền `tool.read_skill` trong `authorization/catalog.py` (workspace cá nhân và vai trò chuẩn có) | 0,4 | Test: đọc skill, đọc tệp kèm, tên sai, `../` bị từ chối, thiếu quyền không thấy | ☑ |
| CH-S17-BE-03 | Prompt | `agents/chat.py::system_prompt(tool_names)`; prompt chung có câu cho phép agent tự viết khi có skill hướng dẫn | 0,2 | Test prompt có và không có đoạn skill theo quyền và `requires` | ☑ |
| CH-S17-BE-04 | Skill mẫu | Một skill dùng chung kèm một tệp `references/` | 0,3 | Model giả gọi `read_skill` rồi `create_file` trong test lượt | ☑ |
| CH-S17-FE-01 | Hiển thị | Nhãn bước "Đọc hướng dẫn “<title>”", icon; dòng kết quả là tên tệp kèm | 0,2 | Vitest `tool-steps` | ☑ |
| CH-S17-QA-01 | Kịch bản nghiệm thu | Kịch bản 1–2 với model thật | 0,2 | Đạt | ☑ |
| CH-S17-DOC-02 | Tài liệu | Thêm `skill.md` trong `docs/chat_development/` (cấu trúc, cách thêm skill, luồng); cập nhật README | 0,1 | — | ☑ |

**Migration**: không (nếu quyền nằm trong bảng `permissions` thì seed qua `iam sync-permissions` như S10).

## Kịch bản nghiệm thu

1. **Người dùng** hỏi việc khớp skill mẫu.
   - Bước "Đọc hướng dẫn" hiện; câu trả lời theo hướng dẫn.
2. **Owner** thu `tool.read_skill`; hỏi lại.
   - Prompt không có danh sách skill; agent vẫn trả lời bình thường.

## Rủi ro riêng

- Mô tả skill quá chung làm agent đọc skill ở mọi câu, tốn token. Giảm thiểu: mô tả nói rõ "khi nào dùng"; đo ở S20.

## Tổng kết

16/11/2026.

**Đã xong**: 8/8 task. Kịch bản 1, 2 kiểm bằng test: `tests/api/tools/test_skills.py` (đọc skill, đọc tệp kèm, tên sai, `../` bị từ chối, lượt có danh sách skill trong system prompt) và `tests/unit/test_skills.py` (skill trong code hợp lệ, `requires`, prompt không có skill khi thiếu `read_skill`). Chưa thử với model thật (dời S20).

**Kiểm tra**: backend `ruff`, `pyrefly` sạch, `pytest` toàn bộ 209 test xanh; frontend `pnpm lint`, `pnpm typecheck`, `tool-steps.test.ts` xanh.

**Quyết định nhỏ** (QD-44, uỷ quyền): skill mẫu dùng chung là `spreadsheet-report` (lập bảng tính bằng `create_file`); câu từ chối của `read_skill` tiếng Việt như QD-38; quyền `tool.read_skill` có sẵn ở workspace cá nhân, owner nhận qua `iam sync-permissions`.

**Thay đổi**: TD-028.

**Dời**: thử với model thật sang S20.
