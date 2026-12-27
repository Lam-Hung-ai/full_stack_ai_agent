# 06. Ranh giới và kiểm soát tự động

Mục tiêu: mọi lỗi ở [01](01-hien-trang.md) nếu quay lại thì CI đỏ, không trông vào người review.

File này giữ cấu hình đầy đủ. Cách chạy, đọc lỗi và sửa: [11](11-huong-dan-tach-import-linter.md).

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
| `tests/architecture/` | Thư mục chưa khai báo, interface bị mất, repository bị công khai, `# tach-ignore` |

Hai lỗ hổng còn lại không có gì chặn: gõ sai tên trong contract (thử vi phạm một lần khi viết luật), và import bằng chuỗi
(nhìn khi review; code hiện tại không dùng).

Chỗ chồng duy nhất là thứ tự module: `importlinter.toml` cần nó để bắt module chưa khai báo. Thêm module mới phải sửa cả
hai file, và quên file nào thì CI cũng báo.

## `backend/tach.toml`

```toml
source_roots = ["src"]
exclude = []
respect_gitignore = false
root_module = "forbid"
ignore_type_checking_imports = false
forbid_circular_dependencies = true

# Tầng kỹ thuật
[[modules]]
path = "app"
depends_on = []

[[modules]]
path = "app.config"
depends_on = []

[[modules]]
path = "app.common"
depends_on = []

[[modules]]
path = "app.infrastructure"
depends_on = ["app.common", "app.config"]

# Module nghiệp vụ, thấp đến cao
[[modules]]
path = "app.modules.workspaces"
depends_on = ["app.common", "app.infrastructure"]

[[modules]]
path = "app.modules.llm"
depends_on = ["app.common", "app.config", "app.infrastructure"]

[[modules]]
path = "app.modules.ai"
depends_on = ["app.common", "app.config", "app.modules.llm"]

[[modules]]
path = "app.modules.auth"
depends_on = ["app.common", "app.config", "app.infrastructure", "app.modules.workspaces"]

[[modules]]
path = "app.modules.authorization"
depends_on = ["app.common", "app.infrastructure", "app.modules.workspaces"]

[[modules]]
path = "app.modules.folders"
depends_on = ["app.common", "app.infrastructure", "app.modules.workspaces"]

[[modules]]
path = "app.modules.files"
depends_on = ["app.common", "app.config", "app.infrastructure", "app.modules.authorization", "app.modules.workspaces"]

[[modules]]
path = "app.modules.conversations"
depends_on = ["app.common", "app.infrastructure", "app.modules.ai", "app.modules.authorization", "app.modules.files", "app.modules.folders", "app.modules.llm", "app.modules.workspaces"]

[[modules]]
path = "app.modules.shares"
depends_on = ["app.common", "app.config", "app.infrastructure", "app.modules.authorization", "app.modules.conversations", "app.modules.files", "app.modules.workspaces"]

[[modules]]
path = "app.modules.organizations"
depends_on = ["app.common", "app.config", "app.infrastructure", "app.modules.ai", "app.modules.auth", "app.modules.authorization", "app.modules.conversations", "app.modules.workspaces"]

# Lắp ráp: chỉ các đường này được import router, cleanup, observability
[[modules]]
path = "app.main"
depends_on = ["app.config", "app.infrastructure", "app.modules.ai", "app.modules.auth", "app.modules.authorization", "app.modules.conversations", "app.modules.files", "app.modules.folders", "app.modules.llm", "app.modules.organizations", "app.modules.shares", "app.modules.workspaces"]

[[modules]]
path = "app.tools"
depends_on = ["app.config", "app.infrastructure", "app.main", "app.modules.files", "app.modules.organizations", "app.modules.shares"]

# Bề mặt công khai. Không liệt kê = riêng tư (repository, service nội bộ).
[[interfaces]]
from = ['^app\.modules\.workspaces$']
expose = ['^service\.(WorkspaceService|organization_of)$', '^schemas\.(WorkspaceContext|WorkspaceResponse)$', '^dependencies\.(CurrentWorkspace|CurrentOrganization)$']

[[interfaces]]
from = ['^app\.modules\.authorization$']
expose = ['^service\.AuthorizationService$', '^catalog\.PERMISSIONS$']

[[interfaces]]
from = ['^app\.modules\.auth$']
expose = ['^service\.AuthService$']

[[interfaces]]
from = ['^app\.modules\.auth$']
expose = ['^service\.authenticate$']
visibility = ["app.main"]

[[interfaces]]
from = ['^app\.modules\.folders$']
expose = ['^service\.FolderService$']

[[interfaces]]
from = ['^app\.modules\.files$']
expose = ['^service\.(FileService|put_generated|discard)$', '^schemas\.DownloadResponse$', '^policy\.SUPPORTED_TYPES$', '^generation\.(GeneratedFileError|generate)$', '^rendering\.(Part|model_parts|text_part|weight)$']

[[interfaces]]
from = ['^app\.modules\.conversations$']
expose = ['^service\.ConversationService$', '^turns\.TurnService$', '^transcripts\.(TranscriptService|remap_bundle)$', '^tree\.TurnTree$']

[[interfaces]]
from = ['^app\.modules\.llm$']
expose = ['^catalog(\.(ModelCatalog|ModelChain|ModelSpec))?$', '^crypto\.EncryptionUnavailable$']

[[interfaces]]
from = ['^app\.modules\.ai$']
expose = ['^dependencies\.RunnerDep$', '^agents\.registry\.DEFAULT_AGENT$', '^models\.factory$', '^memory\.checkpoints\.(drop_checkpoints|durable_saver)$', '^runtime\.bundle\.AguiMessage$', '^runtime\.live\.(LiveStore|LiveView)$', '^runtime\.runner\.(Pause|Runner|TurnStatus|TURN_EVENT)$', '^runtime\.stream\.RunStream$', '^tools\.catalog\.(SPECS_BY_NAME|TOOL_RESOURCE)$', '^tools\.registry\.(offered|usable)$']

[[interfaces]]
from = ['^app\.modules\.ai$']
expose = ['^observability\.tracing\.flush_traces$', '^runtime\.agui\.turn_agent$']
visibility = ["app.main"]

[[interfaces]]
from = ['^app\.modules\.(auth|authorization|conversations|files|folders|llm|organizations|shares|workspaces)$']
expose = ['^router\.(router|[a-z]+_router)$']
visibility = ["app.main"]

[[interfaces]]
from = ['^app\.modules\.(files|organizations|shares)$']
expose = ['^cleanup\.purge_unattached$', '^copies\.purge_abandoned_copies$', '^roles\.RoleService$']
visibility = ["app.tools"]
```

