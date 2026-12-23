import tempfile
import time
from types import SimpleNamespace

from fastapi.testclient import TestClient
from google.genai.errors import APIError
import pytest

import main
from main import app
from services import gemini
from services.pages import Page
from tests.conftest import make_image, make_pdf


api = TestClient(app)


def upload(file_bytes, name="sample.pdf", content_type="application/pdf"):
    return api.post(
        "/api/extract", files={"file": (name, file_bytes, content_type)}
    )


def test_extract_returns_joined_text_and_stores_pages():
    response = upload(make_pdf(("text", "One"), ("blank", ""), ("text", "Three")))

    body = response.json()
    document_id = body.pop("document_id")

    assert response.status_code == 200
    assert main.store.get(document_id).pages[2] == Page(3, "Three")
    assert body == {
        "filename": "sample.pdf",
        "text": "One\n\nThree",
        "characters": 10,
    }


def test_extract_reads_an_image_as_page_one():
    response = upload(make_image("Hello image"), "photo.png", "image/png")

    assert response.status_code == 200
    pages = main.store.get(response.json()["document_id"]).pages
    assert [page.number for page in pages] == [1]


def test_extract_explains_when_a_document_has_no_text():
    response = upload(make_pdf(("blank", "")))

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "Could not extract any text from the document."
    )


def test_extracted_text_can_be_summarized(monkeypatch):
    calls = []

    def fake_gemini(*, model, contents, config):
        calls.append((contents, config.system_instruction))
        return SimpleNamespace(
            text='{"summary": "Short.", "key_points": ["A", "B"], '
            '"questions": ["Q1?", "Q2?", "Q3?", "Q4?"]}'
        )

    monkeypatch.setattr(
        gemini.client.models, "generate_content", fake_gemini
    )

    text = upload(make_pdf(("text", "One"), ("text", "Two"))).json()["text"]
    response = api.post("/api/summarize", json={"text": text, "length": "short"})

    assert response.status_code == 200
    assert response.json() == {
        "summary": "Short.",
        "key_points": ["A", "B"],
        "questions": ["Q1?", "Q2?", "Q3?"],
    }

    document, rules = calls[0]
    assert document == "One\n\nTwo"
    assert "around 100 words" in rules


def test_uploads_never_touch_the_disk(monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("Something tried to write a temporary file")

    monkeypatch.setattr(tempfile.SpooledTemporaryFile, "rollover", refuse)
    monkeypatch.setattr(tempfile, "NamedTemporaryFile", refuse)

    # This PDF is over 1 MB, the size at which uploads used to go to disk.
    pdf = make_pdf(("scan", "Large scanned page"))
    assert len(pdf) > 1024 * 1024

    response = upload(pdf)

    assert response.status_code == 200
    assert "Large scanned page" in response.json()["text"]


def test_too_large_upload_is_refused_with_a_message_the_browser_can_read():
    response = api.post(
        "/api/extract",
        content=b"x" * (main.MAX_REQUEST_SIZE + 1),
        headers={"Origin": "http://localhost:5173"},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "File size must be less than 10 MB."
    assert response.headers["access-control-allow-origin"] == (
        "http://localhost:5173"
    )


def test_old_documents_are_deleted_without_any_visitors(monkeypatch):
    now = [0.0]
    monkeypatch.setattr(main, "CLEANUP_SECONDS", 0.01)
    monkeypatch.setattr(main.store, "documents", {})
    monkeypatch.setattr(main.store, "clock", lambda: now[0])
    main.store.add([Page(1, "Secret")])
    now[0] = 31 * 60

    with TestClient(app):
        deadline = time.monotonic() + 2

        while main.store.documents and time.monotonic() < deadline:
            time.sleep(0.01)

    assert main.store.documents == {}


@pytest.mark.parametrize(
    "failure, status, message",
    [
        (APIError(429, {}), 429, "free usage limit"),
        (APIError(503, {}), 502, "AI service is not available"),
        (RuntimeError("invalid reply"), 500, "Unable to summarize"),
    ],
)
def test_summary_errors_say_what_went_wrong(
    monkeypatch, failure, status, message
):
    def fail(**kwargs):
        raise failure

    monkeypatch.setattr(gemini.client.models, "generate_content", fail)
    response = api.post("/api/summarize", json={"text": "Hello"})

    assert response.status_code == status
    assert message in response.json()["detail"]
