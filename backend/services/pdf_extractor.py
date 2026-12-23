from io import BytesIO
from threading import Lock

from PIL import Image
import pymupdf
import pytesseract

from services.pages import Page


# PyMuPDF must not be used by several threads at once. Reading one PDF at a
# time also keeps memory use low, because OCR turns pages into large images.
pdf_lock = Lock()


def extract_pdf_pages(file_bytes: bytes) -> list[Page]:
    """Return every page in order.

    A page with no text is kept, with an empty text, so the numbers of the
    pages after it stay correct.
    """
    with pdf_lock:
        with pymupdf.open(stream=file_bytes, filetype="pdf") as document:
            return [
                Page(number=number, text=read_page(page))
                for number, page in enumerate(document, start=1)
            ]


def read_page(page: pymupdf.Page) -> str:
    """Use the page's own text, or OCR if it has none (a scanned page)."""
    text = page.get_text("text").strip()

    if text:
        return text

    return ocr_page(page)


def ocr_page(page: pymupdf.Page) -> str:
    # Draw the page at twice its normal size, so small letters are readable.
    pixmap = page.get_pixmap(matrix=pymupdf.Matrix(2, 2))
    image = Image.open(BytesIO(pixmap.tobytes("png")))

    return pytesseract.image_to_string(image).strip()
