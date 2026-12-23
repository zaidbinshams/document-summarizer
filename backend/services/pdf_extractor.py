import pymupdf

from services.limits import (
    MAX_OCR_PIXELS,
    MAX_PAGES,
    MAX_SCANNED_PAGES,
    MAX_SCAN_PIXELS,
    LimitExceeded,
)
from services.ocr import read_png, reading_lock
from services.pages import Page


def extract_pdf_pages(file_bytes: bytes) -> list[Page]:
    """Return every page in order.

    A page with no text is kept, with an empty text, so the numbers of the
    pages after it stay correct.
    """
    with reading_lock:
        with pymupdf.open(stream=file_bytes, filetype="pdf") as document:
            if len(document) > MAX_PAGES:
                raise LimitExceeded(
                    f"This PDF has {len(document)} pages. "
                    f"The limit is {MAX_PAGES}."
                )

            texts = [page.get_text("text").strip() for page in document]

            # A page without text is a scan, unless nothing is drawn on it.
            scanned = [
                index
                for index, text in enumerate(texts)
                if not text and document[index].get_bboxlog()
            ]

            # Checked before the first OCR, so nobody waits for nothing.
            if len(scanned) > MAX_SCANNED_PAGES:
                raise LimitExceeded(
                    f"This PDF has {len(scanned)} scanned pages. "
                    f"The limit is {MAX_SCANNED_PAGES}."
                )

            for index in scanned:
                if largest_picture(document[index]) > MAX_SCAN_PIXELS:
                    raise LimitExceeded(
                        f"The scan on page {index + 1} is too large. The limit "
                        f"is {MAX_SCAN_PIXELS // 1_000_000} megapixels."
                    )

            for index in scanned:
                texts[index] = ocr_page(document[index])

            return [
                Page(number=number, text=text)
                for number, text in enumerate(texts, start=1)
            ]


def largest_picture(page: pymupdf.Page) -> int:
    """Return the number of pixels of the largest picture on the page."""
    # Each entry holds the width and height at positions 2 and 3.
    return max((image[2] * image[3] for image in page.get_images()), default=0)


def ocr_page(page: pymupdf.Page) -> str:
    # Draw the page at twice its normal size, so small letters are readable.
    # Very large pages, such as posters, are drawn smaller to save memory.
    area = page.rect.width * page.rect.height
    zoom = min(2, (MAX_OCR_PIXELS / area) ** 0.5)
    png = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom)).tobytes("png")

    # PyMuPDF keeps opened pictures for later. Free that memory for Tesseract.
    pymupdf.TOOLS.store_shrink(100)

    return read_png(png)
