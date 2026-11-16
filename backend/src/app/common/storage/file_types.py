"""Recognize a file by its first bytes (AGENTS §17.6), after hr-ai.

A technical primitive: it only knows what a format looks like. Which formats
a use case accepts is that module's policy. Neither the file name nor the
browser's content type is trusted; the leading bytes are.
"""

import io
import zipfile
from collections.abc import Callable
from dataclasses import dataclass

#: Bytes read from the start of an object to recognize it.
SNIFF_BYTES = 4096
#: PDF readers look for "%PDF-" anywhere in the first 1024 bytes.
PDF_HEADER_WINDOW = 1024


@dataclass(frozen=True)
class FileType:
    mime: str
    extensions: tuple[str, ...]
    sniff: Callable[[bytes], bool]
    #: A check of the whole file, for formats the first bytes cannot tell
    #: apart (Word and Excel are both zip archives).
    inspect: Callable[[bytes], bool] | None = None

    def fits(self, prefix: bytes) -> bool:
        return self.sniff(prefix)

    def matches(self, content: bytes) -> bool:
        """The whole file is of this type: its first bytes, then `inspect`."""
        return self.fits(content[:SNIFF_BYTES]) and (
            self.inspect is None or self.inspect(content)
        )


def _starts(signature: bytes) -> Callable[[bytes], bool]:
    return lambda prefix: prefix.startswith(signature)


def looks_like_text(prefix: bytes) -> bool:
    """UTF-8 without NUL bytes; a cut multi-byte character at the end of the
    sample is tolerated."""
    if b"\x00" in prefix:
        return False
    try:
        prefix.decode("utf-8")
    except UnicodeDecodeError as error:
        return error.start >= len(prefix) - 3
    return True


PNG = FileType("image/png", (".png",), _starts(b"\x89PNG\r\n\x1a\n"))
JPEG = FileType("image/jpeg", (".jpg", ".jpeg"), _starts(b"\xff\xd8\xff"))
GIF = FileType("image/gif", (".gif",), lambda p: p[:6] in (b"GIF87a", b"GIF89a"))
WEBP = FileType(
    "image/webp", (".webp",), lambda p: p[:4] == b"RIFF" and p[8:12] == b"WEBP"
)
PDF = FileType(
    "application/pdf", (".pdf",), lambda p: b"%PDF-" in p[:PDF_HEADER_WINDOW]
)
PLAIN_TEXT = FileType("text/plain", (".txt", ".log"), looks_like_text)
MARKDOWN = FileType("text/markdown", (".md", ".markdown"), looks_like_text)
CSV = FileType("text/csv", (".csv",), looks_like_text)
JSON = FileType("application/json", (".json",), looks_like_text)


def _zip(prefix: bytes) -> bool:
    return prefix.startswith(b"PK\x03\x04")


def _office_part(part: str) -> Callable[[bytes], bool]:
    """An Office Open XML file holds its main part at a fixed path."""

    def holds(content: bytes) -> bool:
        try:
            with zipfile.ZipFile(io.BytesIO(content)) as archive:
                return part in archive.namelist()
        except (zipfile.BadZipFile, ValueError):
            return False

    return holds


DOCX = FileType(
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    (".docx",),
    _zip,
    _office_part("word/document.xml"),
)
XLSX = FileType(
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    (".xlsx",),
    _zip,
    _office_part("xl/workbook.xml"),
)


def extension_of(name: str) -> str:
    dot = name.rfind(".")
    return name[dot:].lower() if dot > 0 else ""
