# 12. Cổng chất lượng: format, lint, kiểu, test, pre-commit, CI

Mục tiêu: agent được tự do chọn cách làm, còn đúng hay sai thì máy phán. Đây là **bản rút gọn**: bản đầu có 19 cổng, bản này
giữ phần đã tìm ra lỗi thật hoặc che một rủi ro lớn.

Một công cụ chỉ được thêm khi đủ ba điều: bắt được lỗi mà các cổng hiện có bỏ lọt; không phải nuôi danh sách ngoại lệ dài;
và không đòi quyền ghi vào repository. Không đủ thì ghi vào [mục 3](#3-đã-thử-và-không-dùng) rồi thôi.

## 1. Bộ công cụ

**Chạy bằng một lệnh** `backend/scripts/gate.sh` (20 dòng). Agent, pre-commit và CI cùng gọi file này.

| Bắt lỗi gì | Công cụ | Ghi chú |
| --- | --- | --- |
| Định dạng; async, nuốt exception, múi giờ, bảo mật cục bộ | Ruff | 11 nhóm luật bắt lỗi, không bật nhóm văn phong |
| Kiểu dữ liệu | Pyrefly | Thêm một luật: tham số phải khai báo kiểu |
| Ranh giới module, tầng | Tach, import-linter | Xem [06](06-ranh-gioi-va-kiem-soat.md) |
| Nghiệp vụ | pytest, `-n auto` | Hơn 400 test, gần 2 phút; cảnh báo được coi là lỗi |
| Quên đăng nhập, lộ dữ liệu người khác, sập với dữ liệu lạ | Schemathesis | Một file, xem [mục 2](#2-một-file-test-che-ba-rủi-ro-lớn-nhất) |
| Module ghi nhầm bảng của module khác | `test_data_ownership.py` | Theo [07](07-so-huu-du-lieu.md) |
| Code mới không có test | diff-cover | Dòng vừa đổi phải được phủ ≥ 90% |
| API đổi ngoài ý muốn; file sinh tự động bị lệch | So lại từng byte | |

**Bật trên GitHub, miễn phí vì repository công khai**, không phải bảo trì gì:

| Thiết lập | Hiện tại | Bắt lỗi gì |
| --- | --- | --- |
| Bảo vệ nhánh `main` | Đã bật 27/12/2026 | Không có nó, CI đỏ vẫn merge được và mọi cổng khác vô nghĩa |
| CodeQL, default setup | Đã bật 27/12/2026 | Luồng dữ liệu từ người dùng tới chỗ nguy hiểm: SSRF, đọc file tùy ý, XSS. Quét cả Python, TypeScript và workflow |
| Dependabot alerts và security updates | Đã bật 27/12/2026 | Lỗ hổng trong thư viện, cả backend lẫn frontend |
| `dependency-review-action` trong CI | Chưa có | PR đưa vào thư viện có lỗ hổng |
| Quét khóa bí mật, chặn khi push | Đã bật | |

pre-commit chỉ có hai hook: phân tích tĩnh của backend (khoảng 1 giây) và lint, kiểu của frontend. Hook bỏ qua được bằng
`--no-verify`, nên chỉ để báo sớm; CI mới có quyền phán quyết.

**Cách bảo vệ `main`:** bốn job `backend`, `frontend`, `e2e`, `contract` phải xanh; cấm force-push và xóa nhánh; áp dụng cả với quản trị viên;
không bắt buộc người duyệt. Hệ quả: không push thẳng commit mới lên `main` được nữa, phải qua PR. Cần gấp thì tắt tạm ở Settings → Branches.

## 2. Một file test che ba rủi ro lớn nhất

`tests/contract/test_every_operation.py` (khoảng 140 dòng) đọc tài liệu OpenAPI, tự sinh dữ liệu rồi gọi **mọi API** bằng ba
loại người:

| Người gọi | Phải thế nào |
| --- | --- |
| Khách chưa đăng nhập | Bị từ chối ở mọi nơi, trừ 5 API khai báo công khai và nhóm `/auth/` |
| Người ngoài, và đồng nghiệp cùng tổ chức | Không chạm được gì của Alice: chat, thư mục, workspace, tổ chức |
| Quản trị viên với dữ liệu lạ | Không bao giờ nhận lỗi 500 |

API mới được kiểm tra ngay ngày nó xuất hiện, không cần viết thêm test. Dữ liệu sinh ra giống nhau mỗi lần chạy, nên không
chập chờn.

Kết quả trên code hiện tại: **không API nào lộ dữ liệu**, nhưng 6 API trả 500 khi `page` quá lớn. Đã thử cài lỗi để chắc nó bắt
được: route quên đăng nhập, bỏ điều kiện chủ sở hữu ở thư mục, bỏ xử lý lỗi database. Cả ba đều đỏ.

## 3. Đã thử và không dùng

Đo trên code thật, tháng 12/2026. Cột cuối là lúc nên xem lại.

| Công cụ | Kết quả thử | Xem lại khi |
| --- | --- | --- |
| mypy, basedpyright, ty; Pyrefly `strict`, `all` | Trong 14 lỗi kiểu cài vào, bắt thêm nhiều nhất 1 so với cấu hình đã chọn, kèm hàng chục tới hàng nghìn cảnh báo | |
| Semgrep | 0 lỗi trên code thật; hơn Ruff 1 trong 28 lỗi cài vào | |
| Vulture, deptry | Tìm ra 7 đoạn code chết, 3 gói quên khai báo, nhưng phải nuôi danh sách ngoại lệ 40 dòng | Dọn một lần là đủ |
| mutmut, Stryker (đo test có thật sự bắt lỗi không) | Rất tốt: tìm ra lỗ hổng test ở hàm chống SSRF. Chậm, kết quả cần người đọc | Chạy tay khi sửa code bảo mật |
| pytest-randomly, pytest-socket | Tìm ra 5 test phụ thuộc thứ tự (đã sửa); không test nào gọi mạng | |
| gitleaks | 3 báo động, cả 3 là giá trị giả. GitHub đã chặn khóa thật khi push | |
| zizmor, actionlint | 13 action chưa ghim hash, sửa một lần; CodeQL quét workflow | |
| plpgsql_check (lint 33 hàm SQL) | Không có lỗi thật, 4 báo nhầm; bắt đúng khi đổi tên cột mà quên sửa trigger | Migration bắt đầu sửa hàm thường xuyên |
| squawk (migration khóa bảng) | Hoạt động tốt, nhưng chưa rõ đã có dữ liệu production để lo chưa | Bảng đầu tiên có hàng triệu dòng |
| dependency-cruiser (frontend) | 1 vi phạm trên 1.624 cạnh | Frontend bắt đầu lộn xộn |
| Knip (frontend) | 54 component UI và 14 gói không ai dùng | Dọn một lần là đủ |
| typescript-eslint `strict`, SonarJS, jscpd | 230 và 118 cảnh báo, đa số văn phong; trùng lặp code 0,28% | |
| KICS, Scorecard, vacuum, splinter, lychee | Chủ yếu nhắc việc không áp dụng cho dự án này | |

### Dịch vụ bên ngoài

| Dịch vụ | Miễn phí cho repo công khai? | Vì sao chưa dùng |
| --- | --- | --- |
| SonarQube Cloud | Có | **Đã được cài sẵn** vào repository trước đợt này, đang báo 21 cảnh báo. Không đặt làm điều kiện merge: trùng Ruff và CodeQL |
| CodeRabbit | Có gói cho mã nguồn mở, nhưng không định nghĩa rõ | Đòi **quyền ghi** vào code và workflow |
| Semgrep Platform | Có, tới 10 người đóng góp | Trùng CodeQL; mặc định đòi quyền ghi workflow |
| Codecov | Có vẻ có; điều kiện không ghi rõ | `diff-cover` đã đủ |
| CodSpeed | Gói Hobby có; gói nguồn mở đòi license OSI | Chưa có mục tiêu hiệu năng |
| Harden-Runner | Có, trên máy của GitHub | CI không giữ khóa bí mật nào để bảo vệ |

Repository **chưa có file LICENSE**, nên vài gói miễn phí cho mã nguồn mở không áp dụng, và người khác không được phép dùng lại
code. Chọn license là quyết định của bạn. Tài liệu GitHub ghi CodeQL có sẵn cho repository công khai; riêng điều khoản của bản
CodeQL chạy trên máy cá nhân thì đòi license OSI, nên không cài bản đó.

## 4. Việc dọn một lần

| Việc | Ghi chú |
| --- | --- |
| Hai lỗi 500: `page` quá lớn; ký tự NUL trong tìm kiếm và tiêu đề chat | Một chỗ sửa, xem dưới |
| Sinh lại `generated_tables.py` | Lệch một chú thích so với schema |
| `orjson` 3.13.0: 4 lỗ hổng, mức tới 9,8, chưa có bản vá | Đi theo LangGraph và LangSmith; Dependabot sẽ báo khi có bản vá |
| `katex` ở frontend: 1 lỗ hổng mức thấp | Dependabot |
| Viết test cho nhánh "không đọc được địa chỉ" trong `ai/tools/public_url.py` | Đổi `return False` thành `return True` mà không test nào đỏ |
| Xóa 7 đoạn code chết: `optional_uuid_arg`, `pick`, `single`, `fold`, `KINDS`, `GeneratedFormat`, `read_prefix` | Vài hàm chỉ còn test gọi |
| Khai báo `pydantic`, `starlette`, `botocore` trong `pyproject.toml` | Đang dùng nhờ gói khác kéo theo |
| Xóa 54 component và 14 gói không dùng ở frontend | Ngoài đợt refactor backend |
| 224 chỗ ghi đường dẫn `/home/...` của máy cá nhân, chủ yếu trong `docs/` | Link hỏng với mọi người khác; repository đang công khai |

Sửa hai lỗi 500, trong hàm xử lý lỗi database của `error_handlers.py`:

```python
if isinstance(exc.orig, psycopg.DataError):
    # The value does not fit PostgreSQL: a NUL character, a number
    # beyond bigint. The request is wrong, not the server.
    return error_response(422, "validation_error")
```

`openapi.json` không đổi. Kèm `tests/api/test_bad_values.py`: đỏ trước khi sửa, xanh sau khi sửa.

## 5. Quy tắc cho agent

Chép mục này vào `backend/AGENTS.md` ở S6.

1. Chạy `scripts/gate.sh` sau mỗi thay đổi có nghĩa, `scripts/gate.sh full` trước khi báo xong.
2. Bằng chứng là dòng cuối `ĐẠT: commit ..., 0 file chưa commit`. Không có dòng đó thì chưa xong.
3. Cổng đỏ thì sửa code. Không sửa cấu hình cổng, không giảm ngưỡng, không skip test. Tin rằng luật sai thì dừng lại và hỏi.
4. Báo nhầm thật thì tắt đúng dòng, đúng mã, kèm lý do: `# noqa: BLE001 -- the provider's error is the answer here`.
5. Sửa lỗi thì viết test đỏ trước. Test chập chờn là lỗi: tìm nguyên nhân, không chạy lại cho tới khi xanh.
6. Route công khai mới phải thêm vào `ANYONE`; đọc bảng của module khác phải thêm vào `BORROWED`.
7. Không thêm công cụ kiểm tra mới khi chưa được hỏi.

## 6. Đưa vào kế hoạch

| Sprint | Làm gì |
| --- | --- |
| S0 | Bật các thiết lập GitHub. Thêm `gate.sh` (chưa có dòng `tach`, `lint-imports`), hai hook, CI, Dependabot, ba file test. Sửa hai lỗi 500, sinh lại `generated_tables.py` |
| S1c | Đổi mặc định `PYTEST_WORKERS` trong `gate.sh` từ `0` thành `auto`: test chạy song song được từ đây |
| S3 | `test_data_ownership.py` |
| S5 | Thêm hai dòng `tach`, `lint-imports` vào `gate.sh` |
| S7 | Ruff và Pyrefly theo `pyproject.quality.toml`: khoảng 10 chỗ tự sửa, 16 chỗ sửa tay. Dọn code chết, khai báo ba gói |

Cho tới S1c, `gate.sh` trong repository mặc định `PYTEST_WORKERS=0` (file mẫu là bản cuối, `auto`), vì fixture database hiện tại
đòi được chạy trước mọi test khác. Chạy tuần tự mất
hơn 3 phút.

File mẫu nằm ở [`mau/`](mau/), đúng cấu trúc thư mục của repository:

```bash
M=docs/backend_refactor/mau
mkdir -p backend/scripts backend/tests/contract
cp $M/backend/scripts/gate.sh backend/scripts/
cp $M/backend/tests/conftest.py backend/tests/
cp $M/backend/tests/contract/*.py backend/tests/contract/
cp $M/backend/tests/integration/*.py backend/tests/integration/
cp $M/backend/tests/api/*.py backend/tests/api/
cp $M/.pre-commit-config.yaml . && cp $M/.github/dependabot.yml .github/
cp $M/.github/workflows/ci.yml .github/workflows/
cd backend && uv add --dev "pytest-xdist==3.9.0" "pytest-cov==7.1.0" "diff-cover==12.0.0" "schemathesis==4.36.5"
```

- Từ `pyproject.quality.toml`, S0 chỉ lấy `[tool.coverage.run]` và `[tool.pytest.ini_options]`.
- Ở S0 sửa hai đường dẫn cho khớp code cũ: `from app.common import redis` trong `test_every_operation.py`, và
  `src/app/database/generated_tables.py` trong `test_generated_tables.py`.
- Commit `ruff format` nên vào `main` trước bằng PR riêng, để không bị tính là dòng mới chưa có test.
- `.gitlab-ci.yml`: job `backend` gọi `scripts/gate.sh full`, đặt `GIT_DEPTH: 0`.

## 7. Điểm mù còn lại

Cổng xanh không có nghĩa là đúng. Vẫn cần người ở các chỗ sau:

| Điểm mù | Giảm nhẹ bằng |
| --- | --- |
| Yêu cầu bị hiểu sai: code đúng, test đúng, nhưng sai việc | Bạn duyệt tiêu chí chấp nhận trước khi agent code |
| Agent tự nới cổng | Nhìn các file cấu hình trong diff. Chặn hẳn thì cần cấp cho agent tài khoản GitHub riêng và bật `CODEOWNERS` |
| Chất lượng câu trả lời của model, chèn lệnh vào prompt | `chat-eval`; công cụ như promptfoo tốn tiền gọi model, chưa đánh giá |
| Tranh chấp khi nhiều người ghi cùng lúc; hiệu năng | Ràng buộc trong database; `loadtest` |

**Chưa kiểm chứng:** CI mới chưa chạy lần nào trên máy chủ GitHub, GitLab. Phần còn lại đã chạy trên bản thử
sau refactor: `gate.sh full` xanh hoàn toàn.