Bề mặt của `ai` còn rộng (17 symbol) vì `conversations` điều khiển trực tiếp runner, checkpoint và stream. Đây là hiện
trạng được ghi lại, không phải mục tiêu; thu hẹp nó là việc riêng khi `ai` có người dùng thứ hai.

## `backend/importlinter.toml`

Từ bản 2.18, `ignore_imports` đổi tên thành `ignored_imports`. Cấu hình dưới dùng tên mới nên cần đúng phiên bản này trở
lên.

```toml
# Luật mà tach.toml không diễn tả được: thứ tự tầng, module mới phải khai báo,
# vai trò của file trong module, thư viện ngoài được dùng ở đâu.
# Cạnh module → module và bề mặt công khai chỉ khai báo ở tach.toml.
root_package = "app"
include_external_packages = true

[[contracts]]
id = "tang-ung-dung"
name = "Tầng của ứng dụng"
type = "layers"
containers = ["app"]
layers = ["tools", "main", "modules", "infrastructure", "common | config"]
exhaustive = true

[[contracts]]
id = "tang-module"
name = "Thứ tự module nghiệp vụ; module mới phải có chỗ ở đây"
type = "layers"
containers = ["app.modules"]
layers = [
    "organizations | shares",
    "conversations",
    "ai | auth | files | folders",
    "authorization | llm",
    "workspaces",
]
exhaustive = true

[[contracts]]
id = "khong-vong"
name = "Không vòng import, kể cả giữa các file trong một module"
type = "acyclic_siblings"
ancestors = ["app"]

[[contracts]]
id = "router-chi-main"
name = "Chỉ main.py được import router"
type = "protected"
protected_modules = ["app.modules.*.router"]
allowed_importers = ["app.main"]

[[contracts]]
id = "bang-chi-repository"
name = "Chỉ repository được dùng định nghĩa bảng"
type = "protected"
protected_modules = ["app.infrastructure.database.generated_tables"]
allowed_importers = [
    "app.modules.*.repository",
    "app.modules.conversations.attachment_repository",
    "app.modules.conversations.participant_repository",
    "app.modules.conversations.turn_repository",
    "app.modules.organizations.invitation_repository",
    "app.modules.organizations.member_repository",
    "app.modules.organizations.role_repository",
]
# Nợ kỹ thuật: ModelCatalog.chain tự viết truy vấn.
ignored_imports = [
    "app.modules.llm.catalog -> app.infrastructure.database.generated_tables",
]

[[contracts]]
id = "repository-khong-goi-nguoc"
name = "Repository không gọi service hay router"
type = "forbidden"
source_modules = [
    "app.modules.*.repository",
    "app.modules.conversations.attachment_repository",
    "app.modules.conversations.participant_repository",
    "app.modules.conversations.turn_repository",
    "app.modules.organizations.invitation_repository",
    "app.modules.organizations.member_repository",
    "app.modules.organizations.role_repository",
]
forbidden_modules = ["app.modules.*.service", "app.modules.*.router"]

[[contracts]]
id = "fastapi-dung-cho"
name = "FastAPI chỉ ở lớp HTTP; service và repository không dùng"
type = "protected"
protected_modules = ["fastapi", "starlette"]
allowed_importers = [
    "app.main",
    "app.infrastructure",
    "app.modules.*.router",
    "app.modules.*.dependencies",
    "app.common.pagination",         # khai báo Query cho limit, offset
    "app.modules.auth.credentials",  # băm mật khẩu trong threadpool
]

[[contracts]]
id = "s3-mot-cho"
name = "SDK của S3 chỉ ở infrastructure/storage và tools"
type = "forbidden"
source_modules = ["app.common", "app.config", "app.main", "app.modules"]
forbidden_modules = ["boto3", "botocore"]
allow_indirect_imports = true

[[contracts]]
id = "common-thuan"
name = "common không cần database, mạng hay framework AI"
type = "forbidden"
source_modules = ["app.common"]
forbidden_modules = ["sqlalchemy", "redis", "httpx", "boto3", "langchain", "langchain_core", "langgraph"]

[[contracts]]
id = "ai-khong-lan"
name = "Thư viện agent chỉ ở ai, conversations và llm"
type = "protected"
protected_modules = ["langchain", "langchain_core", "langgraph", "ag_ui", "ag_ui_langgraph"]
allowed_importers = [
    "app.modules.ai",
    "app.modules.conversations",
    "app.modules.llm",
    "app.tools.database",  # tạo bảng checkpoint
]
```

