"""Reading a workbook for the model stays bounded on hostile files."""

import io
import time
import zipfile
from typing import Any
from uuid import uuid4

import openpyxl
import pytest

# `model_input` reaches the database session module: imported inside each test,
# after the `pg` fixture has pointed it at the test database.

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def workbook(*cells: tuple[int, int, Any]) -> bytes:
    book = openpyxl.Workbook()
    sheet = book.active
    assert sheet is not None
    for row, column, value in cells:
        sheet.cell(row=row, column=column, value=value)
    buffer = io.BytesIO()
    book.save(buffer)
    return buffer.getvalue()


def test_a_sheet_declaring_a_huge_size_is_read_by_what_it_holds(pg) -> None:
    from app.modules.files.model_input import _sheets

    # Declares A1:XFD1048576: padded to it, this took minutes.
    content = workbook((1, 1, "đầu"), (1_048_576, 2, "cuối"))
    began = time.monotonic()
    parts = _sheets("lon.xlsx", content)
    assert time.monotonic() - began < 5
    assert "đầu" in parts[0]["text"]


def test_a_workbook_that_unzips_too_large_is_refused(pg, monkeypatch) -> None:
    from app.modules.files import model_input
    from app.modules.files.model_input import Unreadable, _sheets

    monkeypatch.setattr(model_input, "MAX_WORKBOOK_UNZIPPED_BYTES", 1024)
    content = workbook((1, 1, "x" * 4096))
    with pytest.raises(Unreadable, match="quá lớn"):
        _sheets("bom.xlsx", content)


def test_a_file_that_is_not_a_zip_is_unreadable(pg) -> None:
    from app.modules.files.model_input import Unreadable, _sheets

    with pytest.raises(Unreadable):
        _sheets("hong.xlsx", b"not a zip")


def malformed_cell() -> bytes:
    """A number cell whose value is text: openpyxl raises while reading."""
    source = zipfile.ZipFile(io.BytesIO(workbook((1, 1, 5))))
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as target:
        for item in source.infolist():
            data = source.read(item)
            if item.filename == "xl/worksheets/sheet1.xml":
                data = data.replace(b"<v>5</v>", b"<v>abc</v>")
            target.writestr(item, data)
    return buffer.getvalue()


class Storage:
    def __init__(self, content: bytes) -> None:
        self.content = content
        self.kept: list[str] = []

    async def read_object(self, *, bucket: str, object_key: str, max_bytes: int):
        from app.infrastructure.storage.exceptions import ObjectNotFoundError

        if object_key.endswith(".json"):
            raise ObjectNotFoundError(object_key)
        return self.content

    async def put_object(self, **kwargs) -> None:
        self.kept.append(kwargs["object_key"])


async def test_a_file_broken_inside_is_named_unreadable_not_raised(pg) -> None:
    from app.modules.files.model_input import model_parts

    storage = Storage(malformed_cell())
    row = {
        "id": uuid4(),
        "content_type": XLSX,
        "original_name": "hong.xlsx",
        "bucket": "b",
        "object_key": "k",
    }
    parts = await model_parts(row, storage)  # type: ignore[arg-type]
    assert parts == [
        {"type": "text", "text": "[Tệp đính kèm hong.xlsx không đọc được: tệp hỏng]"}
    ]
    assert storage.kept == []
