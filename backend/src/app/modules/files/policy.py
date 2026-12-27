"""Which files the application stores and how a model can read each (QD-27, QD-39)."""

from dataclasses import dataclass
from typing import Literal
from uuid import UUID

from app.infrastructure.storage.file_types import (
    CSV,
    DOCX,
    GIF,
    JPEG,
    JSON,
    MARKDOWN,
    PDF,
    PLAIN_TEXT,
    PNG,
    WEBP,
    XLSX,
    FileType,
)

MAX_FILE_BYTES = 10 * 1024 * 1024
#: Characters of a text file, or of all sheets of a workbook, given to the
#: model; the rest is cut and the model is told so.
MAX_TEXT_CHARS = 200_000
#: Pages of a PDF or Word file the model sees, from the first.
MAX_DOCUMENT_PAGES = 20

#: image: the model sees the picture; document: the model sees a picture of
#: each page (Word is made a PDF first); spreadsheet: the model reads each
#: sheet as CSV; text: the model reads the file's text inline.
type FileKind = Literal["image", "document", "spreadsheet", "text"]


@dataclass(frozen=True)
class SupportedType:
    type: FileType
    kind: FileKind


SUPPORTED_TYPES: dict[str, SupportedType] = {
    item.type.mime: item
    for item in (
        SupportedType(PNG, "image"),
        SupportedType(JPEG, "image"),
        SupportedType(GIF, "image"),
        SupportedType(WEBP, "image"),
        SupportedType(PDF, "document"),
        SupportedType(DOCX, "document"),
        SupportedType(XLSX, "spreadsheet"),
        SupportedType(PLAIN_TEXT, "text"),
        SupportedType(MARKDOWN, "text"),
        SupportedType(CSV, "text"),
        SupportedType(JSON, "text"),
    )
}


def upload_key(*, workspace_id: UUID, user_id: UUID, file_id: UUID) -> str:
    """Where the browser puts the bytes before `complete` checks them."""
    return f"private/temp/uploads/workspaces/{workspace_id}/users/{user_id}/{file_id}"


def file_key(*, workspace_id: UUID, file_id: UUID) -> str:
    """Final key: the workspace in the key scopes a file not yet attached."""
    return f"private/workspaces/{workspace_id}/files/{file_id}"
