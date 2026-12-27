# Sprint 3: Tổ chức, thành viên, vai trò

| | |
| --- | --- |
| Bắt đầu | |
| Kết thúc | |
| Nhánh | `refactor-2` |
| Phụ thuộc | S1 |
| Gỡ | H-05, H-08, H-12, phần `members` của H-04 |
| Câu hỏi | Không |

## Mục tiêu

1. `organizations` sở hữu tổ chức, thành viên, lời mời và vai trò; `members` không còn.
2. `authorization` chỉ còn danh mục quyền và câu trả lời "được làm gì".
3. Mỗi bảng có đúng một module ghi, và có test canh điều đó.

## Không làm

- Đổi URL, tên quyền hay quy tắc owner.

## Task

| Mã | Việc | Chi tiết | Nghiệm thu | Trạng thái |
| --- | --- | --- | --- | --- |
| BR-S3-BE-01 | Chia repository | `MemberRepository`, `InvitationRepository`, `RoleRepository` theo [03](../03-ban-do-file.md#hàm-đi-đâu) | `RoleRepository` là nơi duy nhất ghi ba bảng vai trò | ☐ |
| BR-S3-BE-02 | Chia service | `RoleService`, `MemberService`, `InvitationService` ([04](../04-thiet-ke-chi-tiet.md#organizations)); thêm `AuthService.account_exists`, `mark_email_verified`; xóa `allowed_actions`, `member_actions` (G-03) | `tests/api/organizations` xanh | ☐ |
| BR-S3-BE-03 | Gộp router và schema | `authorization` còn `GET /permissions` | OpenAPI không đổi | ☐ |
| BR-S3-BE-04 | Lệnh `iam` | `sync-permissions` gọi `RoleService.sync_catalog` | Có test (RR-28); chạy lại lần hai không đổi gì | ☐ |
| BR-S3-QA-01 | Test sở hữu bảng | `tests/architecture/test_data_ownership.py` theo [07](../07-so-huu-du-lieu.md) | Ghi thử bảng của module khác thì đỏ | ☐ |
| BR-S3-QA-02 | Đo ranh giới | Thêm luật `tang-module` | Tach còn khoảng 5 lỗi; 8 luật đạt | ☐ |
| BR-S3-DOC-01 | Đóng sprint | Tổng kết, bảng theo dõi, rủi ro | Definition of Done | ☐ |

**Migration**: không.

## Kịch bản nghiệm thu

1. **Owner cuối cùng** rời tổ chức hoặc tự bỏ vai trò owner.
   - Bị từ chối.
2. **Quản lý** không phải owner gán vai trò có quyền mà mình không có.
   - Bị từ chối.
3. **Thành viên** bị xóa khi đang có lượt chạy.
   - Lượt dừng sau khi commit; người đó không đọc được chat của tổ chức nữa.

## Rủi ro riêng

- Chuyển hơn một nghìn dòng: dễ đánh rơi một điều kiện. Dời nguyên hàm, không viết lại.

## Tổng kết
