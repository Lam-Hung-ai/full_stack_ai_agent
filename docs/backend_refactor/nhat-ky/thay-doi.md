# Thay đổi

Ghi khi làm khác kế hoạch, thiết kế hoặc phạm vi đã viết ở 01 đến 12.

| Mã | Ngày | Sprint | Đổi gì | Vì sao | File đã sửa | Task |
| --- | --- | --- | --- | --- | --- | --- |
| TD-034 | 27/12/2026 | — | Kế hoạch theo "bước 0 đến 7" thành sprint S0 đến S7, số giữ nguyên; mỗi sprint một file; nhật ký riêng cho đợt refactor, mã nối tiếp nhật ký chat | Người dùng yêu cầu theo dõi tổng quát được theo sprint, như `docs/audit_log` của hr-ai | `05-ke-hoach-thuc-hien.md` thành `05-ke-hoach-sprint.md`; 06, 10, 11, 12, README | BR-S0-DOC-01 |
| TD-035 | 27/12/2026 | S0 | `PYTEST_WORKERS=0` đặt ở CI, GitLab và từng lần gõ lệnh → là mặc định trong `gate.sh` cho tới S1c | Một chỗ phải nhớ sửa thay vì ba | 05, 12, S0, S1 | BR-S0-QA-02 |
| TD-036 | 27/12/2026 | S0 | Tài liệu ghi SonarQube Cloud "chưa dùng" → thực ra app đã cài sẵn vào repository | Thấy khi đọc cảnh báo trên GitHub | 12 | BR-S0-OPS-03 |
| TD-037 | 27/12/2026 | S0 | PR riêng cho commit định dạng → một PR `refactor-s0` cho cả Sprint 0, thêm `tests/unit/test_email.py`, `test_settings.py` | CI so độ phủ với `main`: hai dòng chỉ đổi định dạng mà không có test sẽ làm PR đỏ. Viết test, không nới ngưỡng | 05, S0 | BR-S0-QA-02 |
| TD-038 | 27/12/2026 | S0 | Xóa khỏi `mau/` các file đã cài vào repository | Hai bản giống nhau sẽ lệch dần; SonarCloud báo 36,6% code mới bị trùng ở PR #4 | 12, README, `mau/` | BR-S0-QA-02 |
| TD-039 | 27/12/2026 | S3 | `test_data_ownership.py` nhận lệnh ghi theo tên (`insert`, `update`) → theo đối tượng SQLAlchemy, và nhận cả `table.insert()` | `import insert as upsert` lách được; `members` cũ viết đúng kiểu đó | 12 | BR-S3-QA-01 |
| TD-040 | 27/12/2026 | S5 | Bỏ `concurrency = ["thread", "greenlet"]` của coverage | Dòng này ép coverage dùng bộ đo cũ. Trên Python 3.14 mặc định là `sys.monitoring`: so 5.979 dòng không lệch dòng nào, nhóm test đo thử từ 41,7 xuống 35,0 giây | 12 | BR-S5-OPS-01 |
| TD-041 | 27/12/2026 | S6 | 06 chép nguyên ba file cấu hình → trỏ tới file thật. `backend/AGENTS.md` §8.1: router được viết SQL khi quá phức tạp → SQL đặc thù dùng `text()` trong repository | Bản chép sẽ lệch dần; ngoại lệ cũ trái với §34 và luật `bang-chi-repository` | 06, `backend/AGENTS.md` | BR-S6-DOC-01 |
| TD-042 | 27/12/2026 | — | Sonar tính trùng lặp cả `db/` → không tính | Sonar trên `main` đỏ từ trước refactor (5,8%, ngưỡng 3%); cả 617 dòng trùng là migration và `schema.sql` tự sinh. Người dùng đồng ý | `.sonarcloud.properties` | — |
| TD-043 | 27/12/2026 | — | Module đưa nhau dòng database, dict ngầm và cả file → kiểu có tên: `StoredFile`, `Transcript`, `TranscriptTurn`, `UserQuestion`, `ToolApproval`, `TurnTrace`. `conversations`, `shares` thôi đọc `stored_files`; `shares` thôi dùng `ConversationService`. Luật mật khẩu từ `common` về `auth`; mỗi router tự ghi giới hạn tần suất; quyền superuser kiểm ngay trong `LlmAdminService`; truy vấn của `llm/catalog.py` về repository | Rà lại theo kit: A03, A05, A06, A10 mới đạt một phần (RR-31). Test mới `test_contracts.py` canh hai luật hợp đồng | 02, 04, 06, 07, 08; `backend/AGENTS.md` | — |
| TD-044 | 27/12/2026 | — | Hàng rào chỉ thử tay → `test_tools_catch.py` chạy Tach, import-linter thật trên 18 vi phạm mẫu ở mỗi lần CI. Thêm luật: import bằng chuỗi, bảng phải import theo tên, SQL viết tay không ghi, trigger và khóa ngoại ghi chéo phải khai báo (`FOLLOWS`). Truy vấn không giới hạn → tối đa 30 giây (`DB_STATEMENT_TIMEOUT_SECONDS`), mở kết nối tối đa 5 giây | Rà lại theo kit: A08, A18 mới đạt một phần; 6 trong 29 kiểu phá thử lọt qua mọi công cụ (RR-31) | 06, 07, 08; `backend/AGENTS.md`; `van-hanh.md`; `.env.example` | — |
| TD-045 | 27/12/2026 | — | Chỉ có `/health` → thêm `/health/ready` hỏi PostgreSQL và Redis. Tách khỏi `/health` vì hai câu trả lời dẫn tới hai việc khác nhau: khởi động lại, hay ngừng gửi request | Người dùng yêu cầu; khoảng trống A17 ở 08. Mất Redis vẫn 200 (`degraded`) vì ứng dụng còn chạy được. Mở kết nối riêng thay vì hỏi qua pool: thử thật với PostgreSQL bị đóng băng thì truy vấn trên kết nối có sẵn không bỏ ngang được | 02, 08; `van-hanh.md` §3; `backend/README.md` | — |
| TD-046 | 27/12/2026 | — | CI cài thư viện bằng `uv sync --frozen` → thêm `--no-build --no-binary-package agent-backend`: thư viện chỉ có mã nguồn thì bị từ chối, không được chạy script cài đặt. Xóa code thử nghiệm checkpoint ở `docs/experiments`, giữ README và hai báo cáo. Đóng 7 cảnh báo Sonar của `chat_eval.py`, `loadtest.py`, `storage.py` trên GitHub, kèm lý do | Người dùng đồng ý xử lý 10 cảnh báo cũ và xóa thứ không dùng. 7 cảnh báo kia nằm ở lệnh chạy bằng tay; chuyển sang AWS S3 thì phải thêm `ExpectedBucketOwner`. `--no-build` một mình làm hỏng bước cài vì dự án không có wheel | 12; `ci.yml`, `.gitlab-ci.yml`; `docs/experiments` | — |

## Mẫu ghi

```markdown
| TD-xxx | dd/mm/yyyy | S<n> | <từ → thành> | <vì sao> | <file> | BR-S<n>-<lớp>-<số> |
```
