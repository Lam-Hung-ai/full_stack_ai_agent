# Sprint 0: Lưới an toàn

| | |
| --- | --- |
| Bắt đầu | 27/12/2026 |
| Kết thúc | 27/12/2026 |
| Nhánh | `refactor-2` |
| Phụ thuộc | QD-48 đến QD-52 đã chốt |
| Mốc | **M-A: Có lưới** |
| Câu hỏi | Q-19, Q-20 (không chặn code; chặn phần GitHub của BR-S0-OPS-03) |

## Mục tiêu

1. Biết chắc code gốc đang ở trạng thái nào, để sau này phân biệt lỗi cũ với lỗi do refactor.
2. Một lệnh `backend/scripts/gate.sh` phán đúng sai, agent, pre-commit và CI cùng gọi.
3. Các rủi ro lớn nhất của việc dời code có test canh: quên đăng nhập, lộ dữ liệu người khác, sập với dữ liệu lạ, đổi API.
4. Đo được khoảng cách tới kiến trúc đích.

## Không làm

- Dời hay đổi tên file nào trong `src/app` (S1).
- Bật Tach, import-linter trong cổng: code hiện tại còn vi phạm (S5).
- Siết thêm luật Ruff, Pyrefly (S7).

## Task

| Mã | Việc | Chi tiết | Nghiệm thu | Trạng thái |
| --- | --- | --- | --- | --- |
| BR-S0-DOC-01 | Dựng khung theo dõi | Kế hoạch sprint, 8 file sprint, `nhat-ky/`; ghi QD-48 đến QD-52 | Bảng theo dõi có đủ sprint; link không hỏng | ☑ |
| BR-S0-QA-01 | Đo code gốc | Ruff, Pyrefly, OpenAPI, toàn bộ test | Kết quả ghi ở mục "Số đo code gốc" | ☑ |
| BR-S0-BE-01 | Định dạng 7 file (L-49) | Chỉ `ruff format src tests`, commit riêng | `ruff format --check` sạch; AST không đổi | ☑ |
| BR-S0-OPS-01 | Cài Tach, import-linter | Theo [11](../11-huong-dan-tach-import-linter.md#cài-đặt); tắt plugin pytest của Tach | Test vẫn xanh; Tach báo khoảng 167 lỗi, hai luật đạt | ☑ |
| BR-S0-BE-02 | Sửa hai lỗi 500 (L-46, L-47) | `tests/api/test_bad_values.py` trước, rồi `common/exceptions/handlers.py` | Test đỏ trước khi sửa, xanh sau; OpenAPI không đổi | ☑ |
| BR-S0-BE-03 | Sinh lại `generated_tables.py` (L-48) | Bằng `uv run db generate`, không sửa tay | Lệch đúng một chú thích | ☑ |
| BR-S0-QA-02 | Dựng cổng và test hợp đồng | `gate.sh`, `tests/conftest.py`, `tests/contract/test_every_operation.py`, `tests/integration/test_generated_tables.py`; bốn gói dev; cấu hình pytest, coverage | `gate.sh full` xanh; bỏ một chỗ kiểm tra quyền thì đỏ | ☑ |
| BR-S0-OPS-02 | CI và hook gọi cổng | `ci.yml`, `.gitlab-ci.yml`, `.pre-commit-config.yaml`, `dependabot.yml` | actionlint sạch; hook chạy được | ☑ |
| BR-S0-OPS-03 | Thiết lập GitHub | Bảo vệ `main`, CodeQL, Dependabot | Đọc lại từ GitHub thấy cả ba đã bật | ☑ |
| BR-S0-DOC-02 | Đóng sprint | Tổng kết, bảng theo dõi, rủi ro | Definition of Done | ☑ |

**Migration**: không.

## Kịch bản nghiệm thu

1. **Agent** chạy `GATE_BASE=b0cba86 scripts/gate.sh full` trên cây sạch (`b0cba86` là commit định dạng, xem Q-20).
   - Dòng cuối là `ĐẠT: commit …, 0 file chưa commit`.
2. **Người dùng** gọi `GET /api/v1/workspaces?page=1000000000000000000`, hoặc tìm chat với ký tự NUL.
   - Nhận 422 `validation_error`, không phải 500.
3. **Agent** bỏ thử `CurrentUser` ở một route.
   - Cổng đỏ, nêu đúng route.

## Rủi ro riêng

- Cổng mới lần đầu chạy trên máy chủ GitHub, GitLab có thể đỏ vì khác môi trường (RR-27). Chỉ biết được khi push.

## Số đo code gốc

Commit `70e40c4`, đo ngày 27/12/2026:

| Kiểm tra | Kết quả |
| --- | --- |
| `ruff check` | Sạch |
| `ruff format --check` | 7 file lệch (L-49) |
| `pyrefly check` | 0 lỗi |
| OpenAPI so với file đã commit | Giống từng byte |
| `pytest` | 401 xanh; chia 6 nhóm song song mất 71 giây |

## Tổng kết

**Đã xong**: 10/10 task.

**Kiểm tra** ở commit `e7340fd`, `backend/` không còn file chưa commit:

| Kiểm tra | Kết quả |
| --- | --- |
| Định dạng, lint, kiểu | Sạch |
| Test | 408 xanh: 401 cũ, 7 mới. Không sửa assert nào |
| Độ phủ dòng vừa đổi, so với commit định dạng `b0cba86` | 100% (3 dòng) |
| OpenAPI | Giống từng byte |
| Tach, import-linter | 167 lỗi; 2/10 luật đạt, đúng mục tiêu |

- `gate.sh full` xanh trong 3 phút 50 giây ngay trước khi commit, cùng nội dung `backend/`. Sau commit, các kiểm tra trên được chạy lại theo nhóm song
  song.
- Kịch bản 3 đã thử thật: bỏ đăng nhập ở `GET /users/me` và bỏ điều kiện chủ sở hữu ở thư mục đều làm test đỏ, nêu đúng API.
- Kịch bản 2 là `tests/api/test_bad_values.py`: ba test đỏ (500) trước khi sửa, xanh sau khi sửa.

**Commit**

| Commit | Task |
| --- | --- |
| `8112585` | BR-S0-DOC-01 |
| `b0cba86` | BR-S0-BE-01 |
| `fb324dd` | BR-S0-OPS-01 |
| `a7a1331` | BR-S0-BE-02 |
| `de300cd` | BR-S0-BE-03 |
| `81ac1a7` | BR-S0-QA-02 |
| `e7340fd` | BR-S0-OPS-02 |

**GitHub** (BR-S0-OPS-03, bật bằng `gh` sau khi bạn cho phép)

| Thiết lập | Kết quả đọc lại |
| --- | --- |
| Bảo vệ `main` | Bốn job CI phải xanh, kể cả với quản trị viên ([12, mục 1](../12-cong-chat-luong.md#1-bộ-công-cụ)) |
| CodeQL | Lần quét đầu xanh; 1 cảnh báo (L-50) |
| Dependabot | 5 cảnh báo: 4 của `orjson` chưa có bản vá (RR-26), 1 mức thấp của `katex`, đã có bản 0.18.2 |

**Trước khi mở PR** thêm 3 test cho hai dòng chỉ đổi định dạng (TD-037): 411 test xanh, dòng mới phủ 100% khi so với `main`, không cần `GATE_BASE`.

**Thay đổi**: TD-035, TD-036, TD-037.

**Chưa kiểm chứng**: CI mới trên GitHub, GitLab (RR-27), vì chưa push.

**Để lại cho S1c**: test in cảnh báo `AsyncConnection was deleted while still open` khi thoát (H-10); test phải chạy tuần tự.
