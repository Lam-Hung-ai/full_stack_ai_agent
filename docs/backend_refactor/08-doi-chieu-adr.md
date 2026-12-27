# 08. Đối chiếu với bộ thiết kế

Kit có 17 ADR, cả 17 đang ở trạng thái **Proposed**. Kit cũng ghi rằng quy định đã duyệt của dự án được ưu tiên. Vì vậy
bảng này nói rõ áp dụng gì, khác gì và vì sao, thay vì coi mọi điều của kit là bắt buộc.

| Mã | Quy tắc | Trước | Sau | Ghi chú |
| --- | --- | --- | --- | --- |
| A01 | Một bản phát hành, chia module bên trong | Đạt | Đạt | |
| A02 | Module là chủ sở hữu có quy tắc bất biến riêng | Một phần | Đạt | Cắt `files`, gộp nhóm tổ chức và `users` |
| A03 | Phụ thuộc một chiều, chỉ dùng phần công khai | Không | Đạt | Tach kiểm tra |
| A04 | Bên trong đơn giản, `__init__.py` tối giản | Một phần | Đạt | |
| A05 | Hợp đồng rõ: đầu vào, lỗi, hiệu ứng | Phần lớn | Đạt | Hàm tham gia transaction ghi rõ trong docstring |
| A06 | `config`, `common`, `infrastructure` đúng vai | Không | Đạt | |
| A07 | Chung một database quan hệ | Đạt | Đạt | |
| A08 | Mỗi bảng một chủ ghi | Không | Đạt trong code | Không có rào ở tầng database; chỗ database tự ghi chéo đã khai báo |
| A09 | Đọc chéo có chủ đích | Có, không ghi lại | Đạt | [07](07-so-huu-du-lieu.md#ngoại-lệ-đọc) |
| A10 | Kiểm tra quyền ở nghiệp vụ, không chỉ HTTP | Đạt | Đạt | |
| A11 | Một gốc transaction | Phần lớn | Đạt | `SessionLocal` toàn cục trong service được bỏ |
| A12 | Gọi lại không nhân đôi hiệu ứng | Đạt | Đạt | Copy có `client_request_id` và lease |
| A13 | Mặc định gọi trực tiếp | Đạt | Đạt | |
| A14 | Việc quan trọng phải phục hồi được | Chấp nhận rủi ro | Không đổi | Lượt mất khi process chết: RR-01, RR-10 đã được chấp nhận |
| A15 | Migration có phiên bản, tương thích | Đạt | Đạt | Đợt này không có migration |
| A16 | Vai trò runtime tách rõ | Đạt | Đạt | Chỉ có API và CLI |
| A17 | Vận hành: pool, health, tắt êm | Một phần | Tốt hơn | Thêm đóng pool, giới hạn thời gian truy vấn và kết nối; còn khoảng trống bên dưới |
| A18 | Máy kiểm tra ranh giới | Không | Đạt | [06](06-ranh-gioi-va-kiem-soat.md) |
| A19 | Quyết định có ghi lại | Đạt | Đạt | Dùng nhật ký QD sẵn có |

**Rà lại 27/12/2026:** cột "Sau" từng ghi quá tay. A03, A05, A06, A10 chỉ đạt từ TD-043, A08 và A18 từ TD-044
([nhật ký thay đổi](nhat-ky/thay-doi.md)); A11, A12 chỉ đạt sau khi sửa L-60 đến L-69 ([nhật ký lỗi](nhat-ky/loi.md)). A14 và A17 vẫn như bảng ghi: chấp
nhận rủi ro, và còn các khoảng trống vận hành bên dưới.

"Đạt" ở đây nghĩa là đạt trong phạm vi đã kiểm tra bằng code và test, không phải chứng nhận sẵn sàng production.

## Cố ý khác kit

| Kit | Dự án | Lý do |
| --- | --- | --- |
| SQLAlchemy ORM, `models.py` trong từng module | `generated_tables.py` sinh từ schema | Đã chốt trong `backend/AGENTS.md` §3, §9; schema dùng trigger, partial index |
| Alembic | dbmate, SQL thuần | Đã chốt; có test chạy lại migration |
| Repository là tùy chọn | Bắt buộc | Quy định hiện hành, và là nơi duy nhất được dùng định nghĩa bảng |
| `bootstrap/` | Giữ `main.py` và `tools/` | Kit ghi không bắt buộc khi hai chỗ này đủ |
| Service nhận `session_factory`, tự mở transaction | Service nhận `AsyncSession` của request | Mẫu đang dùng nhất quán. Quy tắc một gốc commit vẫn giữ |
| Bắt đầu bằng một công cụ kiểm tra | Tach và import-linter | Theo yêu cầu của bạn; thử thật cho thấy mỗi cái bắt được thứ cái kia để lọt |
| Bộ ADR 0001–0017 | Nhật ký `QD-xx` | Một nơi ghi quyết định; không tạo hệ thống thứ hai |

## Khoảng trống ngoài phạm vi

Phát hiện khi đối chiếu, **không** gộp vào đợt này:

| Mã kit | Khoảng trống | Gợi ý |
| --- | --- | --- |
| A08, A15 | `.env.example` dùng chung một tài khoản database cho app và migration. Chưa rõ production đang cấu hình ra sao | Tách tài khoản chạy app (không có quyền DDL) và tài khoản migration |
| A17 | Chỉ có `/health` kiểm tra process sống, không kiểm tra database hay Redis | Thêm endpoint readiness |
| A17 | `van-hanh.md` không nhắc tới sao lưu, khôi phục hay mục tiêu SLO, RPO, RTO | Chốt và diễn tập trước khi go-live |
| A17 | Số kết nối tối đa mỗi process là 15 (pool 10, tràn 5) | Tính tổng theo số process và lúc triển khai cuốn chiếu |
