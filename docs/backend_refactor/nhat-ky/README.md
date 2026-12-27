# Nhật ký refactor backend

Dùng chung cho mọi sprint ở [05-ke-hoach-sprint.md](../05-ke-hoach-sprint.md). File này giữ **dòng thời gian**, mỗi sự kiện một dòng; chi tiết
ở các file dưới đây.

| File | Ghi gì | Mã |
| --- | --- | --- |
| [thay-doi.md](thay-doi.md) | Thay đổi so với kế hoạch, thiết kế, phạm vi | `TD-xxx` |
| [loi.md](loi.md) | Lỗi có sẵn được tìm thấy và lỗi do refactor gây ra | `L-xx` |
| [quyet-dinh.md](quyet-dinh.md) | Quyết định và câu hỏi chờ chốt | `QD-xx`, `Q-xx` |
| [rui-ro.md](rui-ro.md) | Rủi ro, nợ kỹ thuật đang theo dõi | `RR-xx` |

**Mã đánh nối tiếp [nhật ký chat](../../chat_development/nhat-ky/README.md)**, để mỗi mã trong repository chỉ có một nghĩa. Nhật ký này bắt đầu từ
`QD-48`, `Q-19`, `TD-034`, `L-46`, `RR-23`. Trước khi lấy mã mới, xem mã cuối ở cả hai nơi.

`H-xx`, `G-xx` là mã của tài liệu khảo sát [01](../01-hien-trang.md); nhật ký trỏ tới, không đánh số lại.

## Luật ghi

1. **Ghi khi phát sinh**, không dồn tới cuối sprint.
2. Mỗi mục có ngày, sprint, mã task, và commit nếu có.
3. **Chỉ thêm, không sửa lịch sử.** Chỉ được cập nhật cột *Trạng thái*, *Lần rà gần nhất*. Ghi sai thì thêm mục mới "thay cho …".
4. Chỉ người dùng (PO) chuyển một quyết định sang `Chốt`.
5. Thay đổi làm lệch tài liệu 01 đến 12 thì sửa luôn file đó trong cùng commit và ghi `TD`.
6. Không ghi mật khẩu, token, API key hay dữ liệu cá nhân.

