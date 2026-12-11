# Tóm tắt Build and Test: gỡ vòng phụ thuộc và thêm kiểm tra ranh giới

Nguồn: `code-generation-plan.md`, `unit-test-instructions.md` và `code-summary.md` trong `construction/code-generation/`. Chi tiết lệnh và kết quả nằm ở `build-instructions.md` và `test-results.md` cùng thư mục này.

## Tình trạng build và điều kiện cần

Build thành công. Cần Python 3.14 với `uv`, Node.js 24 với `pnpm`, tệp nhị phân PostgreSQL (`initdb`, `pg_ctl`) trên PATH và `dbmate` cho test backend, và Chromium của Playwright cho test `e2e`. Máy này đã đủ các điều kiện đó.

## Các loại test đã có

Chiến lược `minimal` không sinh thêm tệp hướng dẫn kiểm thử (tích hợp, hiệu năng, bảo mật); không loại test nào bị bỏ sót vì bộ test hiện có đã gồm test API tích hợp trên PostgreSQL thật (`backend/tests/api`), test bảo mật cách ly (`backend/tests/security`), test đơn vị, test migration, test `vitest` ở frontend và test `e2e` trong trình duyệt. Công việc này thêm 4 test (3 trong `backend/tests/unit/test_principal.py`, 1 trong `backend/tests/api/test_openapi.py`) và hai kiểm tra tự động mới cho ranh giới: `uv run --directory backend lint-imports` (13 contract) và rule ESLint `no-restricted-imports` chạy trong `pnpm --dir frontend lint`.

## Kỳ vọng độ phủ

Không có chỉ tiêu độ phủ: dự án không cấu hình ngưỡng độ phủ, và scope `refactor` không thêm sàn độ phủ. Chất lượng được bảo đảm bằng việc bộ test hiện có giữ xanh và không bị làm yếu.

## Target Verification Matrix

| Target ID | Source | Expected | Actual | Evidence | Owning Stage | Verdict |
|---|---|---|---|---|---|---|
| TC-1 | `code-generation-plan.md` `## Testing Contract`, sàn của scope `refactor` | Bộ test hiện có giữ xanh | Backend 336 đạt, 0 hỏng; frontend 144 đạt; e2e 15 đạt | `test-results.md`, bảng kết quả | build-and-test | Met |
| TC-2 | `code-generation-plan.md` `## Testing Contract`, chiến lược `minimal` | Một test kiểm chứng được cho mỗi yêu cầu ở mức hẹp nhất; ít nhất một test đường thuận cho mỗi thành phần | 25 mã yêu cầu đều có bằng chứng thực thi; 4 test mới; FR7.1 (tài liệu) chỉ kiểm bằng rà soát | `cross-unit-traceability.md`, `test-results.md` | build-and-test | Met |
| TC-3 | `code-generation-plan.md` `## Testing Contract`: chạy test trong CI trước khi hợp nhất | Chỉ áp dụng khi kế hoạch chạy CI Pipeline | Kế hoạch không chạy CI Pipeline (`ci-pipeline` SKIP) | `aidlc-state.md` | build-and-test | N/A |
| NFR1 | `requirements.md` NFR1 | Toàn bộ test hiện có đạt; ngưỡng không hạ | Như TC-1; không ngưỡng nào bị đổi | `test-results.md` | build-and-test | Met |
| NFR2 | `requirements.md` NFR2 | Schema OpenAPI và client sinh ra không đổi | `generate:api` thoát 0; 0 tệp thay đổi dưới `frontend/src/generated`; test `files_download_file` đạt | `test-results.md` | build-and-test | Met |
| NFR3 | `requirements.md` NFR3 | Cách ly workspace, tổ chức và quyền riêng tư không suy giảm | `backend/tests/security` đạt | `test-results.md` | build-and-test | Met |
| NFR4 | `requirements.md` NFR4 | Giữ ranh giới giao dịch | Test sao chép chia sẻ và tệp đính kèm đạt; thao tác mới dùng phiên của nơi gọi | `test-results.md` | build-and-test | Met |
| NFR5 | `requirements.md` NFR5 | Mỗi kiểm tra ranh giới chạy bằng một lệnh và nêu nơi vi phạm | Hai lệnh thoát 0 trên cây cuối; việc chặn vi phạm đã được thử ở Code Generation (không chạy lại ở stage này) | `test-results.md`, `code-summary.md` | build-and-test | Met |
| NFR6 | `requirements.md` NFR6 | `ruff`, `pyrefly`, `eslint`, `tsc` không có lỗi mới | Cả bốn sạch | `test-results.md` | build-and-test | Met |

Không còn dòng `Pending`.

## Đánh giá mức sẵn sàng

- **Sẵn sàng build:** có. Cài từ lockfile, `ruff`, `pyrefly`, `lint-imports`, `eslint`, `tsc` và `next build` đều đạt.
- **Sẵn sàng test:** có. 336 test backend, 144 test `vitest` và 15 test `e2e` đều đạt; hợp đồng API không đổi.
- **Sẵn sàng triển khai:** chưa đánh giá ở stage này. Công việc không đổi lược đồ cơ sở dữ liệu hay API; hai stage triển khai còn lại trong kế hoạch (Deployment Pipeline, Deployment Execution) chưa chạy.

## Tồn đọng và giới hạn

- Bộ `e2e` chạy trong Chromium thật nhưng dùng backend giả, không phải backend thật; chưa có test trình duyệt chạy trên backend thật (dự án vốn chưa có).
- Các thử vi phạm cho NFR5 (ba loại backend, hai loại ESLint) chỉ được chạy ở Code Generation, không chạy lại ở stage này vì chúng cần sửa tạm mã nguồn.
- Nhánh `WorkspaceService.personal_workspace_id` trả rỗng (nay cho 404 `share_not_found`, trước đây là lỗi `IndexError`) chưa có test khóa lại; đây là điểm nhỏ do bản review của Code Generation nêu.
- `ConversationService.turn_tree` và `FileService.conversation_file_link` không tự kiểm quyền sở hữu hội thoại: nơi gọi phải chạy `require_owned` trước. Hiện chỉ có `ShareService.publish` và router tải tệp gọi chúng, đều đúng; docstring ghi điều kiện này.
- `pyrefly` báo 9 lỗi bị bỏ qua bằng chú thích; không có chú thích mới trong mã nguồn.
- Chưa commit: toàn bộ thay đổi đang ở cây làm việc trên nhánh `main`.
