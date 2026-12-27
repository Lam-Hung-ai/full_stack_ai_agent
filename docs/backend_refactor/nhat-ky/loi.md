# Lỗi

Cột *Nguồn*: **Có sẵn** là lỗi của code gốc, **Refactor** là lỗi do đợt này gây ra.

| Mã | Mức | Nguồn | Tóm tắt | Phát hiện | Test chặn tái phát | Task | Trạng thái |
| --- | --- | --- | --- | --- | --- | --- | --- |
| L-46 | Thấp | Có sẵn | 6 API danh sách trả 500 khi `page` quá lớn: `OFFSET` vượt `bigint` | Test hợp đồng, 27/12/2026 | `tests/api/test_bad_values.py` | BR-S0-BE-02 | Đã sửa (`a7a1331`) |
| L-47 | Thấp | Có sẵn | Ký tự NUL trong ô tìm chat hoặc tiêu đề chat gây 500: PostgreSQL không lưu được ký tự này | Test hợp đồng, 27/12/2026 | `tests/api/test_bad_values.py` | BR-S0-BE-02 | Đã sửa (`a7a1331`) |
| L-48 | Thấp | Có sẵn | `generated_tables.py` lệch schema một chú thích bảng `conversations` | Sinh lại rồi so, 27/12/2026 | `tests/integration/test_generated_tables.py` | BR-S0-BE-03 | Đã sửa (`de300cd`) |
| L-49 | Thấp | Có sẵn | 7 file sai định dạng (G-01); CI không chạy `ruff format --check` | Đo code gốc, 27/12/2026 | `gate.sh` | BR-S0-BE-01 | Đã sửa (`b0cba86`) |
| L-50 | Thấp | Có sẵn | CodeQL `js/xss-through-dom`: `web-preview.tsx` đưa địa chỉ người dùng gõ thẳng vào `iframe`. Không file nào dùng component này | CodeQL, 27/12/2026 | CodeQL | Ngoài đợt backend: xóa cùng 54 component thừa của frontend | Mở |

## Mẫu ghi

```markdown
| L-xx | Nghiêm trọng/Cao/Trung bình/Thấp | Có sẵn/Refactor | <tóm tắt> | <cách phát hiện, ngày> | <đường dẫn test> | BR-S<n>-<lớp>-<số> | Mở/Đã sửa (<commit>)/Chấp nhận |
```
