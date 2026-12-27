# 05. Kế hoạch sprint

Refactor chia thành 8 sprint, S0 đến S7. File này để **theo dõi tổng quát**: đang ở đâu, còn gì, sprint nào chờ sprint nào.
Việc cụ thể nằm ở từng file trong [`sprints/`](sprints/); lỗi, quyết định, thay đổi, rủi ro ghi ở [`nhat-ky/`](nhat-ky/README.md).

Mã task: `BR-S<sprint>-<lớp>-<số>`, lớp gồm `BE`, `QA`, `OPS`, `DOC`. Tiền tố `BR-` để không trùng mã `CH-` của dự án chat.

## 1. Bảng theo dõi

Cập nhật khi bắt đầu và khi kết thúc mỗi sprint.

| Sprint | Chủ đề | Trạng thái | Task | Lỗi Tach còn lại (mục tiêu / đo được) | Luật import-linter đạt (mục tiêu) | Commit cuối |
| --- | --- | --- | --- | --- | --- | --- |
| [S0](sprints/sprint-0-luoi-an-toan.md) | Lưới an toàn | **Xong** | 10/10 | 167 / 167 | 2/10 | `e7340fd` |
| [S1](sprints/sprint-1-tang-chung.md) | Tầng chung, xác thực, engine | **Xong** | 8/8 | 70 / 70 | 6/10 | `c0e59ca` |
| [S2](sprints/sprint-2-file-dinh-kem-chia-se.md) | File, đính kèm, chia sẻ | **Xong** | 8/8 | 55 / 55 | 7/10 | `a062ae1` |
| [S3](sprints/sprint-3-to-chuc.md) | Tổ chức, thành viên, vai trò | **Xong** | 7/7 | 5 / 5 | 8/10 | `dbdfcfa` |
| [S4](sprints/sprint-4-ai-va-conversations.md) | Bên trong `ai` và `conversations` | **Xong** | 5/5 | 0 / 0 | 10/10 | `7d5f91f` |
| [S5](sprints/sprint-5-hang-rao.md) | Bật hàng rào trong CI | Còn 1 việc chờ Q-22 | 4/5 | 0 / 0 | 10/10 | `de72740` |
| [S6](sprints/sprint-6-tai-lieu.md) | Tài liệu | **Xong** | 6/6 | 0 / 0 | 10/10 | `daee55b` |
| [S7](sprints/sprint-7-siet-chuan.md) | Siết chuẩn và đóng dự án | **Xong** | 8/8 | 0 / 0 | 10/10 | `fb48441` |

