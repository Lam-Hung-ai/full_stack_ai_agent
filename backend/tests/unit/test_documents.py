"""Word to PDF through Gotenberg (QD-39)."""

import httpx
import pytest

from app.infrastructure import documents


@pytest.fixture
def gotenberg(monkeypatch):
    from app.config.settings import get_settings

    monkeypatch.setattr(get_settings(), "gotenberg_url", "http://gotenberg:3000")


async def test_the_pdf_comes_back(gotenberg):
    def reply(request: httpx.Request) -> httpx.Response:
        assert request.url.path == documents.CONVERT_PATH
        # The user's file name never leaves.
        assert b'filename="document.docx"' in request.content
        return httpx.Response(200, content=b"%PDF-1.7 ...")

    pdf = await documents.to_pdf(b"docx", transport=httpx.MockTransport(reply))
    assert pdf.startswith(b"%PDF-")


async def test_a_failure_is_conversion_unavailable(gotenberg):
    def reply(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, content=b"busy")

    with pytest.raises(documents.ConversionUnavailable):
        await documents.to_pdf(b"docx", transport=httpx.MockTransport(reply))


async def test_without_gotenberg_nothing_is_called(monkeypatch):
    from app.config.settings import get_settings

    monkeypatch.setattr(get_settings(), "gotenberg_url", None)
    with pytest.raises(documents.ConversionUnavailable):
        await documents.to_pdf(b"docx")
