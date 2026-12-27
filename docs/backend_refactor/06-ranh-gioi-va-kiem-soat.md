# 06. Ranh giới và kiểm soát tự động

Mục tiêu: mọi lỗi ở [01](01-hien-trang.md) nếu quay lại thì CI đỏ, không trông vào người review.

File này giải thích cấu hình; bản đang chạy là chính các file trong `backend/`. Cách chạy, đọc lỗi và sửa: [11](11-huong-dan-tach-import-linter.md).

## Hai công cụ, hai việc khác nhau

Kit khuyên bắt đầu bằng một công cụ chính (ADR-0011). Ở đây dùng hai vì thử thật cho thấy mỗi cái bắt được thứ cái kia
để lọt:

| Vi phạm cố ý | Tach 0.35.3 | import-linter 2.18 |
| --- | --- | --- |
| Mượn repository của module khác | **Bắt** | Lọt |
| Gọi module không khai báo | **Bắt** | Bắt nếu sai thứ tự tầng |
| Import router của module khác | **Bắt** | **Bắt** |
| Module mới chưa khai báo (có `__init__.py`) | Lọt | **Bắt** |
| Vòng import giữa các file trong một module | Lọt | **Bắt** |
| Repository gọi service | Lọt | **Bắt** |
| Service dùng `fastapi`, kể cả file mới tạo | Lọt | **Bắt** |
| Service viết truy vấn thẳng vào bảng | Lọt | **Bắt** |
| `boto3` nằm ngoài tầng storage | Lọt | **Bắt** |
| `common` dùng `sqlalchemy` | Lọt | **Bắt** |
| Thư mục module mới thiếu `__init__.py` | Lọt | Lọt |
| Xóa nhầm hoặc gõ sai khối `[[interfaces]]` của một module | Lọt | Lọt |
| Miễn trừ bằng chú thích `# tach-ignore` | Lọt | Bắt nếu trùng luật của nó |
| Gõ sai tên thư viện, hoặc wildcard không khớp gì, trong contract | | Lọt |
| Import bằng chuỗi (`importlib.import_module("...")`) | Lọt | Lọt |

Phân công, để không khai báo một điều ở hai nơi:

| Nơi | Là nguồn sự thật của |
| --- | --- |
| `backend/tach.toml` | Module nào được gọi module nào; symbol nào là công khai |
| `backend/importlinter.toml` | Thứ tự tầng; vai trò của file trong module; thư viện ngoài được dùng ở đâu; không vòng ở mức file |
| `tests/architecture/` | Thư mục chưa khai báo, interface bị mất hay mở cả file, repository bị công khai, `# tach-ignore`, import bằng chuỗi, phạm vi quét của Tach, hàm công khai đưa ra dòng database, quyền ghi bảng |

Những dòng cả hai cùng "Lọt" ở bảng trên đều do `tests/architecture/` bắt, trừ một: gõ sai tên thư viện trong contract vẫn chỉ lộ khi
[`test_tools_catch.py`](../../backend/tests/architecture/test_tools_catch.py) có vi phạm mẫu cho đúng thư viện đó.

Chỗ chồng duy nhất là thứ tự module: `importlinter.toml` cần nó để bắt module chưa khai báo. Thêm module mới phải sửa cả
hai file, và quên file nào thì CI cũng báo.

## `backend/tach.toml`

[Mở file](../../backend/tach.toml). Ba phần: tầng kỹ thuật, module nghiệp vụ xếp từ thấp đến cao với `depends_on` tường minh, và `[[interfaces]]`
liệt kê symbol công khai. Symbol không được liệt kê là riêng tư.

Bề mặt của `ai` còn rộng (17 symbol) vì `conversations` điều khiển trực tiếp runner, checkpoint và stream. Đây là hiện
trạng được ghi lại, không phải mục tiêu; thu hẹp nó là việc riêng khi `ai` có người dùng thứ hai.

## `backend/importlinter.toml`

