# Lỗi

Cột *Nguồn*: **Có sẵn** là lỗi của code gốc, **Refactor** là lỗi do đợt này gây ra.

| Mã | Mức | Nguồn | Tóm tắt | Phát hiện | Test chặn tái phát | Task | Trạng thái |
| --- | --- | --- | --- | --- | --- | --- | --- |
| L-46 | Thấp | Có sẵn | 6 API danh sách trả 500 khi `page` quá lớn: `OFFSET` vượt `bigint` | Test hợp đồng, 27/12/2026 | `tests/api/test_bad_values.py` | BR-S0-BE-02 | Đã sửa (`a7a1331`) |
| L-47 | Thấp | Có sẵn | Ký tự NUL trong ô tìm chat hoặc tiêu đề chat gây 500: PostgreSQL không lưu được ký tự này | Test hợp đồng, 27/12/2026 | `tests/api/test_bad_values.py` | BR-S0-BE-02 | Đã sửa (`a7a1331`) |
| L-48 | Thấp | Có sẵn | `generated_tables.py` lệch schema một chú thích bảng `conversations` | Sinh lại rồi so, 27/12/2026 | `tests/integration/test_generated_tables.py` | BR-S0-BE-03 | Đã sửa (`de300cd`) |
| L-49 | Thấp | Có sẵn | 7 file sai định dạng (G-01); CI không chạy `ruff format --check` | Đo code gốc, 27/12/2026 | `gate.sh` | BR-S0-BE-01 | Đã sửa (`b0cba86`) |
| L-50 | Thấp | Có sẵn | CodeQL `js/xss-through-dom`: `web-preview.tsx` đưa địa chỉ người dùng gõ thẳng vào `iframe`. Không file nào dùng component này | CodeQL, 27/12/2026 | CodeQL | Ngoài đợt backend: xóa cùng 54 component thừa của frontend | Đã sửa 27/12/2026: xóa riêng file này, vì không ai dùng |
| L-51 | Trung bình | Có sẵn | Ba điều kiện bảo vệ không có test canh: tải file qua chat không chứa nó; chép chia sẻ của tổ chức khi không có quyền tạo chat; xóa object khi ghi database lỗi. Code đúng, nhưng làm mất thì không ai hay | Thử phá có chủ đích, 27/12/2026 | `tests/security/test_conversation_privacy.py`, `tests/api/shares/test_shares.py`, `tests/api/files/test_generated_files.py` | BR-S2-QA-01 | Đã sửa (`e5b6d29`, `a062ae1`) |
| L-52 | Trung bình | Có sẵn | Test API không dọn database trước khi chạy, nên đỏ hay xanh tùy test nào chạy trước; một test khác để hở kết nối cho test sau. Chạy song song (S1c) làm CI có thể đỏ ngẫu nhiên | Chạy hai nhóm test cạnh nhau, 27/12/2026 | `tests/fixtures/client.py` dùng `db`; đã chạy cả bộ theo thứ tự ngẫu nhiên | BR-S2-QA-01 | Đã sửa (`9c2b6c8`) |
| L-53 | Trung bình | Có sẵn | 11 luật về quyền trong tổ chức không có test canh: API vai trò, API thành viên, xem và thu hồi lời mời, gán vai trò vượt quyền mình, lời mời hết hạn, vai trò của người đã rời. Code đúng | Thử phá có chủ đích, 27/12/2026 | `tests/security/test_organization_administration.py` | BR-S3-QA-01 | Đã sửa (`dbdfcfa`) |
| L-54 | Trung bình | Có sẵn | Không có test canh: danh sách, tìm kiếm, xuất chat chỉ trong workspace đang mở; tổ chức đã đóng không hiện chat chia sẻ. Code đúng, nhưng làm mất thì không ai hay | Thử phá có chủ đích, 27/12/2026 | `tests/security/test_workspace_isolation.py`, `tests/api/conversations/test_participants.py` | BR-S4-QA-01 | Đã sửa (`7d5f91f`) |
| L-55 | Trung bình | Có sẵn | `backend/AGENTS.md` chỉ sai cách làm: lệnh nạp `schema.sql` khi diễn tập migration dừng ngay ở lỗi đầu; `dbmate up --no-dump-schema` báo sai cú pháp; URL `asyncpg` trong khi code chỉ nhận `psycopg`; thứ tự ghi file khi hoàn tất upload ngược với code | Agent độc lập đối chiếu tài liệu với code, 27/12/2026 | Không có test; hai lệnh đã chạy thử trên database tạm | BR-S6-DOC-02 | Đã sửa (`daee55b`) |
| L-56 | Cao | Có sẵn | Giới hạn tốc độ gọi Redis không có thời hạn: Redis nhận kết nối nhưng không trả lời thì đăng nhập và mọi API có giới hạn đều treo mãi | Viết test cho nhánh lỗi, 27/12/2026 | `tests/api/agent/test_redis_failures.py` | BR-S7-BE-01 | Đã sửa (`15a1b5c`) |
| L-57 | Trung bình | Có sẵn | Mở lại chat có lượt đang chạy khi Redis chết trả 500, khi Redis im lặng thì treo; thiết kế ghi là chỉ còn phần đã lưu | Viết test cho nhánh lỗi, 27/12/2026 | `tests/api/agent/test_redis_failures.py` | BR-S7-BE-01 | Đã sửa (`15a1b5c`) |
| L-58 | Trung bình | Có sẵn | Fixture chọn cổng trống cho PostgreSQL rồi mới chạy `initdb`; tiến trình khác giành mất cổng thì cả một tiến trình test đỏ. Chạy song song (S1c) làm dễ gặp hơn | Cổng đỏ 137 lỗi, đọc `pg.log`, 27/12/2026 | `tests/integration/test_disposable_postgres.py` | BR-S7-QA-02 | Đã sửa (`fb48441`) |
| L-60 | Cao | Có sẵn | Database lỗi đúng lúc lưu câu trả lời: câu trả lời mất, lượt kẹt `running`, chat từ chối câu hỏi mới tới khi bấm dừng | Rà lại kiến trúc, dựng lại trên PostgreSQL thật, 27/12/2026 | `tests/api/conversations/test_turns.py` | PR sửa lỗi chạy thật | Đã sửa |
| L-61 | Cao | Có sẵn | "Đăng xuất mọi nơi" bằng access token không thấy phiên đang làm mới token cùng lúc: phiên đó vẫn sống | Rà lại kiến trúc, dựng lại trên PostgreSQL thật, 27/12/2026 | `tests/api/auth/test_auth.py` | PR sửa lỗi chạy thật | Đã sửa |
| L-62 | Trung bình | Có sẵn | Gửi thư mời khi transaction còn mở, vì đọc thêm sau commit: máy chủ thư treo thì cạn kết nối | Rà lại kiến trúc, dựng lại trên PostgreSQL thật, 27/12/2026 | `tests/api/auth/test_slow_work.py` | PR sửa lỗi chạy thật | Đã sửa |
| L-63 | Trung bình | Có sẵn | Đăng nhập, đặt lại mật khẩu, đăng ký qua lời mời băm mật khẩu trong lúc khóa dòng | Rà lại kiến trúc, dựng lại trên PostgreSQL thật, 27/12/2026 | `tests/api/auth/test_slow_work.py` | PR sửa lỗi chạy thật | Đã sửa |
| L-64 | Trung bình | Có sẵn | Dừng lượt, xóa chat, cho thành viên rời: giữ kết nối, có khi cả khóa dòng, trong lúc chờ tới 5 giây mỗi lượt | Rà lại kiến trúc, dựng lại trên PostgreSQL thật, 27/12/2026 | `tests/api/conversations/test_stop.py` | PR sửa lỗi chạy thật | Đã sửa |
| L-65 | Trung bình | Có sẵn | Process chết giữa lúc ghi `stored_files` và ghi object: gọi `complete` lại nhận 409, file vẫn đính kèm được và làm hỏng mọi lượt sau trong nhánh | Rà lại kiến trúc, dựng lại trên PostgreSQL thật, 27/12/2026 | `tests/api/files/test_files.py` | PR sửa lỗi chạy thật | Đã sửa |
| L-66 | Thấp | Có sẵn | Hai người sửa một vai trò cùng lúc: người sau nhận nhầm `role_name_taken` | Rà lại kiến trúc, dựng lại trên PostgreSQL thật, 27/12/2026 | `tests/api/organizations/test_roles.py` | PR sửa lỗi chạy thật | Đã sửa |
| L-67 | Thấp | Có sẵn | Mời lại một người đúng lúc họ đang nhận lời mời: hai bên khóa ngược thứ tự, PostgreSQL hủy một bên và trả `data_conflict` | Rà lại kiến trúc, 27/12/2026 | `tests/api/organizations/test_members.py` | PR hợp đồng module | Đã sửa |
| L-68 | Trung bình | Có sẵn | Chia sẻ chat báo `conversation_busy` cho mọi lỗi database và không ghi log, kể cả khi mất kết nối | Rà lại kiến trúc, 27/12/2026 | `tests/api/shares/test_shares.py` | PR hợp đồng module | Đã sửa |
| L-69 | Thấp | Có sẵn | Thử model ở trang quản trị giữ transaction tới 30 giây trong lúc chờ nhà cung cấp | Rà lại kiến trúc, 27/12/2026 | `tests/api/llm/test_admin.py` | PR hợp đồng module | Đã sửa |
| L-70 | Thấp | Có sẵn | Mô tả API của `resume` ghi payload câu hỏi là `answer`; code đòi `answers`. Chú thích sai này có cả trong client frontend sinh ra | Rà lại kiến trúc, 27/12/2026 | OpenAPI so từng byte | PR hợp đồng module | Đã sửa |

## Mẫu ghi

```markdown
| L-xx | Nghiêm trọng/Cao/Trung bình/Thấp | Có sẵn/Refactor | <tóm tắt> | <cách phát hiện, ngày> | <đường dẫn test> | BR-S<n>-<lớp>-<số> | Mở/Đã sửa (<commit>)/Chấp nhận |
```
