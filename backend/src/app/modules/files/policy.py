"""Which files a chat accepts and how the model sees each (QD-27, QD-39)."""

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
#: Files on one question.
MAX_ATTACHMENTS_PER_TURN = 10
#: Characters of a text file, or of all sheets of a workbook, given to the
#: model; the rest is cut and the model is told so.
MAX_TEXT_CHARS = 200_000
#: Pages of a PDF or Word file the model sees, from the first.
MAX_DOCUMENT_PAGES = 20
#: Bytes of files given to the model in one turn, newest first; older files
#: beyond it are named but not sent again (RR-17). A document counts the
#: pictures of its pages, a workbook its CSV.
MAX_TURN_FILE_BYTES = 20 * 1024 * 1024
#: Pictures (images and document pages) in one turn, under the same rule.
MAX_TURN_IMAGES = 50

#: image: the model sees the picture; document: the model sees a picture of
#: each page (Word is made a PDF first); spreadsheet: the model reads each
#: sheet as CSV; text: the model reads the file's text inline.
type FileKind = Literal["image", "document", "spreadsheet", "text"]


@dataclass(frozen=True)
class ChatFileType:
    type: FileType
    kind: FileKind


CHAT_FILE_TYPES: dict[str, ChatFileType] = {
    item.type.mime: item
    for item in (
        ChatFileType(PNG, "image"),
        ChatFileType(JPEG, "image"),
        ChatFileType(GIF, "image"),
        ChatFileType(WEBP, "image"),
        ChatFileType(PDF, "document"),
        ChatFileType(DOCX, "document"),
        ChatFileType(XLSX, "spreadsheet"),
        ChatFileType(PLAIN_TEXT, "text"),
        ChatFileType(MARKDOWN, "text"),
        ChatFileType(CSV, "text"),
        ChatFileType(JSON, "text"),
    )
}

#: Scheme of the placeholder source a stored turn keeps for a file: the
#: bytes are fetched again for each turn, presigned URLs are never stored.
STORED_FILE_SCHEME = "stored-file:"


def upload_key(*, workspace_id: UUID, user_id: UUID, file_id: UUID) -> str:
    """Where the browser puts the bytes before `complete` checks them."""
    return f"private/temp/uploads/workspaces/{workspace_id}/users/{user_id}/{file_id}"


def file_key(*, workspace_id: UUID, file_id: UUID) -> str:
    """Final key: the workspace in the key scopes a file not yet attached."""
    return f"private/workspaces/{workspace_id}/files/{file_id}"