Cách đọc: `|` nghĩa là các module cùng tầng không được gọi nhau; `exhaustive` nghĩa là module không có tên trong danh sách
thì đỏ; `protected` liệt kê nơi **được phép** import, nên file mới tạo tự động bị cấm; `allow_indirect_imports` nghĩa là chỉ
cấm import trực tiếp.

**Nợ đã ghi nhận:** `llm/catalog.py` tự viết truy vấn thay vì qua repository. Để trong `ignored_imports` cho thấy rõ, không
sửa trong đợt này. Khi truy vấn được chuyển sang `LlmRepository`, công cụ sẽ tự báo dòng ngoại lệ đã thừa.

## `backend/tests/architecture/test_boundaries.py`

```python
"""What Tach and import-linter let through (docs/backend_refactor/06)."""

import re
import tomllib
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2]
SRC = BACKEND / "src"
CONFIG = tomllib.loads((BACKEND / "tach.toml").read_text(encoding="utf-8"))
MODULES = {
    module["path"]: module
    for module in CONFIG["modules"]
    if module["path"].startswith("app.modules.")
}


def test_every_module_folder_is_declared():
    # Neither tool sees a folder without `__init__.py`.
    folders = (SRC / "app/modules").iterdir()
    found = {f"app.modules.{f.name}" for f in folders if f.is_dir()}
    assert found - {"app.modules.__pycache__"} == MODULES.keys()


def test_every_used_module_declares_what_is_public():
    # Tach treats a module that matches no interface as fully public.
    used = {d for m in MODULES.values() for d in m["depends_on"] if d in MODULES}
    public = [
        p for i in CONFIG["interfaces"] if "visibility" not in i for p in i["from"]
    ]
    assert {m for m in used if not any(re.search(p, m) for p in public)} == set()


def test_no_repository_is_public():
    exposed = [name for i in CONFIG["interfaces"] for name in i["expose"]]
    assert not [name for name in exposed if "repository" in name]


def test_no_import_is_exempted_in_a_comment():
    files = SRC.rglob("*.py")
    assert not [path for path in files if "tach-ignore" in path.read_text("utf-8")]
```

Bốn test này chạy dưới một giây, không cần database. Đã thử cả bốn tình huống chúng phải chặn.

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

- SQL viết tay (`text("...")`) và trigger có thể đụng bảng của module khác. Cần review; hiện có 3 chỗ gọi hàm SQL qua
  `text()`.
- Hai công cụ này không phân biệt được đọc với ghi bảng của module khác. `test_data_ownership.py` ở
  [12](12-cong-chat-luong.md) lo phần đó, theo bảng ở [07](07-so-huu-du-lieu.md).
- Tất cả module dùng chung một tài khoản database, nên đây là ranh giới trong code, không phải ranh giới bảo mật.
