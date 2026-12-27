# 11. Hướng dẫn dùng Tach và import-linter

Dành cho agent và người làm refactor `backend/`. Đọc mục 1 đến 3 trước khi bắt đầu; các mục sau tra khi cần.

- Phiên bản: **Tach 0.35.3**, **import-linter 2.18**. Bài viết trên mạng về bản cũ có thể sai cú pháp, xem [mục 9](#9-nguồn).
- Cấu hình đầy đủ nằm ở [06](06-ranh-gioi-va-kiem-soat.md). File này không chép lại.
- Mọi lệnh và thông báo lỗi dưới đây đã chạy thật trên bản thử, trừ chỗ ghi rõ là theo tài liệu chính thức.

## 1. Hai công cụ làm gì

| | Tach | import-linter |
| --- | --- | --- |
| Trả lời câu hỏi | Module này có được gọi module kia không? Tên này có công khai không? | File loại này có được import thứ kia không? Thứ tự tầng đúng không? Có vòng không? |
| Cấu hình | `backend/tach.toml` | `backend/importlinter.toml` |
| Đơn vị | Module khai báo trong `[[modules]]` | Từng luật (contract) trong `[[contracts]]` |
| Ghi kết quả ra | `stderr` | `stdout` |
| Mã thoát khi có lỗi | 1 | 1 |

Cả hai chỉ đọc mã nguồn, không chạy app, không cần database hay `.env`. Mỗi lệnh dưới 1 giây.

**Nguyên tắc số một: sửa code cho đúng luật, không sửa luật cho khớp code.** Chỉ sửa cấu hình khi thiết kế thật sự đổi,
theo [mục 5](#5-công-thức-sửa-cấu-hình).

## 2. Lệnh hằng ngày

Chạy từ `backend/`. import-linter không tự tìm cấu hình ở thư mục cha.

```bash
uv run --frozen tach check --exact
COLUMNS=200 uv run --frozen lint-imports --no-logo
uv run --frozen pytest -q tests/architecture
```

Hai lệnh đầu nằm trong `scripts/gate.sh` ([12](12-cong-chat-luong.md)). Chạy riêng khi đang sửa ranh giới.

Kết quả đạt:

```text
✅ All modules validated!
Contracts: 10 kept, 0 broken.
8 passed
```

| Cần | Lệnh |
| --- | --- |
| Chỉ chạy một luật | `lint-imports --no-logo --contract khong-vong` (lặp `--contract` để chọn nhiều luật) |
| Đếm lỗi Tach | `tach check 2>&1 \| grep -c '\[FAIL\]'` |
| Xem một module gọi ai, ai gọi nó | `tach report src/app/modules/files --dependencies --usages --raw` |
| Mọi file mà một file phụ thuộc, kể cả gián tiếp | `tach map --closure src/app/modules/folders/service.py` |
| Đồ thị module dạng Mermaid | `tach show --mermaid -o /tmp/graph.mmd` |
| Tìm cạnh cần cắt để hết vòng | `import-linter drawgraph app.modules --show-cycle-breakers --show-import-totals` |

Bốn điều dễ nhầm:

- `COLUMNS=200` để import-linter không ngắt dòng giữa tên module.
- Nối `| tail` hoặc `| grep` thì mã thoát là của `tail`, `grep`. Muốn biết đạt hay không, đọc dòng `Contracts:` hoặc chạy
  không nối.
- Tach ghi ra `stderr`, nên lọc kết quả phải có `2>&1`.
- Hai tiến trình `lint-imports` chạy cùng lúc có thể làm hỏng cache của nhau. Chạy song song thì thêm `--no-cache`.

## 3. Dùng trong từng sprint

Cài ở [S0](sprints/sprint-0-luoi-an-toan.md), sau đó dùng làm thước đo. Không đợi tới S5.

### Cài đặt

Không gõ lại cấu hình bằng tay, trích thẳng từ [06](06-ranh-gioi-va-kiem-soat.md). Chạy từ gốc repository:

```bash
lay() { awk -v t="## \`backend/$1\`" '$0==t{s=1} s&&/^```(toml|python)$/{p=1;next} p&&/^```$/{exit} p' docs/backend_refactor/06-ranh-gioi-va-kiem-soat.md; }
lay tach.toml > backend/tach.toml
lay importlinter.toml > backend/importlinter.toml
cd backend && uv add --dev "tach==0.35.3" "import-linter==2.18"
```

Thêm `addopts = "-p no:tach"` vào `[tool.pytest.ini_options]` trong `backend/pyproject.toml`, vì Tach tự gắn một plugin vào
pytest. Code hiện tại vẫn xanh đủ 401 test sau khi cài.

Ở S5, lấy nốt test: `mkdir -p backend/tests/architecture`, rồi
`lay tests/architecture/test_boundaries.py > backend/tests/architecture/test_boundaries.py`.

### Luật nào phải đạt sau sprint nào

Đo trên bản thử, với cấu hình cuối cùng:

| Luật | Hiện tại | Sau S1 | Sau S2 | Sau S3 | Sau S4 |
| --- | --- | --- | --- | --- | --- |
| `router-chi-main` | Đạt | Đạt | Đạt | Đạt | Đạt |
| `ai-khong-lan` | Đạt | Đạt | Đạt | Đạt | Đạt |
| `tang-ung-dung` | Lỗi cấu hình | **Đạt** | Đạt | Đạt | Đạt |
| `fastapi-dung-cho` | Lỗi cấu hình | **Đạt** | Đạt | Đạt | Đạt |
| `s3-mot-cho` | Vỡ | **Đạt** | Đạt | Đạt | Đạt |
| `common-thuan` | Vỡ | **Đạt** | Đạt | Đạt | Đạt |
| `khong-vong` | Vỡ | Vỡ | **Đạt** | Đạt | Đạt |
| `tang-module` | Vỡ | Vỡ | Vỡ | **Đạt** | Đạt |
| `bang-chi-repository` | Lỗi cấu hình | Lỗi cấu hình | Lỗi cấu hình | Lỗi cấu hình | **Đạt** |
| `repository-khong-goi-nguoc` | Lỗi cấu hình | Lỗi cấu hình | Lỗi cấu hình | Lỗi cấu hình | **Đạt** |
| Số `[FAIL]` của `tach check` | 167 | 70 | 55 | 5 | **0** |

"Lỗi cấu hình" là bình thường: luật nhắc tới file chưa được tạo. Nhưng một luật như vậy làm **cả lần chạy dừng**, nên trước
khi xong S4 phải chọn luật bằng `--contract`:

```bash
# Sau S1. S2 thêm khong-vong, S3 thêm tang-module, từ S4 bỏ hết --contract.
uv run --frozen lint-imports --no-logo --contract router-chi-main --contract ai-khong-lan \
  --contract tang-ung-dung --contract fastapi-dung-cho --contract s3-mot-cho --contract common-thuan
uv run --frozen tach check 2>&1 | grep -c '\[FAIL\]'
```

Trước S4 không dùng `--exact`, vì cấu hình đích khai báo cả những phụ thuộc chưa xuất hiện.

Quy tắc cho mỗi commit:

1. Luật đã đạt không được vỡ lại.
2. Số `[FAIL]` không tăng so với commit trước. Con số trong bảng để tham khảo, lệch vài đơn vị không sao.
3. Không sửa `tach.toml` hay `importlinter.toml` để con số giảm. Nếu tin cấu hình đích sai, dừng lại và báo người dùng.

## 4. Đọc lỗi và sửa

### Tach

**`Cannot use 'X'. Module 'A' cannot depend on 'B'.`** A gọi B nhưng `tach.toml` không cho phép. Xét theo thứ tự:

1. Code đặt nhầm chỗ? Dời hàm về module sở hữu dữ liệu.
2. A thấp hơn B trong [sơ đồ tầng](02-kien-truc-dich.md)? Đảo chiều: B gọi A và truyền giá trị qua tham số. Không mở cạnh ngược.
3. Đây là quan hệ mới có chủ đích? Mở cạnh theo [mục 5](#5-công-thức-sửa-cấu-hình).

**`Module 'app' cannot depend on ...`** File đang nằm trong một thư mục chưa khai báo, nên Tach tính nó thuộc gói gốc `app`.
Trong S1 và S2, nguyên nhân thường là `users/`, `members/` chưa được gộp. Sau refactor, khai báo module mới.

**`The path 'X' is not part of the public interface for 'B'.`** Được phép gọi B, nhưng tên này là riêng tư:

| X là | Sửa |
| --- | --- |
| Repository | Gọi service của B. Service chưa có hàm cần thì viết thêm, không mở repository |
| Cả module: `from app.modules.b import service` | Import đúng tên: `from app.modules.b.service import BService` |
| Router, `cleanup` | Chỉ `main.py` hoặc `tools` được import |
| Hàm, lớp khác | Có hàm công khai làm được việc này chưa? Chưa thì mở thêm theo mục 5 |

**Các thông báo khác:**

| Thông báo | Nghĩa | Sửa |
| --- | --- | --- |
| `'A' does not depend on: ['B']` | Chỉ có với `--exact`: khai báo thừa, hoặc gõ sai tên B | Xóa B khỏi `depends_on` của A |
| `Circular dependency detected for module` | Các `depends_on` tạo thành vòng | Bỏ cạnh vừa thêm, đảo chiều một bên |
| `Skipped '...' due to a syntax error` | File hỏng cú pháp nên **không được kiểm tra** | Sửa cú pháp trước, rồi chạy lại |
| `[WARN] Module containing '...' not found` | `path` trỏ module không tồn tại; Tach **vẫn xanh** | Sửa `path` |
| `Configuration file not found` | Chạy sai thư mục | `cd backend` |

Tach luôn gợi ý chạy `tach sync` ở cuối lỗi. **Đừng làm theo**, xem [mục 6](#6-không-được-làm).

### import-linter

Khi luật vỡ, kết quả ghi rõ dòng code:

```text
Broken contracts
----------------

FastAPI chỉ ở lớp HTTP; service và repository không dùng
Illegal imports of protected package fastapi:
- app.modules.folders.service -> fastapi (l.110)
```

| Luật vỡ | Nghĩa | Sửa |
| --- | --- | --- |
| `tang-ung-dung` | Tầng dưới import tầng trên, ví dụ `infrastructure` gọi module | Truyền vào từ `main.py`, như [cổng xác thực](04-thiet-ke-chi-tiet.md#xác-thực) |
| `tang-module`: `is not allowed to import` | Sai thứ tự, hoặc hai module cùng tầng gọi nhau | Như `cannot depend on` của Tach |
| `tang-module`: `not listed as layers` | Module mới chưa có chỗ | Thêm vào đúng tầng, xem mục 5 |
| `khong-vong` | Các file hoặc module import vòng | Dời phần dùng chung xuống file thấp hơn. Công cụ gợi ý cạnh nên cắt, nhưng không biết ý nghĩa nghiệp vụ |
| `router-chi-main` | Router được import ngoài `main.py` | Dời logic cần dùng sang service |
| `bang-chi-repository` | File không phải repository dùng `generated_tables` | Chuyển truy vấn vào repository |
| `repository-khong-goi-nguoc` | Repository gọi service hoặc router | Đưa quyết định lên service, repository chỉ truy vấn |
| `fastapi-dung-cho` | Service, repository dùng `fastapi`, `starlette` | Ném lỗi bằng `app.common.errors`; nhận giá trị thường thay vì `Request`, `Depends` |
| `s3-mot-cho` | `boto3` nằm ngoài storage | Dùng client ở `infrastructure/storage` |
| `common-thuan` | `common` cần database, mạng hoặc AI | Dời sang `infrastructure` hoặc module |
| `ai-khong-lan` | Module khác dùng LangChain, LangGraph, AG-UI | Gọi qua bề mặt công khai của `ai` |

Chuỗi nhiều dòng `A -> B`, `B -> C` là import **gián tiếp**: A không gọi C, nhưng qua B thì có. Thường phải sửa ở giữa chuỗi.

Không thấy dòng `Contracts:` nghĩa là cấu hình sai và **chưa luật nào được kiểm tra**:

| Thông báo | Sửa |
| --- | --- |
| `Module '...' does not exist`, `"..." not present in the graph` | Vừa đổi tên hoặc xóa file: sửa tên trong `importlinter.toml`. Trước S4: chọn luật bằng `--contract` |
| `Missing layer in container 'app'` | Như trên, với tên tầng |
| `No matches for ignored import A -> B` | Khoản nợ đã được trả: xóa dòng đó khỏi `ignored_imports` |
| `Unrecognized option. Did you mean '...'?` | Gõ sai tên tùy chọn |
| `Syntax error in ...` | Sửa cú pháp file Python đó |
| `Could not read any configuration` | `cd backend` |

## 5. Công thức sửa cấu hình

Mỗi thay đổi ở đây là quyết định thiết kế: ghi lý do trong commit.

### Thêm module mới

Đã chạy thử trọn vẹn với module giả `invoices`. Tạo thư mục có `__init__.py` rỗng, rồi:

1. `tach.toml`, thêm khối module. Chỉ liệt kê phụ thuộc đang dùng thật:

   ```toml
   [[modules]]
   path = "app.modules.invoices"
   depends_on = ["app.infrastructure", "app.modules.authorization", "app.modules.workspaces"]
   ```

2. `tach.toml`, thêm `"app.modules.invoices"` vào `depends_on` của `app.main`, và `invoices` vào biểu thức `from` của khối
   interface router.
3. `importlinter.toml`, thêm vào đúng tầng của `tang-module`, ví dụ `"ai | auth | files | folders | invoices"`.
4. Nếu module khác gọi nó, thêm khối `[[interfaces]]`:

   ```toml
   [[interfaces]]
   from = ['^app\.modules\.invoices$']
   expose = ['^service\.InvoiceService$']
   ```

   Không có khối này thì **không** nghĩa là riêng tư hoàn toàn. Module không khớp interface nào được Tach coi là công khai
   hết. Test kiến trúc bắt trường hợp có module khác đang gọi nó.

### Các việc khác

| Việc | Sửa |
| --- | --- |
| Cho A gọi B | Thêm B vào `depends_on` của A. Trái thứ tự tầng thì không được; xem lại ranh giới |
| Mở thêm một tên công khai | Thêm vào `expose` của module đó. Ghi từng tên, dạng `'^service\.(A\|B)$'`, không dùng `.*` |
| Chỉ mở cho một nơi | Khối `[[interfaces]]` riêng có `visibility = ["app.main"]` |
| Thêm `xxx_repository.py` | Thêm đường dẫn đầy đủ vào `bang-chi-repository` và `repository-khong-goi-nguoc`. Không viết được `*_repository`, vì wildcard chỉ thay trọn một tên |
| Thêm service phụ, ví dụ `members.py` | Không phải sửa gì |
| Đổi tên hoặc xóa file | Tìm tên cũ trong cả hai file cấu hình |
| File mới thật sự cần `fastapi` | Thêm vào `allowed_importers` của `fastapi-dung-cho`, kèm chú thích lý do |
| Giới hạn một thư viện mới | Contract `protected`: `protected_modules = ["ten_thu_vien"]`, `allowed_importers` là nơi được dùng |
| Tạm chấp nhận một vi phạm | `ignored_imports = ["app.a.x -> app.b.y"]` kèm lý do. Hỏi người dùng trước |

Chọn `protected` thay vì `forbidden` khi có thể. `protected` liệt kê nơi được phép nên file mới tự động bị cấm; `forbidden`
liệt kê nơi bị cấm nên file mới tự động lọt. Bản nháp đầu của `fastapi-dung-cho` dùng `forbidden` và đã để lọt đúng như vậy.

## 6. Không được làm

| Đừng | Vì |
| --- | --- |
| `tach sync`, `tach init`, `tach mod` | Tự sửa `tach.toml` theo code hiện có, tức là hợp thức hóa vi phạm. Thử thật: `sync` thêm cạnh `files → conversations` rồi báo xanh |
| `# tach-ignore` | Tắt luật ngay tại chỗ, Tach không báo gì. Test kiến trúc chặn |
| Import trong hàm, hoặc dưới `TYPE_CHECKING` | Cả hai công cụ vẫn tính, và vòng phụ thuộc vẫn còn |
| `importlib.import_module("app....")` | Cả hai công cụ đều không thấy, nên vi phạm bị giấu đi |
| `unchecked = true`, `utility = true`, bỏ `depends_on` | Module được miễn kiểm tra, hoặc ai cũng gọi được |
| Tắt `forbid_circular_dependencies`, `exhaustive` | Mất đúng phần giá trị nhất |
| `tach show --web`, `tach upload` | Gửi cấu trúc dự án ra máy chủ bên ngoài |
| `tach test`, `pytest --tach` | Bỏ qua test mà công cụ cho là không liên quan. Dự án cần chạy đủ |
| Thêm `"."` hoặc `"tests"` vào `source_roots` | Hai gốc lồng nhau làm Tach lúc bắt lúc không ([#967](https://github.com/tach-org/tach/issues/967)) |

## 7. Báo xanh nhưng sai

Những lỗi cấu hình này không làm công cụ đỏ. Cột cuối là thứ bắt được chúng.

| Lỗi | Công cụ | Ai bắt |
| --- | --- | --- |
| Gõ sai tên trong `from` của `[[interfaces]]` | Tach coi module đó là công khai hết | Test kiến trúc |
| Gõ sai tên trong `depends_on` | Tach im lặng khi chạy không có `--exact` | `--exact` |
| Gõ sai tên thư viện ngoài | import-linter báo `KEPT` | Thử vi phạm khi viết luật |
| Wildcard không khớp file nào | import-linter báo `KEPT` | Thử vi phạm khi viết luật |
| Thư mục thiếu `__init__.py` | import-linter không thấy; Tach chỉ thấy nếu có import | Test kiến trúc |
| Bảng của module khác bị ghi qua SQL | Không công cụ nào thấy | Review, theo [07](07-so-huu-du-lieu.md) |

Nghi ngờ một luật có còn hoạt động không thì thử vi phạm: thêm một dòng import cấm, chạy công cụ, thấy đỏ, rồi xóa dòng đó.

## 8. Tra cứu cấu hình

### `tach.toml`

| Khóa | Nghĩa |
| --- | --- |
| `source_roots` | Thư mục gốc của import. Ở đây là `["src"]` |
| `root_module = "forbid"` | Code trong `src` nằm ngoài mọi module khai báo là lỗi |
| `forbid_circular_dependencies` | Cấm vòng giữa các module. Mặc định tắt |
| `ignore_type_checking_imports` | Mặc định **bật**, tức là bỏ qua `TYPE_CHECKING`. Dự án tắt |
| `respect_gitignore` | Mặc định bật: file khớp `.gitignore` không được kiểm tra. Dự án tắt |
| `[[modules]]`: `path`, `depends_on` | `depends_on = []` là không gọi ai. **Bỏ hẳn** khóa này là được gọi tất cả |
| `[[interfaces]]`: `from`, `expose` | Biểu thức chính quy, khớp **trọn** tên tính từ module: `service.FolderService` |
| `[[interfaces]]`: `visibility` | Chỉ các module này được dùng khối đó |

Một module khớp nhiều khối `[[interfaces]]` thì chỉ cần một khối cho phép. Tach còn có `layers`, `cannot_depend_on`,
`tach.domain.toml`; dự án không dùng, vì thứ tự tầng đã khai báo ở import-linter.

### `importlinter.toml`

| Loại contract | Dùng để | Tính import gián tiếp |
| --- | --- | --- |
| `layers` | Thứ tự trên xuống dưới | Có |
| `protected` | Chỉ danh sách này được import X | Không |
| `forbidden` | Nhóm này không được import X | Có, trừ khi `allow_indirect_imports = true` |
| `acyclic_siblings` | Không vòng giữa các file, thư mục cùng cấp | Không |
| `independence` | Các module không dính nhau theo mọi chiều | Có |
| `private_modules` | File tên bắt đầu bằng `_` chỉ dùng trong gói chứa nó | Không |

- Trong `layers`: `a | b` là cùng tầng và **không** được gọi nhau; `a : b` là cùng tầng và được gọi nhau.
- `exhaustive = true` cần có `containers`; file hoặc thư mục con chưa có tên trong danh sách thì vỡ.
- Wildcard: `*` thay đúng một tên, `**` thay nhiều cấp. `layers` không nhận wildcard trong danh sách tầng.
- Cấm thư viện ngoài cần `include_external_packages = true` và ghi tên gốc: `langgraph`, không phải `langgraph.graph`.
- `ignored_imports` là nợ sẽ trả. Riêng `forbidden` có `allowed_imports` cho ngoại lệ đúng thiết kế.
- `broken_contract_guidance = "..."` in thêm lời hướng dẫn khi luật vỡ. Dùng được khi một luật hay bị hiểu nhầm.
- Trước bản 2.18, `ignored_imports` tên là `ignore_imports`. Tên cũ vẫn chạy nhưng có cảnh báo.
- `pyproject.toml` được đọc **trước** `importlinter.toml`. Đừng thêm mục `[tool.importlinter]` vào đó, nếu không file kia bị bỏ
  qua.

## 9. Nguồn

Đọc ngày 27/12/2026.

| Nguồn | Dùng cho |
| --- | --- |
| Tach: [cấu hình](https://github.com/tach-org/tach/blob/v0.35.3/docs/usage/configuration.md), [lệnh](https://github.com/tach-org/tach/blob/v0.35.3/docs/usage/commands.md), [interface](https://github.com/tach-org/tach/blob/v0.35.3/docs/usage/interfaces.md) | Mục 2, 4, 8 |
| import-linter: [contract](https://github.com/import-linter/import-linter/tree/v2.18/docs/contract_types), [cách chạy](https://github.com/import-linter/import-linter/blob/v2.18/docs/get_started/run.md), [thay đổi theo bản](https://github.com/import-linter/import-linter/blob/v2.18/docs/release_notes.md) | Mục 2, 4, 8 |
| [Danh sách lỗi đang mở của Tach](https://github.com/tach-org/tach/issues) | Mục 6, 7 |
| [Mechanisms, not agreements](https://dev.to/serhovskyi/mechanisms-not-agreements-f9n) | Ý tưởng kiểm tra tên trong cấu hình, thử vi phạm để chứng minh luật |
| [The Modular Monolith](https://kindatechnical.com/microservices-architecture/modular-monolith-enforcing-boundaries.html) | Sửa import chứ không nới contract; luật import không thấy SQL |

Tra thêm bằng `npx ctx7@latest docs /tach-org/tach "..."` hoặc `/import-linter/import-linter`. Lưu ý khi tìm trên mạng:

- Bài dùng `tach.yml` hoặc `package.yml` là của Tach bản cũ.
- `DetachHead/dtach` là bản tách ra từ Tach, đã đóng ngày 19/11/2025 và gộp lại vào `tach-org/tach`. Không cài.
- Tài liệu Tach còn trỏ về `gauge-sh/tach`; repository đang được bảo trì là `tach-org/tach`.
