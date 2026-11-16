# Sprint 15: Khung tool

| | |
| --- | --- |
| Thời gian | 24/11 – 26/11/2026 (dự kiến) |
| Nhánh | `main` (QD-36) |
| Phụ thuộc | S14 |
| Ước lượng | 3 nc |
| Mốc | — (M-G sau S17) |
| Use case | T07 |
| Câu hỏi phải chốt trước | Q-16, đã chốt (QD-38) |

Nguồn hr-ai: `03a9910a` (9A: nền tool), `244bbb48` (S14 của hr-ai: tool cho LLM); file `ai/tools/registry.py`, `results.py`, `permissions.py`, `__init__.py`, `clock.py`, `files.py`; `tests/chat/tools/conftest.py`.

## Mục tiêu

1. Mỗi tool khai một `ToolSpec(tool, requires, requires_any, available)`. Lượt chỉ nhận tool khi người hỏi có `tool.<tên>` **và** đủ quyền của spec **và** dịch vụ của tool đã cấu hình; kiểm lại trước mỗi lần gọi.
2. Tool báo từ chối bằng `ToolError` (hay service ném `DomainError`) thì model nhận kết quả lỗi để nói lại với người dùng, lượt không hỏng.
3. Kết quả tool có dạng chung: danh sách `{items, total, shown, url}`, một bản ghi `{item, url}`; giá trị luôn JSON được.
4. Model thấy mô tả từng tham số; id nhận dạng chuỗi, sai thì nhận câu lỗi dễ sửa.
5. `get_current_time` trả giờ theo múi giờ cấu hình kèm `day_label`.

## Không làm

- Tool nghiệp vụ HR của hr-ai.
- Skill (S17), tool web (S18), thẻ kết quả ở frontend (S19).

## Task

| Mã | Việc | Chi tiết | Nc | Nghiệm thu | Trạng thái |
| --- | --- | --- | --- | --- | --- |
| CH-S15-DOC-01 | Bắt đầu sprint | Ghi `BẮT ĐẦU`; rà rủi ro; kiểm Q-16 | 0,1 | Dòng thời gian có dòng bắt đầu | ☑ |
| CH-S15-BE-01 | `ToolSpec` và registry | `ai/tools/registry.py` (`TOOL_RESOURCE`, `ToolSpec`, `usable`, `offered`); `ai/tools/__init__.py` dựng `SPECS_BY_NAME`, `TOOLS` từ danh sách spec, báo lỗi khi trùng tên; `turns.py` lọc tool lúc dựng lượt và trong `_tool_allowed` bằng `offered`, quyền lấy qua `AuthorizationService` của workspace | 0,8 | Test: thiếu `tool.x` hoặc thiếu quyền `requires` → tool không được đưa, gọi ép bị từ chối; `available()` sai → không đưa; workspace cá nhân vẫn có tool chung | ☑ |
| CH-S15-BE-02 | Lỗi tool thành kết quả | `ai/tools/results.py`: `ToolError`, `tool_error(DomainError)` theo bảng mã HTTP; `ToolPermissionMiddleware` bắt `ToolError`, `DomainError` trả `ToolMessage(status="error")`; câu `DENIED`, `DECLINED` theo Q-16 | 0,4 | Test: tool ném `ToolError` → bước lỗi, lượt `completed`, model nhận câu lỗi | ☑ |
| CH-S15-BE-03 | Helper kết quả | `results.py`: `plain` (datetime theo múi giờ, Decimal, UUID…), `pick`, `listing`, `single`, `uuid_arg`, `optional_uuid_arg`, `day_label`, `fold` | 0,4 | Unit test từng hàm | ☑ |
| CH-S15-BE-04 | Mô tả tham số | `@tool(parse_docstring=True)` cho `create_file`, `get_current_time`, `ask_user`; docstring theo mục `Args:` | 0,2 | Test schema tool có `description` từng tham số | ☑ |
| CH-S15-BE-05 | Giờ của tool | `APP_TIMEZONE` (mặc định `Asia/Ho_Chi_Minh`); `get_current_time` trả `{now, day_label}`; prompt `chat.md` thêm đoạn chung: ngày giờ theo múi giờ của kết quả tool, không tự tính thứ, hỏi bằng `ask_user` thay vì hỏi cuối câu trả lời, chỉ trả lời từ kết quả tool, không viết link tool không đưa | 0,4 | Test 0h–7h giờ Việt Nam trả đúng ngày; prompt load được | ☑ |
| CH-S15-FE-01 | Hiển thị bước tool | `utils/tool-steps.ts` đọc `get_current_time` dạng mới (giữ đọc chuỗi cũ của lượt đã lưu); bước lỗi hiện câu lỗi | 0,2 | Vitest dạng cũ và mới | ☑ |
| CH-S15-QA-01 | Khung test tool | `tests/.../tools/conftest.py`: `call_tool(name, args, headers=)`, `offered_tools(headers)` chạy tool trong một lượt thật với model giả; mẫu test cho `create_file` | 0,4 | Test mẫu xanh; hướng dẫn thêm tool ghi trong `hien-thi-lam-viec-agent.md` | ☑ |
| CH-S15-DOC-02 | Cập nhật tài liệu | `hien-thi-lam-viec-agent.md` (cách thêm tool: spec, quyền, nhãn), `database-decisions.md` §4 nếu đổi cách khai quyền tool | 0,1 | — | ☑ |

**Migration**: không (quyền tool vẫn khai trong `authorization/catalog.py`).

## Kịch bản nghiệm thu

1. **Owner** thu quyền `tool.create_file` của vai trò Member; **Member** xin "xuất bảng này ra Excel".
   - Agent không có tool tạo tệp và nói không làm được; không có bước lỗi quyền.
2. **Người dùng** hỏi "hôm nay thứ mấy" lúc 6h sáng giờ Việt Nam.
   - Trả lời đúng ngày, đúng thứ.

## Rủi ro riêng

- `parse_docstring` báo lỗi khi docstring không theo mẫu Google. Giảm thiểu: test schema của mọi tool.

## Tổng kết

16/11/2026.

**Đã xong**: 8/8 task. Kịch bản 1 là `test_member_without_the_grant_never_sees_the_tool` và `test_a_tool_without_its_service_or_permission_is_neither_offered_nor_run`; kịch bản 2 là `test_day_label_names_the_local_day` (23:30 UTC thứ Năm là sáng thứ Sáu giờ Việt Nam) và `test_the_clock_gives_the_local_time_and_the_day`.

**Kiểm tra**: backend `ruff check`, `ruff format --check`, `pyrefly check` sạch, `pytest` toàn bộ 183 test xanh (thêm 12); frontend `pnpm lint`, `pnpm typecheck`, `tool-steps.test.ts` xanh.

**Quyết định nhỏ** (QD-42, uỷ quyền): múi giờ cấu hình bằng `APP_TIMEZONE` (IANA, mặc định `Asia/Ho_Chi_Minh`) thay cho độ lệch cố định của hr-ai; khung test tool đặt ở `tests/api/tools/` với fixture `extra_tool` để thêm spec tạm trong test; prompt chung bỏ phần riêng của HR, giữ luật ngày giờ, `ask_user`, trả lời từ kết quả, link.

**Thay đổi**: TD-026.

**Dời**: không.
