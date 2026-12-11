# Kết quả build và test

Chạy ngày 2026-12-11 trên cây làm việc sau Code Generation (nhánh `main`, chưa commit), từ thư mục gốc của repo. Lệnh lấy từ `unit-test-instructions.md` và `code-summary.md` của Code Generation; mỗi lệnh khác nhau chạy đúng một lần.

## Trạng thái build

Thành công. Cài phụ thuộc bằng lockfile (`uv sync --frozen`, `pnpm install --frozen-lockfile`) không đổi gì; `pnpm --dir frontend build` thoát 0.

## Kết quả

| Lệnh | Mã thoát | Kết quả |
|---|---|---|
| `uv sync --frozen --directory backend` | 0 | 163 gói đã có |
| `pnpm --dir frontend install --frozen-lockfile` | 0 | không đổi |
| `uv run --directory backend ruff check` | 0 | All checks passed |
| `uv run --directory backend pyrefly check` | 0 | 0 lỗi (9 lỗi bị bỏ qua bằng chú thích; không có chú thích mới trong mã nguồn) |
| `uv run --directory backend lint-imports` | 0 | 13 contract giữ, 0 vỡ (1 import bị bỏ qua ở contract thứ tự lớp, 5 ở contract `app.common`) |
| `uv run --directory backend pytest -q <phạm vi thay đổi>` | 0 | 176 đạt, 0 hỏng, 0 bỏ qua, 42,33 giây |
| `uv run --directory backend pytest -q` | 0 | 336 đạt, 0 hỏng, 0 bỏ qua, 57,68 giây |
| `pnpm --dir frontend lint` | 0 | không có lỗi |
| `pnpm --dir frontend typecheck` | 0 | không có lỗi |
| `pnpm --dir frontend test` | 0 | 32 tệp, 144 đạt, 0 hỏng, 5,20 giây |
| `pnpm --dir frontend build` | 0 | thành công |
| `pnpm --dir frontend e2e` | 0 | 15 đạt, 13,9 giây |
| `pnpm --dir frontend generate:api` (cùng biến giả như job `contract`) | 0 | `git status` trên `frontend/src/generated`: 0 dòng thay đổi |

Phạm vi thay đổi của lệnh `pytest` thứ nhất là: `tests/api/auth`, `tests/api/organizations`, `tests/api/files`, `tests/api/conversations`, `tests/api/shares`, `tests/api/workspaces`, `tests/api/test_openapi.py`, `tests/security` và `tests/unit/test_principal.py`. Lệnh toàn bộ bộ test chạy một lần và bao gồm các test này, nên số liệu ở hai dòng không cộng với nhau.

So với mốc trước khi sửa (ghi ở Code Generation): backend 332 đạt, nay 336 đạt (4 test mới: 3 trong `test_principal.py`, 1 trong `test_openapi.py`); frontend `test` 144 đạt, không đổi; không test nào chuyển từ đạt sang hỏng, và không test nào bị xóa hoặc làm yếu (theo `git diff` của thư mục `backend/tests`, chỉ có thêm test).

## Chi tiết lỗi

Không có test hay lệnh nào thất bại.

## Báo cáo độ phủ

Không có. Dự án không cấu hình ngưỡng hay báo cáo độ phủ (không có `--cov` trong `backend/pyproject.toml` hay `coverage` trong `frontend/vitest.config.mts`), và scope `refactor` không thêm sàn độ phủ (Testing Contract: giữ bộ test hiện có xanh). Vì vậy không có chỉ tiêu độ phủ để kiểm.

## Nơi chạy test trình duyệt

Bộ `e2e` chạy trong Chromium thật qua Playwright, nhưng dùng backend giả `frontend/e2e/mock-backend.mjs`, không phải backend thật. Các test `vitest` chạy trong môi trường mô phỏng DOM (không phải trình duyệt thật); chúng là bằng chứng tích hợp, không phải bằng chứng trình duyệt.

