"""Permission catalog kept in code (database decisions phase 1 §4, phase 3).

The baseline migration holds the schema only, so these rows reach a database
through `uv run iam sync-permissions` after `dbmate up`. Keys are stable:
renaming one is a data migration, not an edit here.
"""

from typing import NamedTuple


class Permission(NamedTuple):
    resource: str
    action: str
    description: str


PERMISSIONS: tuple[Permission, ...] = (
    Permission(
        "organization", "manage", "Quản trị tổ chức; không cấp quyền đọc chat riêng"
    ),
    Permission("member", "manage", "Mời, khóa và quản lý thành viên"),
    Permission("role", "manage", "Quản lý vai trò và gán quyền"),
    Permission("conversation", "create", "Tạo conversation riêng"),
    Permission(
        "conversation", "share", "Chia sẻ snapshot của conversation do mình sở hữu"
    ),
    # One entry per tool in modules/ai/tools/__init__.py (action = tool name).
    Permission("tool", "get_current_time", "Tool xem ngày giờ hiện tại"),
    Permission("tool", "create_file", "Tool tạo tệp tải về (CSV, Markdown, TXT, XLSX)"),
    Permission(
        "tool", "read_skill", "Tool đọc hướng dẫn (skill) cách làm một loại việc"
    ),
    Permission("tool", "search_web", "Tool tìm kiếm trên web"),
    Permission("tool", "read_web_page", "Tool đọc một trang web công khai"),
)

#: What a personal workspace may do without roles: its owner is its only user.
PERSONAL_ALLOWED: frozenset[tuple[str, str]] = frozenset(
    {
        ("conversation", "create"),
        ("conversation", "share"),
        ("tool", "get_current_time"),
        ("tool", "create_file"),
        ("tool", "read_skill"),
        ("tool", "search_web"),
        ("tool", "read_web_page"),
    }
)
