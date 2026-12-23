from io import BytesIO
import shutil

from PIL import Image
import pytesseract

from services.pages import Page


tesseract_path = shutil.which("tesseract")

if tesseract_path:
    pytesseract.pytesseract.tesseract_cmd = tesseract_path


def extract_image_pages(file_bytes: bytes) -> list[Page]:
    """Read an image with OCR. An image counts as page 1."""
    image = Image.open(BytesIO(file_bytes))

    image.load()

    if image.mode not in ("RGB", "L"):
        image = image.convert("RGB")

    text = pytesseract.image_to_string(image)

    return [Page(number=1, text=text.strip())]