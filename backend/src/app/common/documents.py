"""Word to PDF through Gotenberg (LibreOffice over HTTP, QD-39).

LibreOffice is not installed in the backend image: Gotenberg queues the work,
times it out and restarts LibreOffice itself. Called over the internal
network only.
"""

import logging
import time

import httpx

from app.config.settings import get_settings

logger = logging.getLogger(__name__)

#: Gotenberg stops a conversion after `--api-timeout` (30s by default).
TIMEOUT = httpx.Timeout(35.0, connect=5.0)
CONVERT_PATH = "/forms/libreoffice/convert"
DOCX_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


class ConversionUnavailable(Exception):
    """No Gotenberg configured, or it failed: the caller decides what to say."""


async def to_pdf(
    docx: bytes, *, transport: httpx.AsyncBaseTransport | None = None
) -> bytes:
    """The PDF of a Word file. The file name is not sent: it may hold personal
    data and Gotenberg only needs the extension."""
    base = get_settings().gotenberg_url
    if not base:
        raise ConversionUnavailable("GOTENBERG_URL is not set")
    started = time.monotonic()
    try:
        async with httpx.AsyncClient(
            base_url=base, timeout=TIMEOUT, transport=transport
        ) as client:
            response = await client.post(
                CONVERT_PATH, files={"files": ("document.docx", docx, DOCX_TYPE)}
            )
    except httpx.HTTPError as error:
        logger.warning(
            "document.conversion_failed",
            extra={"fields": {"reason": type(error).__name__}},
        )
        raise ConversionUnavailable(type(error).__name__) from error
    pdf = response.content
    if response.status_code != 200 or not pdf.startswith(b"%PDF-"):
        logger.warning(
            "document.conversion_failed",
            extra={"fields": {"status": response.status_code}},
        )
        raise ConversionUnavailable(f"HTTP {response.status_code}")
    logger.info(
        "document.converted",
        extra={
            "fields": {
                "bytes": len(pdf),
                "duration_ms": round((time.monotonic() - started) * 1000, 1),
            }
        },
    )
    return pdf
