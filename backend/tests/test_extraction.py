import pytest

from services import pdf_extractor
from services.ocr import extract_image_pages
from services.pages import Page, join_pages
from services.pdf_extractor import extract_pdf_pages
from tests.conftest import make_image, make_pdf


def test_normal_pdf_keeps_page_numbers_and_skips_ocr(monkeypatch):
    def refuse(page):
        raise AssertionError("OCR is not needed for a page with text")

    monkeypatch.setattr(pdf_extractor, "ocr_page", refuse)

    pages = extract_pdf_pages(
        make_pdf(("text", "First page"), ("text", "Second page"))
    )

    assert pages == [Page(1, "First page"), Page(2, "Second page")]


def test_scanned_pdf_is_read_with_ocr():
    pages = extract_pdf_pages(
        make_pdf(("scan", "Invoice number"), ("scan", "Total amount"))
    )

    assert [page.number for page in pages] == [1, 2]
    assert "Invoice number" in pages[0].text
    assert "Total amount" in pages[1].text


def test_mixed_pdf_reads_both_kinds_of_page():
    pages = extract_pdf_pages(
        make_pdf(
            ("text", "Typed page"),
            ("scan", "Scanned page"),
            ("text", "Another typed page"),
        )
    )

    assert [page.number for page in pages] == [1, 2, 3]
    assert pages[0].text == "Typed page"
    assert "Scanned page" in pages[1].text
    assert pages[2].text == "Another typed page"


def test_blank_page_does_not_shift_later_page_numbers():
    pages = extract_pdf_pages(
        make_pdf(("text", "Start"), ("blank", ""), ("text", "End"))
    )

    assert pages == [Page(1, "Start"), Page(2, ""), Page(3, "End")]


def test_empty_pdf_has_no_text():
    pages = extract_pdf_pages(make_pdf(("blank", "")))

    assert pages == [Page(1, "")]
    assert join_pages(pages) == ""


def test_image_counts_as_page_one():
    pages = extract_image_pages(make_image("Hello image"))

    assert len(pages) == 1
    assert pages[0].number == 1
    assert "Hello image" in pages[0].text


def test_broken_pdf_raises_an_error():
    with pytest.raises(Exception):
        extract_pdf_pages(b"this is not a PDF")
