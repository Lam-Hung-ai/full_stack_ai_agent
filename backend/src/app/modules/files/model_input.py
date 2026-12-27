"""What the model reads of the files attached to a turn (QD-39).

A stored question keeps AG-UI parts that only name each file
(`stored-file:<id>`). Right before a turn runs, each becomes parts the model
can read:

- image: the picture itself, base64;
- PDF and Word: a JPEG of each page, so the model sees text, tables, layout
  and scans as a person does; Word goes through Gotenberg to PDF first;
- Excel: each sheet as CSV text;
- text, Markdown, CSV, JSON: the text inline.

Rendering a document or reading a workbook is slow, so the result is kept
next to the file (`<object key>.model-v<N>.json`) and reused by later turns;
a failure is not kept, the next turn tries again.
"""

import asyncio
import base64
import csv
import io
import json
import logging
import zipfile
from collections.abc import Iterable
from datetime import date, datetime, time
from typing import Any
from uuid import UUID

import openpyxl
import pymupdf
from sqlalchemy import RowMapping

from app.infrastructure import documents
from app.infrastructure.database.session import SessionFactory
from app.infrastructure.storage.client import ObjectStorage
from app.infrastructure.storage.exceptions import (
    ObjectNotFoundError,
    ObjectStorageError,
)
from app.infrastructure.storage.file_types import PDF
from app.modules.files.policy import (
    CHAT_FILE_TYPES,
    MAX_DOCUMENT_PAGES,
    MAX_FILE_BYTES,
    MAX_TEXT_CHARS,
    MAX_TURN_FILE_BYTES,
    MAX_TURN_IMAGES,
    STORED_FILE_SCHEME,
)
from app.modules.files.repository import FileRepository

logger = logging.getLogger(__name__)

#: Bump when what a document or workbook becomes changes: older kept results
#: are then ignored.
RENDER_VERSION = 1
#: Longer side of a page picture: A4 at about 140 dpi, small print stays
#: legible.
PAGE_LONG_SIDE = 1600
JPEG_QUALITY = 80
#: A kept result holds at most `MAX_DOCUMENT_PAGES` pictures.
MAX_KEPT_BYTES = 64 * 1024 * 1024
#: Uncompressed size a workbook may unzip to: openpyxl reads all its shared
#: strings at once, so a small zip of repeated text could fill the memory.
MAX_WORKBOOK_UNZIPPED_BYTES = 256 * 1024 * 1024

type Part = dict[str, Any]


