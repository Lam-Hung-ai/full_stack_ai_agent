# Quyết định và câu hỏi

Bối cảnh, lựa chọn và hệ quả đầy đủ ở [10](../10-quyet-dinh-can-duyet.md). Ở đây chỉ ghi mã, tóm tắt và trạng thái.

## Quyết định

| Mã | Ngày | Quyết định | Nguồn | Trạng thái |
| --- | --- | --- | --- | --- |
| QD-48 | 27/12/2026 | Gộp `users` vào `auth`; URL `/users/me` không đổi | [10](../10-quyet-dinh-can-duyet.md#qd-48-gộp-users-vào-auth) | Chốt (27/12/2026) |
| QD-49 | 27/12/2026 | Gộp `members` và quản trị vai trò vào `organizations`; `authorization` chỉ còn kiểm tra quyền | [10](../10-quyet-dinh-can-duyet.md#qd-49-gộp-members-và-quản-trị-vai-trò-vào-organizations) | Chốt (27/12/2026) |
| QD-50 | 27/12/2026 | Tách `infrastructure` khỏi `common`; `common` không phụ thuộc gì | [10](../10-quyet-dinh-can-duyet.md#qd-50-tách-infrastructure-khỏi-common) | Chốt (27/12/2026) |
| QD-51 | 27/12/2026 | Kiểm tra ranh giới bằng Tach và import-linter | [10](../10-quyet-dinh-can-duyet.md#qd-51-kiểm-tra-ranh-giới-bằng-tach-và-import-linter) | Chốt (27/12/2026) |
| QD-52 | 27/12/2026 | Cổng chất lượng cưỡng chế, bản rút gọn: một lệnh, bốn gói dev, vài file test nhỏ | [12](../12-cong-chat-luong.md) | Chốt (27/12/2026) |
| QD-53 | 27/12/2026 | Mỗi sprint một PR vào `main`; CI xanh thì agent tự merge rồi làm tiếp sprint sau. Chất lượng trước số lượng: sai thì sửa code, không nới cổng, không sửa test cho qua | Người dùng yêu cầu trực tiếp | Chốt (27/12/2026) |

## Câu hỏi chờ chốt

| Mã | Ngày | Câu hỏi | Chặn | Đề xuất | Trạng thái |
| --- | --- | --- | --- | --- | --- |
| Q-19 | 27/12/2026 | Ai bật ba thiết lập trên GitHub: bảo vệ `main`, CodeQL, Dependabot? | BR-S0-OPS-03; ý nghĩa của mốc M-D | Bạn bật tay, hoặc cho phép agent bật bằng `gh` | Chốt (27/12/2026): agent bật bằng `gh`, đã xong |
| Q-20 | 27/12/2026 | Đưa commit `ruff format` vào `main` trước bằng PR riêng? | Không | Có: hai dòng chỉ đổi định dạng sẽ không bị tính là dòng mới thiếu test. Chưa có thì cổng chạy với `GATE_BASE` | Chốt (27/12/2026): một PR cho cả Sprint 0; hai dòng đó được viết test (TD-037) |
| Q-21 | 27/12/2026 | Repository công khai nhưng chưa có `LICENSE`: chọn license nào, hay giữ nguyên? | Không | Quyết định của chủ repository | Chốt (27/12/2026): MIT. Phần chép từ Vercel AI Elements giữ Apache-2.0 |
| Q-22 | 27/12/2026 | Thêm job `dependencies` vào danh sách bắt buộc của `main`? Hiện thư viện có lỗ hổng đã biết làm job này đỏ nhưng vẫn merge được | BR-S5-OPS-02 | Có: job đã xanh ở mọi PR. Agent bật bằng `gh` khi được đồng ý | Chốt (27/12/2026): bắt buộc; agent bật bằng `gh`, đã xong |

## Mẫu ghi

```markdown
| QD-xx | dd/mm/yyyy | <quyết định> | <file nguồn> | Đề xuất/Chốt (dd/mm/yyyy)/Thay thế bởi QD-yy |
```
