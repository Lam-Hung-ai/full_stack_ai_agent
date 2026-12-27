"""What the model reads of PDF, Word and Excel attachments (S16, QD-39)."""

import io
import zipfile

import openpyxl
import pymupdf
import pytest

from tests.api.files.test_files import upload
from tests.support.chat import body, new_conversation, send

DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def make_pdf(pages: int) -> bytes:
    document = pymupdf.open()
    for number in range(1, pages + 1):
        document.new_page().insert_text((72, 72), f"Trang {number}")
    return document.tobytes()


def make_xlsx() -> bytes:
    book = openpyxl.Workbook()
    sheet = book.active
    assert sheet is not None
    sheet.title = "Doanh thu"
    sheet.append(["Quý", "Tiền"])
    sheet.append(["Q3", 120])
    book.create_sheet("Trống")
    buffer = io.BytesIO()
    book.save(buffer)
    return buffer.getvalue()


def make_docx(*, main_part: str = "word/document.xml") -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("[Content_Types].xml", "<Types/>")
        archive.writestr(main_part, "<w:document/>")
    return buffer.getvalue()


async def ask_with(client, user, headers, storage, scripted_model, name, kind, data):
    """Attach one file to a question; return the blocks the model got."""
    model = scripted_model("Đã đọc")
    workspace = user.personal_workspace_id
    uploaded = await upload(client, storage, headers, workspace, name, kind, data)
    assert uploaded.status_code == 201, uploaded.text
    conversation_id = await new_conversation(client, user, headers)
    payload = body("Đọc giúp")
    payload["turn"]["file_ids"] = [uploaded.json()["id"]]
    status, _ = await send(client, conversation_id, headers, payload)
    assert status == 200
    blocks = model.prompts[0][-1].content
    return uploaded.json(), [block for block in blocks if isinstance(block, dict)]


def texts(blocks) -> list[str]:
    return [block["text"] for block in blocks if block.get("type") == "text"]


def pictures(blocks) -> list[dict]:
    return [block for block in blocks if block.get("type") == "image_url"]


async def test_a_pdf_reaches_the_model_as_a_picture_of_each_page(
    client, make_user, login, storage, scripted_model
):
    user = make_user("an@example.com")
    headers = await login(user)
    pdf = make_pdf(3)

    uploaded, blocks = await ask_with(
        client,
        user,
        headers,
        storage,
        scripted_model,
        "báo cáo.pdf",
        "application/pdf",
        pdf,
    )

    assert any("báo cáo.pdf: 3 trang" in text for text in texts(blocks))
    assert len(pictures(blocks)) == 3
    assert pictures(blocks)[0]["image_url"]["url"].startswith("data:image/jpeg;base64,")
    # Kept next to the file for the next turns.
    assert any(key.endswith(".model-v1.json") for key in storage.keys())


async def test_a_long_pdf_sends_its_first_pages_and_says_so(
    client, make_user, login, storage, scripted_model
):
    user = make_user("an@example.com")
    headers = await login(user)

    _, blocks = await ask_with(
        client,
        user,
        headers,
        storage,
        scripted_model,
        "dài.pdf",
        "application/pdf",
        make_pdf(22),
    )

    assert len(pictures(blocks)) == 20
    assert any("22 trang; chỉ có ảnh 20 trang đầu" in text for text in texts(blocks))


async def test_a_kept_rendering_is_reused(
    client, make_user, login, storage, scripted_model, monkeypatch
):
    from app.modules.files import model_input

    user = make_user("an@example.com")
    headers = await login(user)
    uploaded, _ = await ask_with(
        client,
        user,
        headers,
        storage,
        scripted_model,
        "a.pdf",
        "application/pdf",
        make_pdf(1),
    )

    def never(*_args):
        raise AssertionError("rendered again")

    monkeypatch.setattr(model_input, "_pages", never)
    from app.infrastructure.database.session import open_session
    from app.modules.files.repository import FileRepository

    async with open_session() as session:
        (row,) = await FileRepository(session).by_ids([uploaded["id"]])
    parts = await model_input.model_parts(row, storage)
    assert sum(part["type"] == "image" for part in parts) == 1


async def test_a_workbook_reaches_the_model_as_csv_per_sheet(
    client, make_user, login, storage, scripted_model
):
    user = make_user("an@example.com")
    headers = await login(user)

    _, blocks = await ask_with(
        client,
        user,
        headers,
        storage,
        scripted_model,
        "số liệu.xlsx",
        XLSX,
        make_xlsx(),
    )

    found = texts(blocks)
    assert any('sheet "Doanh thu", dạng CSV' in t and "Q3,120" in t for t in found)
    assert any('sheet "Trống": trống.' in t for t in found)
    assert not pictures(blocks)


async def test_a_word_file_goes_through_gotenberg(
    client, make_user, login, storage, scripted_model, monkeypatch
):
    from app.infrastructure import documents

    seen: list[bytes] = []

    async def to_pdf(docx: bytes, **_: object) -> bytes:
        seen.append(docx)
        return make_pdf(2)

    monkeypatch.setattr(documents, "to_pdf", to_pdf)
    user = make_user("an@example.com")
    headers = await login(user)
    docx = make_docx()

    _, blocks = await ask_with(
        client, user, headers, storage, scripted_model, "thư.docx", DOCX, docx
    )

    assert seen == [docx]
    assert len(pictures(blocks)) == 2


async def test_a_word_file_without_gotenberg_is_named_unreadable(
    client, make_user, login, storage, scripted_model, monkeypatch
):
    from app.config.settings import get_settings

    monkeypatch.setattr(get_settings(), "gotenberg_url", None)
    user = make_user("an@example.com")
    headers = await login(user)

    _, blocks = await ask_with(
        client, user, headers, storage, scripted_model, "thư.docx", DOCX, make_docx()
    )

    assert any("thư.docx không đọc được" in text for text in texts(blocks))
    assert not pictures(blocks)


@pytest.mark.parametrize(
    ("name", "kind", "data"),
    [
        ("giả.docx", DOCX, make_docx(main_part="xl/workbook.xml")),
        ("giả.xlsx", XLSX, make_docx()),
        ("giả.docx", DOCX, b"PK\x03\x04 not a zip"),
    ],
)
async def test_an_archive_that_is_not_that_office_file_is_refused(
    client, make_user, login, storage, name, kind, data
):
    user = make_user("an@example.com")
    headers = await login(user)

    response = await upload(
        client, storage, headers, user.personal_workspace_id, name, kind, data
    )

    assert response.status_code == 415
    assert response.json()["error"]["code"] == "file_content_mismatch"
