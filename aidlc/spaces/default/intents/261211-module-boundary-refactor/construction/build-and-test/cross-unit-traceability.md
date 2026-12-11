# Truy vết yêu cầu qua toàn bộ công việc

Nguồn: kết quả của `aidlc engine sensor-traceability --stage build-and-test`, đối chiếu với `traceability.json`, `code-generation-plan.md` và `code-summary.md` của Code Generation.

**Kết quả: ĐẠT.** Không có mã yêu cầu nào chưa được bao phủ, không có mục nào bị bàn giao cho Unit khác (công việc không có Unit).

## Bao phủ theo từng mã

| Mã | Mô tả ngắn | Stage đã xây | Tệp đích |
|---|---|---|---|
| FR1.1 | `files` không import `conversations` | code-generation | `backend/src/app/modules/files/service.py` |
| FR1.2 | Endpoint tải tệp chuyển sang `conversations` | code-generation | `backend/src/app/modules/conversations/router.py` |
| FR1.3 | Không còn chu trình giữa các module | code-generation | `backend/pyproject.toml` |
| FR1.4 | OpenAPI của endpoint không đổi | code-generation | `backend/tests/api/test_openapi.py` |
| FR2.1 | Không import repository chéo module | code-generation | `backend/pyproject.toml` |
| FR2.2 | Thay import repository bằng thao tác công khai | code-generation | `backend/src/app/modules/shares/copies.py` |
| FR2.3 | Luồng sao chép chỉ điều phối | code-generation | `backend/src/app/modules/conversations/service.py` |
| FR3.1 | `Principal` ở `app/common` | code-generation | `backend/src/app/common/principal.py` |
| FR3.2 | Dựng `Principal` qua `AuthService` | code-generation | `backend/src/app/common/dependencies/auth.py` |
| FR3.3 | Ngoại lệ chính thức của `common/dependencies` | code-generation | `backend/pyproject.toml` |
| FR4.1 | Cấu hình `import-linter` | code-generation | `backend/pyproject.toml` |
| FR4.2 | Một lệnh chạy, chặn vi phạm | code-generation | `backend/pyproject.toml` |
| FR4.3 | CI chạy kiểm tra ranh giới | code-generation | `.github/workflows/ci.yml` |
| FR5.1 | Rule ESLint cấm import sâu | code-generation | `frontend/eslint.config.mjs` |
| FR5.2 | Sửa các dòng vi phạm, export qua `index.ts` | code-generation | `frontend/src/features/workspaces/index.ts` |
| FR5.3 | CI frontend chặn vi phạm | code-generation | `frontend/eslint.config.mjs` |
| FR6.1 | So sánh mốc test trước và sau | code-generation | `backend/tests/api/files/test_files.py` |
| FR6.2 | Cập nhật test theo vị trí mới | code-generation | `backend/tests/unit/test_principal.py` |
| FR7.1 | Ghi quyết định ranh giới vào tài liệu | code-generation | `backend/AGENTS.md` |
| NFR1 | Không đổi hành vi | code-generation | `backend/tests/api/shares/test_shares.py` |
| NFR2 | Hợp đồng API không đổi | code-generation | `backend/tests/api/test_openapi.py` |
| NFR3 | Bảo mật và cách ly không suy giảm | code-generation | `backend/tests/security/test_conversation_privacy.py` |
| NFR4 | Toàn vẹn giao dịch | code-generation | `backend/src/app/modules/shares/copies.py` |
| NFR5 | Dễ chẩn đoán | code-generation | `backend/pyproject.toml` |
| NFR6 | Kiểu và lint | code-generation | `backend/pyproject.toml` |

Tổng: 25 mã (19 FR và 6 NFR), 25 mã được bao phủ, 0 mã chưa bao phủ.

## Bằng chứng thực thi

Việc bao phủ ở trên chỉ ra nơi mã được xây. Bằng chứng chạy thật của từng mã nằm ở `test-results.md`: các bộ test backend (336 đạt), frontend (144 đạt, `e2e` 15 đạt), ba kiểm tra tĩnh, kiểm tra ranh giới (13 contract giữ) và kiểm tra hợp đồng API (không có thay đổi dưới `frontend/src/generated`). Các quy tắc thiết kế `BR1.1` đến `BR7.1` được truy vết riêng trong `construction/code-generation/traceability.json`.

## Phát hiện

Không có mã chưa bao phủ. Điểm cần nêu ở cổng duyệt: FR7.1 (tài liệu) chỉ được kiểm bằng rà soát, không có test tự động; các thử vi phạm cho NFR5 được chạy ở Code Generation, không chạy lại ở stage này.