class Unreadable(Exception):
    """A file the model cannot be given; `reason` is said to the model."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


async def resolve_files(
    messages: list[dict[str, Any]],
    *,
    session_factory: SessionFactory,
    storage: ObjectStorage,
) -> list[dict[str, Any]]:
    """Model input for a turn: each stored file part becomes what the model
    can read. Runs inside the turn, after the request's transaction has
    committed."""
    # Newest question first, so the budget keeps the files asked about now.
    ids = list(
        dict.fromkeys(
            UUID(part["id"])
            for message in reversed(messages)
            if _has_parts(message)
            for part in message["content"]
            if _stored(part)
        )
    )
    if not ids:
        return messages
    async with session_factory() as session:
        rows = {row["id"]: row for row in await FileRepository(session).by_ids(ids)}
    resolved: dict[str, list[Part]] = {}
    budget, pictures = MAX_TURN_FILE_BYTES, MAX_TURN_IMAGES
    for file_id in ids:
        row = rows.get(file_id)
        if row is None:
            resolved[str(file_id)] = [_text("[Tệp đính kèm không còn]")]
            continue
        parts = await model_parts(row, storage) if budget > 0 and pictures > 0 else []
        size, count = _weight(parts)
        if not parts or size > budget or count > pictures:
            resolved[str(file_id)] = [_not_sent(row["original_name"])]
            continue
        budget, pictures = budget - size, pictures - count
        resolved[str(file_id)] = parts
    return [
        {
            **message,
            "content": [
                item
                for part in message["content"]
                for item in (resolved[part["id"]] if _stored(part) else [part])
            ],
        }
        if _has_parts(message)
        else message
        for message in messages
    ]


async def model_parts(row: RowMapping, storage: ObjectStorage) -> list[Part]:
    """What the model reads of one stored file."""
    kind = CHAT_FILE_TYPES[row["content_type"]].kind
    name = row["original_name"]
    converted = kind in ("document", "spreadsheet")
    if converted and (kept := await _kept(row, storage)) is not None:
        return kept
    content = await storage.read_object(
        bucket=row["bucket"], object_key=row["object_key"], max_bytes=MAX_FILE_BYTES
    )
    if kind == "image":
        return [_picture(content, row["content_type"], name)]
    if kind == "text":
        return [_text_file(name, content.decode("utf-8", errors="replace"))]
    try:
        if kind == "spreadsheet":
            parts = await asyncio.to_thread(_sheets, name, content)
        else:
            pdf = content
            if row["content_type"] != PDF.mime:
                pdf = await _word_to_pdf(content)
            parts = await asyncio.to_thread(_pages, name, pdf)
    except Unreadable as error:
        logger.info(
            "chat.file_unreadable",
            extra={"fields": {"file_id": str(row["id"]), "reason": error.reason}},
        )
        return [_text(f"[Tệp đính kèm {name} không đọc được: {error.reason}]")]
    except Exception:
        # A file malformed inside (a cell, a page) must not fail this turn
        # and every later one of the conversation that still carries it.
        logger.exception(
            "chat.file_unreadable", extra={"fields": {"file_id": str(row["id"])}}
        )
        return [_text(f"[Tệp đính kèm {name} không đọc được: tệp hỏng]")]
    await _keep(row, storage, parts)
    return parts


async def _word_to_pdf(content: bytes) -> bytes:
    try:
        return await documents.to_pdf(content)
    except documents.ConversionUnavailable as error:
        raise Unreadable("chưa chuyển được tệp Word sang PDF lúc này") from error


def _pages(name: str, pdf: bytes) -> list[Part]:
    """A picture of each page, from the first, with its number."""
    try:
        document = pymupdf.open(stream=pdf, filetype="pdf")
    except Exception as error:
        raise Unreadable("tệp hỏng hoặc không phải PDF") from error
    with document:
        if document.needs_pass:
            raise Unreadable("tệp có mật khẩu")
        total = document.page_count
        if total == 0:
            raise Unreadable("tệp không có trang nào")
        shown = min(total, MAX_DOCUMENT_PAGES)
        intro = f"Tệp đính kèm {name}: {total} trang, ảnh từng trang bên dưới."
        if shown < total:
            intro = (
                f"Tệp đính kèm {name}: {total} trang; chỉ có ảnh {shown} trang "
                f"đầu, các trang sau không được gửi."
            )
        parts = [_text(intro)]
        for index in range(shown):
            page = document[index]
            zoom = PAGE_LONG_SIDE / max(page.rect.width, page.rect.height)
            pixmap = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
            parts.append(_text(f"Trang {index + 1}/{total} của {name}:"))
            parts.append(
                _picture(
                    pixmap.tobytes("jpeg", jpg_quality=JPEG_QUALITY),
                    "image/jpeg",
                    f"{name} - trang {index + 1}",
                )
            )
    return parts


def _sheets(name: str, content: bytes) -> list[Part]:
    """Each sheet as CSV of its values (a formula gives the value Excel last
    saved), within `MAX_TEXT_CHARS` for the whole workbook."""
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            unzipped = sum(item.file_size for item in archive.infolist())
    except zipfile.BadZipFile as error:
        raise Unreadable("tệp Excel hỏng hoặc không đọc được") from error
    if unzipped > MAX_WORKBOOK_UNZIPPED_BYTES:
        raise Unreadable("tệp Excel quá lớn khi giải nén")
    try:
        book = openpyxl.load_workbook(
            io.BytesIO(content), read_only=True, data_only=True
        )
    except Exception as error:
        raise Unreadable("tệp Excel hỏng hoặc không đọc được") from error
    parts: list[Part] = []
    room = MAX_TEXT_CHARS
    try:
        for sheet in book.worksheets:
            label = f'Tệp đính kèm {name}, sheet "{sheet.title}"'
            if sheet.sheet_state != "visible":
                label += " (ẩn)"
            if room <= 0:
                parts.append(_text(f"[{label}: không gửi, vượt giới hạn ký tự]"))
                continue
            # The size a sheet declares can be anything ("A1:XFD1048576"):
            # read what it holds, not empty cells padded up to that size.
            sheet.reset_dimensions()
            text, cut = _csv(sheet.iter_rows(values_only=True), room)
            room -= len(text)
            if not text:
                parts.append(_text(f"{label}: trống."))
                continue
            note = "\n\n[Phần sau bị cắt: vượt giới hạn ký tự]" if cut else ""
            parts.append(_text(f"{label}, dạng CSV:\n\n{text}{note}"))
    finally:
        book.close()
    if not parts:
        raise Unreadable("tệp không có sheet dữ liệu")
    return parts


def _csv(rows: Iterable[tuple[Any, ...]], room: int) -> tuple[str, bool]:
    """CSV of `rows` without trailing empty rows and columns, cut to `room`
    characters; also whether it was cut."""
    kept: list[list[str]] = []
    size, cut = 0, False
    for row in rows:
        cells = [_cell(value) for value in row]
        while cells and not cells[-1]:
            cells.pop()
        kept.append(cells)
        size += sum(len(cell) + 1 for cell in cells) + 1
        if size > room:
            cut = True
            break
    while kept and not kept[-1]:
        kept.pop()
    width = max((len(cells) for cells in kept), default=0)
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    for cells in kept:
        writer.writerow(cells + [""] * (width - len(cells)))
    return buffer.getvalue()[:room].rstrip("\n"), cut


def _cell(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.date().isoformat() if value.time() == time() else value.isoformat()
    if isinstance(value, date | time):
        return value.isoformat()
    return str(value)


async def _kept(row: RowMapping, storage: ObjectStorage) -> list[Part] | None:
    try:
        raw = await storage.read_object(
            bucket=row["bucket"], object_key=_kept_key(row), max_bytes=MAX_KEPT_BYTES
        )
    except ObjectNotFoundError:
        return None
    except ObjectStorageError:
        logger.warning(
            "chat.file_render_read_failed",
            extra={"fields": {"file_id": str(row["id"])}},
        )
        return None
    try:
        parts = json.loads(raw)
    except ValueError:
        return None
    return parts if isinstance(parts, list) else None


async def _keep(row: RowMapping, storage: ObjectStorage, parts: list[Part]) -> None:
    body = json.dumps(parts, ensure_ascii=False).encode()
    if len(body) > MAX_KEPT_BYTES:
        return
    try:
        await storage.put_object(
            bucket=row["bucket"],
            object_key=_kept_key(row),
            content_type="application/json",
            body=body,
        )
    except ObjectStorageError:
        # Only costs the next turn a second rendering.
        logger.warning(
            "chat.file_render_keep_failed",
            extra={"fields": {"file_id": str(row["id"])}},
        )


def _kept_key(row: RowMapping) -> str:
    return kept_key(row["object_key"])


def kept_key(object_key: str) -> str:
    """Where the model's view of a document or workbook is kept."""
    return f"{object_key}.model-v{RENDER_VERSION}.json"


