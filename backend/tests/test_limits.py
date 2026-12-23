from io import BytesIO

from fastapi.testclient import TestClient
from PIL import Image
import pytest

import main
from services import ocr, pdf_extractor
from services.limits import (
    MAX_IMAGE_PIXELS,
    MAX_OCR_PIXELS,
    MAX_PAGES,
    MAX_QUESTION_CHARACTERS,
    MAX_REQUESTS,
    MAX_SCANNED_PAGES,
    MAX_SUMMARY_CHARACTERS,
)
from services.pages import Page
from services.rate_limiter import RateLimiter
from tests.conftest import make_pdf


api = TestClient(main.app)


def upload(file_bytes, content_type="application/pdf"):
    return api.post(
        "/api/extract", files={"file": ("sample", file_bytes, content_type)}
    )


def blank_image(width, height):
    buffer = BytesIO()
    Image.new("L", (width, height), "white").save(buffer, format="PNG")
    return buffer.getvalue()


@pytest.fixture
def ocr_calls(monkeypatch):
    """Replace OCR with a fake, and return the pictures it was given."""
    pictures = []

    def read_png(png_bytes):
        pictures.append(Image.open(BytesIO(png_bytes)).size)
        return "Text from OCR"

    monkeypatch.setattr(ocr, "read_png", read_png)
    monkeypatch.setattr(pdf_extractor, "read_png", read_png)

    return pictures


def test_pdf_with_too_many_pages_is_refused():
    response = upload(make_pdf(*[("text", "Hello")] * (MAX_PAGES + 1)))

    assert response.status_code == 400
    assert response.json()["detail"] == "This PDF has 101 pages. The limit is 100."


def test_too_many_scanned_pages_are_refused_before_any_ocr(ocr_calls, monkeypatch):
    monkeypatch.setattr(pdf_extractor, "MAX_SCANNED_PAGES", 1)
    response = upload(make_pdf(("scan", "One"), ("text", "Two"), ("scan", "Three")))

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "This PDF has 2 scanned pages. The limit is 1."
    )
    assert ocr_calls == []


def test_blank_pages_do_not_count_as_scanned(ocr_calls):
    pages = [("text", "Hello")] + [("blank", "")] * (MAX_SCANNED_PAGES + 1)

    assert upload(make_pdf(*pages)).status_code == 200
    assert ocr_calls == []


def test_huge_image_is_refused(ocr_calls):
    side = int(MAX_IMAGE_PIXELS**0.5) + 1
    response = upload(blank_image(side, side), "image/png")

    assert response.status_code == 400
    assert "too large" in response.json()["detail"]
    assert ocr_calls == []


def test_huge_picture_inside_a_pdf_is_refused(ocr_calls, monkeypatch):
    # The picture in a scanned test page has 1200 x 400 pixels.
    monkeypatch.setattr(pdf_extractor, "MAX_SCAN_PIXELS", 1200 * 400 - 1)
    response = upload(make_pdf(("text", "One"), ("scan", "Two")))

    assert response.status_code == 400
    assert "scan on page 2 is too large" in response.json()["detail"]
    assert ocr_calls == []


def test_large_image_is_made_smaller_before_ocr(ocr_calls):
    assert upload(blank_image(4000, 3000), "image/png").status_code == 200

    width, height = ocr_calls[0]
    assert MAX_OCR_PIXELS * 0.95 < width * height <= MAX_OCR_PIXELS * 1.01
    assert width / height == pytest.approx(4 / 3, abs=0.01)


def test_too_much_text_is_refused(monkeypatch):
    long_text = "x" * (MAX_SUMMARY_CHARACTERS + 1)
    monkeypatch.setattr(main, "extract_pdf_pages", lambda _: [Page(1, long_text)])

    for response in (
        upload(b"pdf"),
        api.post("/api/summarize", json={"text": long_text}),
    ):
        assert response.status_code == 400
        assert "too much text" in response.json()["detail"]


def test_too_long_question_is_refused():
    response = api.post(
        "/api/ask",
        json={"document_id": "x", "question": "x" * (MAX_QUESTION_CHARACTERS + 1)},
    )

    assert response.status_code == 400
    assert "at most 500 characters" in response.json()["detail"]


def test_each_visitor_has_their_own_request_limit():
    def ask(visitor):
        return api.post(
            "/api/ask",
            json={"document_id": "x", "question": ""},
            headers={
                "CF-Connecting-IP": visitor,
                # Faking this other header must not help.
                "X-Forwarded-For": str(len(main.rate_limiter.requests)),
                "Origin": "http://localhost:5173",
            },
        )

    for _ in range(MAX_REQUESTS):
        assert ask("203.0.113.1").status_code == 400

    refused = ask("203.0.113.1")
    assert refused.status_code == 429
    assert "Too many requests" in refused.json()["detail"]
    assert "access-control-allow-origin" in refused.headers

    assert ask("203.0.113.2").status_code == 400
    assert api.get("/health").status_code == 200


def test_requests_are_allowed_again_later_and_old_ones_forgotten():
    now = [0.0]
    limiter = RateLimiter(limit=2, window_seconds=60, clock=lambda: now[0])

    assert [limiter.allow("a") for _ in range(3)] == [True, True, False]

    now[0] = 60
    assert limiter.allow("b")
    assert list(limiter.requests) == ["b"]
    assert limiter.allow("a")
