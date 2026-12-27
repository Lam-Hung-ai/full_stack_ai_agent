"""Files the application writes for the user (use case D06, QD-31).

Renders text or rows into bytes. Spreadsheet cells are written as data, never as
formulas (CSV/formula injection). `FileService` stores the result; who may
create a file, how many, and what it is attached to is the caller's rule.
"""

import csv
import io
import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Literal

type GeneratedFormat = Literal["csv", "md", "txt", "xlsx"]

XLSX_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@dataclass(frozen=True)
class OutputType:
    mime: str
    extension: str


OUTPUT_TYPES: dict[str, OutputType] = {
    "csv": OutputType("text/csv", ".csv"),
    "md": OutputType("text/markdown", ".md"),
    "txt": OutputType("text/plain", ".txt"),
    "xlsx": OutputType(XLSX_MIME, ".xlsx"),
}

MAX_GENERATED_BYTES = 5 * 1024 * 1024
MAX_ROWS = 10_000
MAX_COLUMNS = 100
MAX_NAME = 120
#: A cell starting with one of these is read as a formula by spreadsheets.
FORMULA_START = ("=", "+", "-", "@", "\t", "\r")


class GeneratedFileError(ValueError):
    """The request cannot become a file; the message is shown to the model."""


def file_name(name: str, output: OutputType) -> str:
    """A readable file name with the format's extension: models like
    `bang_chi_phi`, people read "bang chi phi" better."""
    stem = re.sub(r"[\x00-\x1f/\\:*?\"<>|_]+", " ", name).strip(" .")
    if stem.lower().endswith(output.extension):
        stem = stem[: -len(output.extension)].strip(" .")
    stem = " ".join(stem.split())[: MAX_NAME - len(output.extension)] or "tep"
    return stem + output.extension


def _as_text(value: Any) -> str:
    if isinstance(value, int | float) and not isinstance(value, bool):
        return str(value)  # a negative number is data, not a formula
    text = "" if value is None else str(value)
    return "'" + text if text.startswith(FORMULA_START) else text


def _check_rows(rows: Sequence[Sequence[Any]] | None) -> Sequence[Sequence[Any]]:
    if not rows:
        raise GeneratedFileError("tệp csv, xlsx cần `rows`")
    if len(rows) > MAX_ROWS or any(len(row) > MAX_COLUMNS for row in rows):
        raise GeneratedFileError(f"tối đa {MAX_ROWS} dòng, mỗi dòng {MAX_COLUMNS} cột")
    return rows


def _csv(rows: Sequence[Sequence[Any]]) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    for row in rows:
        writer.writerow([_as_text(value) for value in row])
    # A BOM lets spreadsheet apps read Vietnamese text as UTF-8.
    return ("﻿" + buffer.getvalue()).encode()


def _xlsx(rows: Sequence[Sequence[Any]]) -> bytes:
    from openpyxl import Workbook
    from openpyxl.cell.cell import Cell

    workbook = Workbook()
    sheet = workbook.active
    assert sheet is not None
    for r, row in enumerate(rows, start=1):
        for c, value in enumerate(row, start=1):
            cell = sheet.cell(row=r, column=c)
            assert isinstance(cell, Cell)  # a new sheet has no merged cells
            if isinstance(value, bool) or not isinstance(value, int | float):
                cell.value = "" if value is None else str(value)
                cell.data_type = "s"  # text even when it starts with "="
            else:
                cell.value = value
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


@dataclass(frozen=True)
class GeneratedFile:
    """Rendered bytes, not stored yet."""

    name: str
    content_type: str
    body: bytes


def generate(
    name: str, fmt: str, content: str | None, rows: Sequence[Sequence[Any]] | None
) -> GeneratedFile:
    output = OUTPUT_TYPES.get(fmt)
    if output is None:
        raise GeneratedFileError(f"không hỗ trợ định dạng {fmt!r}")
    return GeneratedFile(
        file_name(name, output), output.mime, _render(fmt, content, rows)
    )


def _render(
    fmt: str, content: str | None, rows: Sequence[Sequence[Any]] | None
) -> bytes:
    if fmt == "csv":
        data = _csv(_check_rows(rows))
    elif fmt == "xlsx":
        data = _xlsx(_check_rows(rows))
    elif fmt in ("md", "txt"):
        if not content:
            raise GeneratedFileError("tệp md, txt cần `content`")
        data = content.encode()
    else:
        raise GeneratedFileError(f"không hỗ trợ định dạng {fmt!r}")
    if len(data) > MAX_GENERATED_BYTES:
        raise GeneratedFileError(f"tệp vượt quá {MAX_GENERATED_BYTES} byte")
    return data
