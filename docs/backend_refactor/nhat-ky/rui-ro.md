# Rủi ro và nợ kỹ thuật

Rà lại khi bắt đầu và khi kết thúc mỗi sprint.

| Mã | Loại | Mô tả | Khả năng | Ảnh hưởng | Giảm thiểu | Trạng thái | Lần rà gần nhất |
| --- | --- | --- | --- | --- | --- | --- | --- |
| RR-23 | Rủi ro | S1 đổi 124 file: nhánh khác đang sửa `common/`, `members/`, `files/` sẽ xung đột rename | Trung bình | Trung bình | Không mở nhánh khác ở ba vùng đó; cần thì merge `main` ngay trước S1 và S3 | Đã xử lý | 27/12/2026 |
| RR-24 | Rủi ro | `monkeypatch` hoặc lớp bảo vệ của fixture trỏ tên module cũ: test vẫn xanh nhưng không còn canh gì | Trung bình | Cao | Bảng đích ở [03](../03-ban-do-file.md#test); tìm chuỗi `"app.` trong `tests/` sau mỗi lần dời | Đã xử lý | 27/12/2026 |
| RR-25 | Rủi ro | S2 viết lại đường đi của file và quyền tải về: sai một điều kiện là lộ file | Thấp | Nghiêm trọng | Test hợp đồng có người ngoài và đồng nghiệp cùng tổ chức; đọc kỹ ba chỗ ghi trong file sprint S2. Đã thử phá 11 điều kiện, test bắt đủ (S2) | Đã xử lý | 27/12/2026 |
| RR-26 | Nợ kỹ thuật | `orjson` 3.13.0 có 4 lỗ hổng, mức tới 9,8, chưa có bản vá; đi theo LangGraph và LangSmith | Trung bình | Cao | Chưa có gì để nâng; Dependabot đã bật, sẽ báo khi có bản vá | Theo dõi | 27/12/2026 |
| RR-27 | Rủi ro | CI mới chưa chạy lần nào trên máy chủ GitLab; trên GitHub đã xanh ở mọi PR của đợt refactor. Từ khi `main` được bảo vệ, CI đỏ vì khác môi trường sẽ chặn merge | Trung bình | Thấp | Xem ngay lần push đầu tiên; `gate.sh` đã chạy được ở máy cá nhân | Mở | 27/12/2026 |
| RR-28 | Nợ kỹ thuật | Lệnh `iam` và `storage` không có test tự động; S2, S3 còn sửa chúng | Trung bình | Trung bình | Chạy tay trên database tạm sau mỗi lần sửa; S3 đã thêm test cho cả hai: `tests/integration/test_commands.py` | Đã xử lý | 27/12/2026 |
| RR-29 | Nợ kỹ thuật | Đang xem một lượt chạy mà Redis im lặng giữa chừng: luồng đứng yên tới khi trình duyệt nối lại. Lượt vẫn chạy và được lưu | Thấp | Thấp | Đã đặt thời hạn cho lệnh đọc trong `ConnectService._tail`: quá hạn thì kết thúc luồng, trang tự hỏi lại lịch sử cho tới khi lượt được lưu. Test ở `test_redis_failures.py` | Đã xử lý | 27/12/2026 |
| RR-30 | Nợ kỹ thuật | PyMuPDF theo AGPL-3.0 hoặc license trả tiền: dự án này công khai nên dùng được, nhưng ai đưa code vào sản phẩm đóng thì phải mua license hoặc thay thư viện | Thấp | Trung bình | Đã ghi ở `README.md`; đổi thư viện đọc PDF nếu cần đóng nguồn | Theo dõi | 27/12/2026 |
| RR-31 | Nợ kỹ thuật | Rà lại theo kit: [08](../08-doi-chieu-adr.md) ghi "Đạt" quá tay. Còn lệch: dòng database làm hợp đồng giữa `files`, `conversations`, `shares`; câu hỏi chờ người dùng là dict không khai báo giữa `ai` và `conversations`; quản trị model chỉ kiểm tra quyền ở router; luật mật khẩu ở `common`, giới hạn đăng nhập ở `infrastructure`; trigger và khóa ngoại `CASCADE` ghi chéo module chưa có trong 07; hàng rào chưa thấy import động và việc nới cấu hình Tach; truy vấn chưa có giới hạn thời gian | Chắc chắn | Trung bình | Hai PR tiếp theo: hợp đồng và chỗ đặt luật; hàng rào, giới hạn thời gian và sửa 07, 08 | Đã xử lý (TD-043, TD-044) | 27/12/2026 |
| RR-32 | Rủi ro | PostgreSQL treo mà không chết (máy hay ổ đĩa đứng): request đang truy vấn chờ tới khi server tỉnh lại. `DB_STATEMENT_TIMEOUT_SECONDS` do server thi hành nên không giúp trong trường hợp này | Thấp | Cao | `/health/ready` trả 503 trong 2 giây để proxy ngừng gửi request mới; cảnh báo theo đó | Theo dõi | 27/12/2026 |

## Mẫu ghi

```markdown
| RR-xx | Rủi ro/Nợ kỹ thuật | <mô tả> | Thấp/TB/Cao/Chắc chắn | Thấp/TB/Cao/Nghiêm trọng | <giảm thiểu> | Mở/Theo dõi/Đã xử lý/Chấp nhận | dd/mm/yyyy |
```