Mức độ dùng như [nhật ký chat](../../chat_development/nhat-ky/README.md#mức-độ-dùng-chung).

## Dòng thời gian

Loại: `BẮT ĐẦU`, `KẾT THÚC`, `LỖI`, `SỬA`, `THAY ĐỔI`, `QUYẾT ĐỊNH`, `CÂU HỎI`, `RỦI RO`, `PHÁT HÀNH`.

| Ngày | Sprint | Loại | Mã | Tóm tắt | Task / commit |
| --- | --- | --- | --- | --- | --- |
| 27/12/2026 | — | QUYẾT ĐỊNH | QD-48 → QD-52 | Người dùng duyệt năm quyết định và yêu cầu bắt đầu | — |
| 27/12/2026 | — | THAY ĐỔI | TD-034 | Chia kế hoạch thành S0 đến S7; tạo `sprints/`, `nhat-ky/` theo mẫu của hr-ai | — |
| 27/12/2026 | — | CÂU HỎI | Q-19 → Q-21 | Thiết lập GitHub, PR định dạng, license | — |
| 27/12/2026 | — | RỦI RO | RR-23 → RR-27 | Rủi ro ban đầu | — |
| 27/12/2026 | S0 | BẮT ĐẦU | — | Bắt đầu Sprint 0 | BR-S0-DOC-01 |
| 27/12/2026 | S0 | LỖI | L-46 → L-49 | Bốn lỗi có sẵn trong code gốc | BR-S0-QA-01 |
| 27/12/2026 | S0 | SỬA | L-49 | Định dạng 7 file, cây cú pháp không đổi | BR-S0-BE-01, `b0cba86` |
| 27/12/2026 | S0 | SỬA | L-46, L-47 | Giá trị PostgreSQL không chứa được trả 422 thay vì 500 | BR-S0-BE-02, `a7a1331` |
| 27/12/2026 | S0 | SỬA | L-48 | Sinh lại `generated_tables.py` | BR-S0-BE-03, `de300cd` |
| 27/12/2026 | S0 | THAY ĐỔI | TD-035 | Chạy test tuần tự là mặc định của `gate.sh` tới S1c | BR-S0-QA-02 |
| 27/12/2026 | S0 | KẾT THÚC | — | Xong 9/10 task; 408 test xanh; OpenAPI không đổi; còn BR-S0-OPS-03 chờ Q-19 | — |
| 27/12/2026 | S0 | PHÁT HÀNH | — | Commit Sprint 0 trên `refactor-2`, chưa push | `e7340fd` |
| 27/12/2026 | S0 | QUYẾT ĐỊNH | Q-19 | Người dùng cho phép bật thiết lập GitHub bằng `gh` | BR-S0-OPS-03 |
| 27/12/2026 | S0 | THAY ĐỔI | TD-036 | Đã bật bảo vệ `main`, CodeQL, Dependabot; sửa ghi chép về SonarCloud | BR-S0-OPS-03 |
| 27/12/2026 | S0 | LỖI | L-50 | Một cảnh báo CodeQL ở component frontend không ai dùng | BR-S0-OPS-03 |
| 27/12/2026 | S0 | KẾT THÚC | — | Xong nốt task còn lại, 10/10 | — |
| 27/12/2026 | S0 | PHÁT HÀNH | Q-20, TD-037 | Mở PR #4 `refactor-s0` vào `main` | BR-S0-QA-02 |
| 27/12/2026 | S1 | BẮT ĐẦU | — | Người dùng đồng ý bắt đầu; rà RR-23, RR-24: không có nhánh nào khác đang sửa ba vùng đó | — |
| 27/12/2026 | S1 | THAY ĐỔI | TD-038 | Xóa file mẫu đã cài khỏi `mau/`; cập nhật cả PR #4 | BR-S0-QA-02 |
| 27/12/2026 | S1 | RỦI RO | RR-27, RR-28 | CI mới xanh trên GitHub ở PR #4; hai lệnh CLI chưa có test tự động | — |
| 27/12/2026 | S1 | KẾT THÚC | — | Xong 8/8 task; 412 test xanh, chạy song song; Tach 167 → 70 | — |
| 27/12/2026 | S1 | PHÁT HÀNH | — | Commit Sprint 1 trên `refactor-2` | `c0e59ca` |
| 27/12/2026 | — | QUYẾT ĐỊNH | QD-53 | Mỗi sprint một PR, CI xanh thì agent tự merge rồi làm tiếp | — |
| 27/12/2026 | S0 | PHÁT HÀNH | — | PR #4 merge vào `main` | `cc7adf1` |
| 27/12/2026 | S1 | PHÁT HÀNH | — | PR #5 merge vào `main` | `45d1b1b` |
| 27/12/2026 | S2 | BẮT ĐẦU | — | Bắt đầu Sprint 2 | — |
| 27/12/2026 | S2 | LỖI | L-51 | Ba điều kiện bảo vệ file không có test canh; đã thêm test | BR-S2-QA-01 |
| 27/12/2026 | S2 | LỖI | L-52 | Test phụ thuộc thứ tự chạy; đã sửa ở fixture | BR-S2-QA-01 |
| 27/12/2026 | S2 | KẾT THÚC | RR-25 | Xong 8/8 task; 415 test xanh; Tach 70 → 55 | — |
| 27/12/2026 | S2 | PHÁT HÀNH | — | PR #8 merge vào `main` | `39a0b20` |
| 27/12/2026 | S3 | BẮT ĐẦU | — | Bắt đầu Sprint 3 | — |
| 27/12/2026 | S3 | LỖI | L-53 | 11 luật quyền trong tổ chức không có test canh; đã thêm test | BR-S3-QA-01 |
| 27/12/2026 | S3 | THAY ĐỔI | TD-039 | Test sở hữu bảng không lách được bằng đổi tên import | BR-S3-QA-01 |
| 27/12/2026 | S3 | KẾT THÚC | RR-28 | Xong 7/7 task; 426 test xanh; Tach 55 → 5 | — |
| 27/12/2026 | S3 | PHÁT HÀNH | — | PR #9 merge vào `main` | `7c2e8b3` |
| 27/12/2026 | S4 | BẮT ĐẦU | — | Bắt đầu Sprint 4 | — |
| 27/12/2026 | S4 | LỖI | L-54 | Lọc chat theo workspace không có test canh; đã thêm test | BR-S4-QA-01 |
| 27/12/2026 | S4 | KẾT THÚC | — | Xong 5/5 task; 428 test xanh; Tach 5 → 0, 10/10 luật; đạt mốc M-C | — |
| 27/12/2026 | S4 | PHÁT HÀNH | — | PR #10 merge vào `main` | `62133ba` |
| 27/12/2026 | S5 | BẮT ĐẦU | — | Bắt đầu Sprint 5 | — |
| 27/12/2026 | S5 | THAY ĐỔI | TD-040 | Coverage dùng bộ đo mặc định của Python 3.14 | BR-S5-OPS-01 |
| 27/12/2026 | S5 | CÂU HỎI | Q-22 | Bắt buộc job `dependencies` trên `main`? | BR-S5-OPS-02 |
| 27/12/2026 | S5 | KẾT THÚC | — | Xong 4/5 task; 11/11 vi phạm thử làm cổng đỏ; còn BR-S5-OPS-02 chờ Q-22 | — |
| 27/12/2026 | S5 | PHÁT HÀNH | — | PR #11 merge vào `main`; log CI có đủ Tach, import-linter và dòng ĐẠT | `2ee77db` |
| 27/12/2026 | S6 | BẮT ĐẦU | — | Bắt đầu Sprint 6 | — |
| 27/12/2026 | S6 | LỖI | L-55 | `AGENTS.md` có lệnh sai từ trước; đã sửa và chạy thử | BR-S6-DOC-02 |
| 27/12/2026 | S6 | THAY ĐỔI | TD-041 | Bỏ bản chép cấu hình; router không viết SQL | BR-S6-DOC-01 |
| 27/12/2026 | S6 | KẾT THÚC | — | Xong 6/6 task | — |
| 27/12/2026 | S6 | PHÁT HÀNH | — | PR #12 merge vào `main` | `18cbdd0` |
| 27/12/2026 | S7 | BẮT ĐẦU | — | Bắt đầu Sprint 7 | — |
| 27/12/2026 | S7 | LỖI | L-56, L-57 | Redis im lặng hoặc chết làm treo đăng nhập, hỏng mở lại chat; đã sửa | BR-S7-BE-01 |
| 27/12/2026 | S7 | LỖI | L-58 | Test chạy song song giành cổng PostgreSQL của nhau; đã sửa ở fixture | BR-S7-QA-02 |
| 27/12/2026 | S7 | RỦI RO | RR-23, RR-24, RR-29 | Đóng hai rủi ro; ghi thêm một nợ nhỏ | — |
| 27/12/2026 | S7 | KẾT THÚC | — | Xong 8/8 task; 446 test xanh; chạy thật đạt; đạt mốc M-E | — |
| 27/12/2026 | S7 | PHÁT HÀNH | — | PR #13 merge vào `main` | `c09a8ed` |
| 27/12/2026 | — | QUYẾT ĐỊNH | Q-21, Q-22 | License MIT; job `dependencies` bắt buộc trên `main` | BR-S5-OPS-02 |
| 27/12/2026 | — | RỦI RO | RR-30 | PyMuPDF theo AGPL-3.0 | — |
| 27/12/2026 | — | SỬA | RR-29, L-50 | Xem lượt đang chạy khi mất Redis thì kết thúc êm; xóa component gây cảnh báo CodeQL cuối cùng | — |
| 27/12/2026 | — | THAY ĐỔI | TD-042 | Sonar không tính trùng lặp trong `db/` | — |
| 27/12/2026 | — | LỖI | L-60 → L-66 | Bảy lỗi có sẵn, tìm thấy khi rà lại kiến trúc theo kit; đã sửa, mỗi lỗi có test | — |
| 27/12/2026 | — | RỦI RO | RR-31 | Các chỗ còn lệch kit mà 08 ghi là đạt | — |
| 27/12/2026 | — | PHÁT HÀNH | — | PR #20 merge vào `main` | `f185435` |
| 27/12/2026 | — | THAY ĐỔI | TD-043 | Hợp đồng có kiểu giữa các module; luật về đúng chủ; quyền kiểm trong service | — |
| 27/12/2026 | — | LỖI | L-67 → L-70 | Bốn lỗi nhỏ có sẵn tìm thấy cùng đợt; đã sửa | — |
| 27/12/2026 | — | PHÁT HÀNH | — | PR #21 merge vào `main` | `ad87903` |
| 27/12/2026 | — | THAY ĐỔI | TD-044 | Hàng rào được thử bằng vi phạm thật ở mỗi lần CI; truy vấn có giới hạn thời gian; khai báo chỗ database ghi chéo module | — |
| 27/12/2026 | — | RỦI RO | RR-31 | Đóng: các chỗ lệch kit đã đưa về đúng | — |
| 27/12/2026 | — | PHÁT HÀNH | — | PR #22 merge vào `main` | `76160ce` |
| 27/12/2026 | — | THAY ĐỔI | TD-045 | `/health/ready` kiểm tra PostgreSQL và Redis | — |
| 27/12/2026 | — | RỦI RO | RR-32 | PostgreSQL treo thì giới hạn thời gian phía server không có tác dụng | — |
| 27/12/2026 | — | PHÁT HÀNH | — | PR #23 merge vào `main` | `bb30a65` |
| 27/12/2026 | — | THAY ĐỔI | TD-046 | Xử lý 10 cảnh báo Sonar cũ; CI không chạy script cài đặt của thư viện; xóa code thử nghiệm checkpoint | — |
