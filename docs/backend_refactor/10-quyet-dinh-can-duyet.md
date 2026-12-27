# 10. Quyết định của đợt refactor

**Trạng thái: bạn đã duyệt cả năm quyết định ngày 27/12/2026**, theo phương án ghi ở dòng "Đề xuất". Sổ theo dõi là
[nhat-ky/quyet-dinh.md](nhat-ky/quyet-dinh.md); file này giữ bối cảnh và lý do.

## Năm quyết định đã chốt

### QD-48: Gộp `users` vào `auth`

- **Bối cảnh:** `users` có một route đọc. Mọi thao tác ghi bảng `users` nằm ở `auth`.
- **Lựa chọn:** (a) gộp; (b) giữ `users` và chuyển mọi thao tác ghi sang đó; (c) giữ nguyên.
- **Đề xuất:** (a). Tạo tài khoản, xác minh email và đăng nhập luôn đi cùng dòng `users` trong một transaction.
- **Hệ quả:** URL `/users/me` không đổi. Sửa danh sách module nền tảng đã chốt trong `backend/AGENTS.md`.
- **Xem lại khi:** có quản lý hồ sơ hoặc màn hình quản trị người dùng.

### QD-49: Gộp `members` và quản trị vai trò vào `organizations`

- **Bối cảnh:** Quy tắc "luôn còn owner" trải trên ba bảng, hai module cùng ghi một bảng.
- **Lựa chọn:** (a) gộp, `authorization` chỉ còn kiểm tra quyền; (b) giữ ba module, giao bảng gán vai trò cho
  `authorization`; (c) giữ nguyên.
- **Đề xuất:** (a). Cách (b) buộc `authorization` mở nhiều hàm chỉ để phục vụ `members`.
- **Hệ quả:** URL không đổi. Sửa danh sách module nền tảng đã chốt. Đây là bước chuyển nhiều dòng nhất.
- **Có thể hoãn:** có. Các bước khác không phụ thuộc; nếu hoãn, cấu hình ranh giới phải giữ `members` và một ngoại lệ.

### QD-50: Tách `infrastructure` khỏi `common`

- **Bối cảnh:** `common` import module nghiệp vụ, `config` import `common`.
- **Lựa chọn:** (a) tách đúng theo kit; (b) giữ `common`, `database`, chỉ gỡ vòng.
- **Đề xuất:** (a), vì bạn yêu cầu tuân thủ toàn bộ kiến trúc. Nhờ đó máy kiểm tra được quy tắc "`common` không phụ thuộc gì".
- **Đánh đổi:** khoảng 120 file đổi dòng import. Cách (b) đụng ít file hơn nhiều mà vẫn hết vòng, nhưng ranh giới
  `common` mờ hơn.

### QD-51: Kiểm tra ranh giới bằng Tach và import-linter

- **Bối cảnh:** `AGENTS.md` đã có luật nhưng vi phạm vẫn lọt.
- **Lựa chọn:** (a) cả hai; (b) chỉ Tach; (c) chỉ import-linter.
- **Đề xuất:** (a). Bảng thử ở [06](06-ranh-gioi-va-kiem-soat.md) cho thấy mỗi công cụ bắt được lỗi mà công cụ kia để lọt.
- **Hệ quả:** thêm 12 gói vào nhóm dev và lockfile, ngay từ S0 để đo tiến độ; CI chỉ bật ở S5. Thêm module mới phải
  sửa hai file cấu hình.

### QD-52: Cổng chất lượng cưỡng chế, bản rút gọn

- **Bối cảnh:** CI hiện xanh với 6 API trả 500, và `main` không được bảo vệ nên CI đỏ vẫn merge được.
- **Lựa chọn:** (a) bản rút gọn ở [12](12-cong-chat-luong.md); (b) chỉ bật các thiết lập GitHub; (c) giữ CI hiện tại.
- **Đề xuất:** (a). Bốn gói dev mới, một lệnh, bốn file test nhỏ. Các công cụ khác đã thử và loại, có ghi lý do.
- **Cần bạn làm:** bảo vệ `main`, bật CodeQL và Dependabot trên GitHub.

## Không cần QD

Cắt `files`, thêm `transcripts`, bỏ logic khỏi `__init__.py`, đóng engine khi tắt app: đây là sửa code cho đúng luật đã
có trong `backend/AGENTS.md`.

## Câu hỏi

Bạn chưa trả lời riêng các câu này, nên đang áp dụng mặc định. Câu hỏi còn chờ bạn ở
[nhat-ky/quyet-dinh.md](nhat-ky/quyet-dinh.md#câu-hỏi-chờ-chốt).

| Câu hỏi | Mặc định đang áp dụng |
| --- | --- |
| Làm trên nhánh nào? | `refactor-2`, nhánh hiện tại |
| Một lần hay chia đợt? | Một nhánh, commit theo task, gộp một lần khi mọi sprint xanh |
| Có nhánh nào khác đang sửa `members/`, `files/`, `common/` không? | Coi như không |
| S3 làm luôn hay hoãn? | Làm luôn |
| `orjson` có lỗ hổng chưa có bản vá: chấp nhận tạm? | Chấp nhận; Dependabot báo khi có bản vá |
| Có dùng GitLab thật không, hay chỉ GitHub? | Giữ cả hai |
