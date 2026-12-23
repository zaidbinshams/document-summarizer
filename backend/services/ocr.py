from io import BytesIO
import subprocess

from PIL import Image

from services.pages import Page


def read_png(png_bytes: bytes) -> str:
    """Read the text in a picture with Tesseract.

    The picture goes in and the text comes out through memory ("stdin" and
    "stdout"), so nothing from the document is written to disk.
    """
    result = subprocess.run(
        ["tesseract", "stdin", "stdout"],
        input=png_bytes,
        capture_output=True,
        check=True,
    )

    return result.stdout.decode("utf-8").strip()


def extract_image_pages(file_bytes: bytes) -> list[Page]:
    """Read an image with OCR. An image counts as page 1."""
    image = Image.open(BytesIO(file_bytes))

    if image.mode not in ("RGB", "L"):
        image = image.convert("RGB")

    png = BytesIO()
    image.save(png, format="PNG")

    return [Page(number=1, text=read_png(png.getvalue()))]