Từ bản 2.18, `ignore_imports` đổi tên thành `ignored_imports`. File này dùng tên mới nên cần đúng phiên bản này trở
lên.

[Mở file](../../backend/importlinter.toml): mười luật, mỗi luật có tên tiếng Việt nói rõ nó cấm gì.

Cách đọc: `|` nghĩa là các module cùng tầng không được gọi nhau; `exhaustive` nghĩa là module không có tên trong danh sách
thì đỏ; `protected` liệt kê nơi **được phép** import, nên file mới tạo tự động bị cấm; `allow_indirect_imports` nghĩa là chỉ
cấm import trực tiếp.

Hiện không còn dòng `ignored_imports` nào: truy vấn của `llm/catalog.py` đã về `LlmRepository`.

## `backend/tests/architecture/test_boundaries.py`

[Mở file](../../backend/tests/architecture/test_boundaries.py).

Năm test này chạy dưới một giây, không cần database. Đã thử các tình huống chúng phải chặn.

[`test_contracts.py`](../../backend/tests/architecture/test_contracts.py) xem thứ Tach không xem: tên được công khai thì **đưa ra cái gì**. Hai luật:
công khai từng tên, không công khai cả file (kể cả nới interface thành `.*`); hàm công khai phải khai báo kiểu trả về và không có `RowMapping`.

[`test_tools_catch.py`](../../backend/tests/architecture/test_tools_catch.py) kiểm chính hai công cụ: chép code ra chỗ tạm, thêm 18 vi phạm, chạy Tach
và import-linter thật, đòi mỗi vi phạm bị gọi đúng tên và **cả mười** luật đều vỡ. Luật bị xóa, nới hay gõ sai thì code sạch vẫn xanh, chỉ test này đỏ.

## Cài đặt và CI

Cài ở S0 để dùng trong lúc refactor; bật trong CI ở S5, khi mọi luật đã đạt.

```bash
cd backend
uv add --dev "tach==0.35.3" "import-linter==2.18"
```

Khóa đúng phiên bản vì test so khớp câu báo lỗi. Thử thật cho thấy lệnh này thêm 12 gói vào nhóm dev và không đổi phiên
bản gói nào đang có. Tach còn tự cài một plugin pytest in lời khuyên ở mỗi lần chạy: tắt bằng `addopts = "-p no:tach"` trong
`[tool.pytest.ini_options]`.

Trong CI, hai lệnh này nằm trong `scripts/gate.sh` ([12](12-cong-chat-luong.md)); không thêm bước riêng:

```bash
uv run --frozen tach check --exact
uv run --frozen lint-imports --no-logo --no-cache
```

`--exact` làm đỏ khi `tach.toml` khai báo phụ thuộc không còn dùng, để đồ thị không phình dần.

## Quy tắc sửa cấu hình

- Không chạy `tach sync`: lệnh đó ghi hiện trạng vào cấu hình, tức là tự hợp thức hóa vi phạm.
- Thêm một cạnh giữa hai module, hoặc mở thêm symbol công khai, là quyết định thiết kế: nêu lý do trong commit.
- Không bao giờ đưa repository vào bề mặt công khai. Có test chặn.
- Không né bằng import trễ trong hàm hay `TYPE_CHECKING`: cả hai công cụ đều tính chúng. Không dùng `# tach-ignore`: có
  test chặn.
- Dòng mới trong `ignored_imports` phải kèm lý do ở chú thích.

## Những gì hàng rào này không bảo vệ

- Hai công cụ này không phân biệt được đọc với ghi bảng của module khác. `test_data_ownership.py` lo phần đó, theo bảng ở
  [07](07-so-huu-du-lieu.md), kể cả SQL viết tay và những gì trigger, khóa ngoại tự ghi. SQL ghép từ nhiều mảnh thì đỏ luôn vì không đọc được.
- Hàm SQL (`can_read_share`…) đọc bảng của nhiều module; chỉ review khi sửa migration.
- Tất cả module dùng chung một tài khoản database, nên đây là ranh giới trong code, không phải ranh giới bảo mật.