## Ma trận xác minh mục tiêu (cuối cùng)

| Target ID | Source | Expected | Actual | Evidence | Owning Stage | Verdict |
|---|---|---|---|---|---|---|
| TC-1 | `code-generation-plan.md` `## Testing Contract`, sàn của scope `refactor` | Bộ test hiện có giữ xanh | Backend 336 đạt, 0 hỏng; frontend 144 đạt; e2e 15 đạt | các lệnh `pytest -q`, `pnpm --dir frontend test`, `pnpm --dir frontend e2e` ở bảng trên | build-and-test | Met |
| TC-2 | `code-generation-plan.md` `## Testing Contract`, chiến lược `minimal` | Một test kiểm chứng được cho mỗi yêu cầu ở mức hẹp nhất; ít nhất một test đường thuận cho mỗi thành phần | 25 mã yêu cầu (19 FR và 6 NFR, theo `cross-unit-traceability.md`) đều có bằng chứng thực thi; 4 test mới; riêng FR7.1 (tài liệu) chỉ được kiểm bằng rà soát, không có test tự động | `cross-unit-traceability.md`, các lệnh test ở trên | build-and-test | Met |
| TC-3 | `code-generation-plan.md` `## Testing Contract`: chạy test trong CI trước khi hợp nhất | Chỉ áp dụng khi kế hoạch chạy CI Pipeline | Kế hoạch không chạy CI Pipeline (`ci-pipeline` ở trạng thái SKIP) | `aidlc-state.md` | build-and-test | N/A |
| NFR1 | `requirements.md` NFR1 | Toàn bộ test hiện có đạt; ngưỡng chất lượng không hạ | Như TC-1; không ngưỡng nào bị đổi | các lệnh test ở trên; `git diff` của `backend/pyproject.toml`, `frontend/vitest.config.mts` | build-and-test | Met |
| NFR2 | `requirements.md` NFR2 | Schema OpenAPI không đổi; client sinh ra không đổi | `generate:api` thoát 0; `git status` trên `frontend/src/generated` có 0 dòng; test `files_download_file` đạt | lệnh `generate:api`; `backend/tests/api/test_openapi.py` | build-and-test | Met |
| NFR3 | `requirements.md` NFR3 | Cách ly workspace, tổ chức và quyền riêng tư hội thoại không suy giảm | Các test trong `backend/tests/security` đạt (nằm trong 176 và 336 đạt) | `pytest -q` phạm vi thay đổi và toàn bộ | build-and-test | Met |
| NFR4 | `requirements.md` NFR4 | Giữ ranh giới giao dịch: sao chép chia sẻ và gửi lượt có tệp vẫn nguyên tử | Test sao chép (`tests/api/shares/test_shares.py`) và test tệp đính kèm đạt; các thao tác mới dùng phiên của nơi gọi, không commit (đã được reviewer kiểm) | `pytest -q`; bản review của Code Generation | build-and-test | Met |
| NFR5 | `requirements.md` NFR5 | Mỗi kiểm tra ranh giới chạy bằng một lệnh và nêu tệp, dòng hoặc chuỗi import vi phạm | `lint-imports` và `pnpm lint` thoát 0 trên cây cuối; việc chặn và thông báo vi phạm đã được thử ở Code Generation (ba loại vi phạm backend và hai loại ESLint, đã hoàn tác); stage này không chạy lại các thử nghiệm đó | `lint-imports`, `pnpm lint`; `code-summary.md` mục "Thử vi phạm có chủ đích" | build-and-test | Met |
| NFR6 | `requirements.md` NFR6 | `ruff`, `pyrefly`, `eslint`, `tsc` không có lỗi mới | `ruff` sạch; `pyrefly` 0 lỗi; `eslint` thoát 0; `tsc` (typecheck) thoát 0 | các lệnh ở bảng kết quả | build-and-test | Met |

## Loop-Back Log

Không có loop-back nào.