Hai cột đo ranh giới là thước đo tiến độ thật: số lỗi Tach chỉ được giảm, luật đã đạt không được vỡ lại
([11, mục 3](11-huong-dan-tach-import-linter.md#3-dùng-trong-từng-sprint)). Mục tiêu lấy từ bản thử, lệch vài đơn vị không sao.

## 2. Lộ trình

| Sprint | Kết quả thấy được | Gỡ | Quy mô | Rủi ro |
| --- | --- | --- | --- | --- |
| S0 | Một lệnh `gate.sh` phán đúng sai; hai lỗi 500 đã sửa; CI chạy cổng mới | G-01 | Khoảng 20 file, nửa là file mới | Thấp |
| S1 | `common` không phụ thuộc gì; engine đóng khi tắt app; còn 11 module | H-02, H-03, H-06, H-09, H-10 | 124 file, +613/−504 | Trung bình: rộng nhưng cơ học |
| S2 | Hết vòng `conversations ↔ files`; `files` là kho file dùng chung | H-01, H-04, H-07 | 22 file, +651/−513 | Cao nhất: có logic mới |
| S3 | Mỗi bảng có đúng một module ghi; còn 10 module | H-04, H-05, H-08, H-12 | 22 file, +1371/−1309 | Trung bình: chuyển nhiều, ít logic mới |
| S4 | Không còn logic trong `__init__.py`; Tach báo 0 lỗi | H-11 | 32 file, +946/−744 | Thấp |
| S5 | Vi phạm ranh giới làm CI đỏ | H-13 | 3 file | Thấp |
| S6 | `AGENTS.md` và tài liệu khớp code mới | G-02 | Khoảng 6 file | Rất thấp |
| S7 | Lint và kiểu ở mức đích, hết code chết | G-03 | Khoảng 30 chỗ nhỏ | Thấp |

Mã `H-xx`, `G-xx` ở [01](01-hien-trang.md). Quy mô S1 đến S4 đo từ bản thử. Không đặt ngày và không ước lượng ngày công: agent
làm tuần tự. Ngày thực tế ghi ở file sprint và dòng thời gian.

```mermaid
flowchart LR
    S0["S0: lưới an toàn"] --> S1["S1: tầng chung"]
    S1 --> S2["S2: file, đính kèm, chia sẻ"]
    S1 --> S3["S3: tổ chức"]
    S2 --> S4["S4: ai, conversations"]
    S3 --> S4
    S4 --> S5["S5: hàng rào"]
    S5 --> S6["S6: tài liệu"]
    S6 --> S7["S7: siết chuẩn"]
```

**Ràng buộc**

1. **S0 trước mọi sprint.** Không có lưới an toàn thì không biết refactor có làm hỏng gì.
2. **S1 trước S2, S3.** Hai sprint sau dùng `infrastructure`, `open_session` và `auth` đã gộp.
3. **S2 và S3 khác module**, nhưng làm lần lượt trên cùng nhánh để số đo ranh giới dễ đọc.
4. **S4 trước S5.** Mọi luật phải đạt rồi mới bật thành cổng.

## 3. Mốc

| Mốc | Sau | Điều kiện | Ý nghĩa |
| --- | --- | --- | --- |
| **M-A: Có lưới** | S0 | `gate.sh full` xanh trên code cũ | Bắt đầu dời code được |
| **M-B: Hết vòng phụ thuộc** | S2 | Luật `khong-vong` và `common-thuan` đạt | Phần rủi ro nhất đã qua |
| **M-C: Đúng kiến trúc đích** | S4 | Tach 0 lỗi, import-linter 10/10, OpenAPI không đổi một byte | Cấu trúc xong |
| **M-D: Có người gác** | S5 | Cố ý vi phạm thì cổng đỏ | Kiến trúc không trôi lại |
| **M-E: Đóng dự án** | S7 | `gate.sh full` xanh ở cấu hình đích; tài liệu khớp code | Refactor xong |

## 4. Definition of Done chung

Một sprint chỉ xong khi đủ:

1. `scripts/gate.sh full` in dòng `ĐẠT: commit …, 0 file chưa commit`. Lệnh này gồm format, lint, kiểu, toàn bộ test, độ phủ của
   dòng vừa đổi và so OpenAPI từng byte ([12](12-cong-chat-luong.md)).
2. Hai số đo ranh giới đạt mục tiêu ở bảng theo dõi.
3. Test chỉ đổi đường dẫn import, đích `monkeypatch` và tên service. **Không assert nào bị sửa.**
4. Bảng task trong file sprint đã tick, mục "Tổng kết" đã viết, nhật ký đã ghi.

OpenAPI khác đi nghĩa là API đã đổi ngoài ý muốn: dừng lại, không sinh lại client.

## 5. Nhánh và commit

- Một nhánh `refactor-2`, mỗi sprint một PR vào `main` (QD-53). Mỗi task là một commit hoặc một phần của commit, và mỗi commit tự đứng được: lint, kiểu, test xanh.
- Dời file và đổi logic ở **commit khác nhau**, để `git` nhận ra rename và người review chỉ đọc phần đổi thật.
- CI của PR xanh thì agent tự merge, giữ nguyên từng commit để revert được theo bước, rồi sang sprint sau. Sai thì sửa code: không nới cổng, không
  sửa test cho qua. **Hỏi trước khi đổi thiết lập GitHub.**
- Không thêm tính năng. Lỗi duy nhất được sửa trong đợt này là L-46, L-47 ở S0, vì test hợp đồng cần chúng xanh.
- Trong lúc làm, tránh mở nhánh khác sửa `common/`, `members/`, `files/` (RR-23).

## 6. Nghi thức mỗi sprint

| Thời điểm | Việc | Đầu ra |
| --- | --- | --- |
| Bắt đầu | Đọc file sprint; kiểm tra câu hỏi `Q-xx` chặn sprint; rà [rủi ro](nhat-ky/rui-ro.md) | Dòng `BẮT ĐẦU` ở [dòng thời gian](nhat-ky/README.md#dòng-thời-gian); trạng thái **Đang làm** |
| Trong sprint | Ghi lỗi, thay đổi, quyết định khi phát sinh; tick ☑ từng task khi đạt nghiệm thu | Mục mới trong `nhat-ky/` |
| Kết thúc | Chạy mục 4; viết "Tổng kết"; rà lại rủi ro; cập nhật [bảng theo dõi](#1-bảng-theo-dõi) | Dòng `KẾT THÚC` và `PHÁT HÀNH` |

## 7. Bẫy đã gặp khi làm thử

| Bẫy | Hậu quả | Cách tránh | Sprint |
| --- | --- | --- | --- |
| Chạy riêng `tests/integration` hay cả `tests/unit` trên code cũ | Fixture database báo lỗi, dù code không sai | Có một nhóm `tests/api` đứng trước trong cùng lệnh; S1c làm nó hết | S0, S1 |
| Chạy test song song trước S1c | Khoảng một nửa số lần chạy đỏ | Giữ mặc định tuần tự trong `gate.sh` | S0, S1 |
| Test gọi mọi API có cả `/auth/logout` | Phiên bị hủy, mọi API sau đó trả 401 và test **xanh giả** | Loại `/auth/` khỏi test đó | S0 |
| `sqlacodegen` để hở kết nối database | Test chạy ngay sau nó đỏ oan | Gọi trong tiến trình riêng | S0 |
| `pyproject.toml` loại trừ `generated_tables.py` theo đường dẫn cũ | `ruff` định dạng lại file sinh tự động và báo khoảng 40 lỗi | Sửa `extend-exclude` cùng commit dời file | S1 |
| `tests/fixtures/database.py` so chuỗi `"app.database.session"` | Đổi tên module thì lớp bảo vệ **vẫn xanh nhưng không còn bảo vệ** | Đổi sang kiểm tra `get_engine.cache_info()` | S1 |
| `tools/database.py` ghi cứng đường dẫn `generated_tables.py` | `uv run db generate` ghi vào thư mục cũ | Sửa cùng commit | S1 |
| Đưa `CurrentUser` thẳng vào `auth` | Vòng mới `auth ↔ workspaces` | Dùng cổng ở [04](04-thiet-ke-chi-tiet.md#xác-thực) | S1 |
| `monkeypatch` trỏ module cũ | Test vá nhầm chỗ, có thể xanh giả | Đích phải là module **dùng** hằng số; xem [03](03-ban-do-file.md#test) | S1 đến S4 |
| Đặt `MAX_ATTACHMENTS_PER_TURN` ở `attachments.py` | Vòng import giữa các file | Đặt ở `conversations/schemas.py` | S2 |
| Tach ghi lỗi ra `stderr`, import-linter ra `stdout` | Test so khớp thông báo bị trượt | Gộp cả hai luồng | S5 |

## 8. Quay lui

- Không có migration và không đổi dữ liệu, nên quay lui là `git revert` hoặc triển khai lại bản cũ.
- Hai phiên bản chạy song song khi triển khai cuốn chiếu là an toàn: cùng schema, cùng API, cùng khóa Redis, cùng định
  dạng checkpoint. Lượt đang tạm dừng vẫn tiếp tục được: `graph_version` không đổi, và đã kiểm tra nội dung checkpoint
  lưu trong database không chứa đường dẫn `app.*` nào nên đổi tên module không ảnh hưởng.
- Từng sprint revert được theo thứ tự ngược. Không revert S1 khi còn giữ S2.

## 9. Sau khi triển khai

Kiểm tra những gì test tự động không chạm tới:

1. Đăng nhập bằng trình duyệt, để access token hết hạn, trang tự làm mới phiên.
2. Gửi câu hỏi thật, đóng tab giữa chừng, mở lại thấy phần đang sinh.
3. Đính kèm PDF, Word, Excel; tải file về.
4. Agent tạo file; chia sẻ chat đó; tài khoản khác sao chép về.
5. Mời thành viên, đổi vai trò, cho rời tổ chức khi đang có lượt chạy.
6. Chạy `uv run iam sync-permissions` và `uv run storage cleanup`.
7. Tắt app: log không báo kết nối database bị bỏ lại.

## Lịch sử cập nhật

| Ngày | Nội dung |
| --- | --- |
| 27/12/2026 | Tạo kế hoạch theo bước (tên cũ `05-ke-hoach-thuc-hien.md`) |
| 27/12/2026 | Chia thành sprint S0 đến S7, thêm bảng theo dõi, `sprints/`, `nhat-ky/` (TD-034). "Bước N" cũ là sprint SN |