def _weight(parts: list[Part]) -> tuple[int, int]:
    """Bytes and pictures that `parts` send to the model."""
    size = pictures = 0
    for part in parts:
        if part["type"] == "text":
            size += len(part["text"].encode())
        else:
            size += len(part["source"]["value"]) * 3 // 4
            pictures += part["type"] == "image"
    return size, pictures


def _has_parts(message: dict[str, Any]) -> bool:
    return message.get("role") == "user" and isinstance(message.get("content"), list)


def _stored(part: Any) -> bool:
    source = part.get("source") if isinstance(part, dict) else None
    return (
        isinstance(source, dict)
        and str(source.get("value", "")).startswith(STORED_FILE_SCHEME)
        and bool(part.get("id"))
    )


def _text(text: str) -> Part:
    return {"type": "text", "text": text}


def _text_file(name: str, text: str) -> Part:
    if len(text) <= MAX_TEXT_CHARS:
        return _text(f"Tệp đính kèm {name}:\n\n{text}")
    return _text(
        f"Tệp đính kèm {name}:\n\n{text[:MAX_TEXT_CHARS]}"
        "\n\n[Phần sau bị cắt: vượt giới hạn ký tự]"
    )


def _picture(content: bytes, mime_type: str, name: str) -> Part:
    return {
        "type": "image",
        "source": {
            "type": "data",
            "value": base64.b64encode(content).decode("ascii"),
            "mimeType": mime_type,
        },
        "metadata": {"filename": name},
    }


def _not_sent(name: str) -> Part:
    return _text(
        f"[Tệp đính kèm {name} không gửi kèm lượt này: vượt giới hạn dung lượng"
        " hoặc số ảnh mỗi lượt]"
    )
