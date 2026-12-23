from types import SimpleNamespace

from fastapi.testclient import TestClient

from main import app
from services import summarizer
from tests.conftest import make_image, make_pdf


api = TestClient(app)


def upload(file_bytes, name="sample.pdf", content_type="application/pdf"):
    return api.post(
        "/api/extract", files={"file": (name, file_bytes, content_type)}
    )


def test_extract_returns_joined_text_and_pages():
    response = upload(make_pdf(("text", "One"), ("blank", ""), ("text", "Three")))

    assert response.status_code == 200
    assert response.json() == {
        "filename": "sample.pdf",
        "text": "One\n\nThree",
        "characters": 10,
        "pages": [
            {"number": 1, "text": "One"},
            {"number": 2, "text": ""},
            {"number": 3, "text": "Three"},
        ],
    }


def test_extract_reads_an_image_as_page_one():
    response = upload(make_image("Hello image"), "photo.png", "image/png")

    assert response.status_code == 200
    assert [page["number"] for page in response.json()["pages"]] == [1]


def test_extract_explains_when_a_document_has_no_text():
    response = upload(make_pdf(("blank", "")))

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "Could not extract any text from the document."
    )


def test_extracted_text_can_be_summarized(monkeypatch):
    prompts = []

    def fake_gemini(*, model, contents, config):
        prompts.append(contents)
        return SimpleNamespace(
            text='{"summary": "Short.", "key_points": ["A", "B"]}'
        )

    monkeypatch.setattr(
        summarizer.client.models, "generate_content", fake_gemini
    )

    text = upload(make_pdf(("text", "One"), ("text", "Two"))).json()["text"]
    response = api.post("/api/summarize", json={"text": text, "length": "short"})

    assert response.status_code == 200
    assert response.json() == {"summary": "Short.", "key_points": ["A", "B"]}
    assert "One\n\nTwo" in prompts[0]
