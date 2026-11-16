"""Helpers every tool uses for its result (S15)."""

from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import UUID

import pytest
from langchain_core.utils.function_calling import convert_to_openai_tool

from app.common.exceptions.handlers import DomainError
from app.modules.ai.tools import TOOLS
from app.modules.ai.tools.interaction import ask_user
from app.modules.ai.tools.registry import ToolSpec, offered, usable
from app.modules.ai.tools.results import (
    LIMIT,
    ToolError,
    day_label,
    fold,
    listing,
    optional_uuid_arg,
    pick,
    plain,
    tool_error,
    uuid_arg,
)

ID = "0196f5c2-0000-7000-8000-000000000001"


def test_values_become_json_ready_in_the_local_time_zone():
    value = {
        "at": datetime(2026, 11, 16, 1, 30, tzinfo=UTC),
        "day": date(2026, 11, 16),
        "money": Decimal("12.0"),
        "rate": Decimal("1.5"),
        "id": UUID(ID),
        "tags": ("a", "b"),
    }
    assert plain(value) == {
        "at": "2026-11-16T08:30:00+07:00",
        "day": "2026-11-16",
        "money": 12,
        "rate": 1.5,
        "id": ID,
        "tags": ["a", "b"],
    }
    assert pick({"a": 1, "b": 2, "c": 3}, ["c", "a", "z"]) == {"c": 3, "a": 1}


def test_a_listing_shows_at_most_the_limit_and_says_how_many():
    result = listing([{"n": n} for n in range(LIMIT + 5)], total=LIMIT + 5, url="/x")
    assert (result["total"], result["shown"], result["url"]) == (LIMIT + 5, LIMIT, "/x")


def test_day_label_names_the_local_day():
    # 23:30 UTC on Thursday is already Friday morning in Vietnam.
    assert day_label(datetime(2026, 11, 5, 23, 30, tzinfo=UTC)) == "Thứ Sáu 06/11/2026"
    assert day_label(date(2026, 11, 8)) == "Chủ nhật 08/11/2026"


def test_ids_from_the_model_are_checked_with_a_message_it_can_act_on():
    assert uuid_arg(f" {ID} ", "Mã") == UUID(ID)
    assert optional_uuid_arg("  ", "Mã") is None
    with pytest.raises(ToolError, match="Mã không hợp lệ"):
        uuid_arg("UV-0012", "Mã")


def test_service_errors_and_names():
    assert "quyền" in str(tool_error(DomainError(403, "permission_denied")))
    assert str(tool_error(DomainError(500, "boom"))).startswith("Không lấy được")
    assert fold("Đặng Thị Ánh") == "dang thi anh"


def test_a_spec_needs_its_grant_its_permissions_and_its_service():
    clock = TOOLS["get_current_time"]
    plain_spec = ToolSpec(clock)
    assert usable(plain_spec, {"tool.get_current_time"})
    assert not usable(plain_spec, set())
    needs = ToolSpec(clock, requires=frozenset({"a.read", "b.read"}))
    assert not usable(needs, {"tool.get_current_time", "a.read"})
    assert usable(needs, {"tool.get_current_time", "a.read", "b.read"})
    either = ToolSpec(clock, requires_any=frozenset({"a.manage", "b.manage"}))
    assert usable(either, {"tool.get_current_time", "b.manage"})
    down = ToolSpec(clock, available=lambda: False)
    assert offered({"get_current_time": down}, {"tool.get_current_time"}) == set()


def test_every_tool_describes_each_parameter():
    for item in [*TOOLS.values(), ask_user]:
        schema = convert_to_openai_tool(item)["function"]["parameters"]
        properties = schema.get("properties", {})
        for name, schema in properties.items():
            assert schema.get("description"), (item.name, name)
