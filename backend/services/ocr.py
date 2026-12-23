from io import BytesIO
import os
import subprocess
from threading import Lock

from PIL import Image

from services.limits import MAX_IMAGE_PIXELS, MAX_OCR_PIXELS, LimitExceeded
from services.pages import Page


# Only one document is read at a time. PyMuPDF must not be used by several
# threads at once, and OCR needs a lot of memory.
reading_lock = Lock()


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
        # By default Tesseract starts several threads. On a server with a tenth
        # of a processor they hold each other up, and it gets far slower.
        env={**os.environ, "OMP_THREAD_LIMIT": "1"},
    )

    return result.stdout.decode("utf-8").strip()


def extract_image_pages(file_bytes: bytes) -> list[Page]:
    """Read an image with OCR. An image counts as page 1."""
    # Opening reads only the size. The picture itself is loaded further below.
    image = Image.open(BytesIO(file_bytes))
    pixels = image.width * image.height

    if pixels > MAX_IMAGE_PIXELS:
        raise LimitExceeded(
            f"This image is too large. The limit is "
            f"{MAX_IMAGE_PIXELS // 1_000_000} megapixels."
        )

    with reading_lock:
        if image.mode not in ("RGB", "L"):
            image = image.convert("RGB")

        if pixels > MAX_OCR_PIXELS:
            scale = (MAX_OCR_PIXELS / pixels) ** 0.5
            image.thumbnail((image.width * scale, image.height * scale))

        png = BytesIO()
        image.save(png, format="PNG")

        return [Page(number=1, text=read_png(png.getvalue()))]
