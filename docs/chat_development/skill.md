# Skill (hướng dẫn cho agent)

Skill là hướng dẫn cách làm **một loại việc** mà agent chỉ đọc khi câu hỏi cần. System prompt chỉ liệt kê tên và mô tả một dòng của mỗi skill; khi câu hỏi khớp, agent gọi `read_skill` để lấy toàn bộ hướng dẫn, rồi đọc thêm tệp kèm nếu hướng dẫn trỏ tới. Nhờ vậy prompt không phình theo số skill. Làm ở S17, theo bản của hr-ai (`hr-ai/docs/chat/09-skill.md`).

Ở giao diện skill gọi là **"hướng dẫn"**.

## 1. Nguyên tắc

- Skill là **file trong code** (`backend/src/app/modules/ai/skills/<tên>/SKILL.md` kèm tệp tham khảo), qua review như code, deploy cùng backend. Không bảng database, không trang quản trị, không skill riêng của workspace.
- Một quyền `tool.read_skill` (workspace cá nhân có sẵn; vai trò owner nhận qua `uv run iam sync-permissions`, vai trò khác gán ở màn Vai trò).
- Skill **không cấp thêm quyền**: agent vẫn chỉ có công cụ theo quyền của người hỏi. Skill có `requires` mà lượt thiếu công cụ đó thì không có trong danh sách.

## 2. Cấu trúc

```text
backend/src/app/modules/ai/skills/
├── __init__.py                 # parse(), load_skills(), catalog()
└── spreadsheet-report/
    ├── SKILL.md                # front matter + hướng dẫn
    └── references/
        └── layout.md           # tệp kèm, đọc khi hướng dẫn bảo
```

Front matter của `SKILL.md`, mỗi khoá một dòng `khoá: giá trị`:

| Khoá | Nghĩa |
| --- | --- |
| `name` | Tên truyền vào `read_skill`; trùng tên thư mục, `a-z0-9` nối bằng `-` |
| `title` | Tên tiếng Việt, hiện trên dòng bước ("Lập bảng tính") |
| `description` | Khi nào dùng, viết cho model (tiếng Anh như prompt), tối đa 1 024 ký tự; nằm trong system prompt của mọi lượt có `read_skill` |
| `requires` | Không bắt buộc. Tên công cụ skill cần, cách nhau bằng dấu phẩy (`requires: create_file`) |

Sau front matter là hướng dẫn (tiếng Anh, kèm từ tiếng Việt cần dùng nguyên văn). Mọi tệp `.md` khác trong thư mục là tệp kèm, gọi theo đường dẫn tương đối. Skill sai (thiếu front matter, tên khác thư mục, mô tả quá dài, tệp được nhắc tới không có) bị test `test_every_skill_in_code_is_valid` chặn.

## 3. Luồng chạy

1. Lượt có `read_skill` và có ít nhất một skill đủ `requires`: `agents/chat.py::system_prompt` nối `skills.catalog(tool_names)` vào cuối `prompts/chat.md` (cách dùng skill và danh sách `- <name>: <description>`).
2. Câu hỏi khớp: agent gọi `read_skill(name)`, nhận `{name, title, instructions, files}`.
3. Hướng dẫn trỏ tới tệp kèm: `read_skill(name, file)`, nhận `{name, title, file, content}`.
4. Agent làm theo hướng dẫn bằng các công cụ nó vốn có.

Tên hay tệp không có: `ToolError` tiếng Việt kèm danh sách những gì có. Tệp chỉ tra theo danh sách đã nạp, nên không đọc được gì ngoài thư mục skill (`../`). Skill nạp một lần mỗi process (`functools.cache`): sửa skill thì khởi động lại backend. Không còn skill nào thì `read_skill` tự ẩn (`ToolSpec.available`).

## 4. Skill hiện có

| Tên | Tiêu đề | Cần | Nội dung |
| --- | --- | --- | --- |
| `spreadsheet-report` | Lập bảng tính | `create_file` | Lập tệp Excel/CSV từ dữ liệu trong hội thoại, tệp đính kèm hay kết quả công cụ: cột, mỗi bản ghi một dòng, số và ngày, dòng tổng, tên tệp. Tệp kèm `references/layout.md` |

## 5. Thêm một skill

1. Tạo thư mục `skills/<tên>/` với `SKILL.md` (front matter đủ `name`, `title`, `description`; `requires` nếu cần công cụ).
2. Viết hướng dẫn ngắn, chia mục; phần dài (bảng, mẫu) để ở `references/*.md` và nhắc tên tệp trong backtick.
3. Chạy `uv run pytest tests/unit/test_skills.py tests/api/tools/test_skills.py`.
4. Thử một câu hỏi khớp skill với model thật; xem dòng bước "Đọc hướng dẫn".

## Lịch sử cập nhật

| Ngày | Nội dung |
| --- | --- |
| 16/11/2026 | Tạo ở S17 |
