"""Limits that keep the app within Render's free tier (512 MB of memory and a
tenth of a processor) and protect the free Gemini quota."""

MAX_PAGES = 100

# OCR is slow on a tenth of a processor: a page full of text needs up to a
# minute, and other visitors' documents have to wait for it.
MAX_SCANNED_PAGES = 10

# The longest text that can be summarized. Questions have a lower limit, see
# MAX_CHARACTERS in document_store.py.
MAX_SUMMARY_CHARACTERS = 500_000

MAX_QUESTION_CHARACTERS = 500

# A small file can contain a huge picture, and opening it needs about 4 bytes
# of memory per pixel: 100 MB for this limit.
MAX_IMAGE_PIXELS = 25_000_000

# Pictures inside a PDF need less memory. This allows an A4 page scanned at
# 600 dots per inch, which has 35 megapixels.
MAX_SCAN_PIXELS = 40_000_000

# Pictures are made smaller than this before OCR. An A4 page then still has
# about 250 dots per inch, which is enough to read normal text.
MAX_OCR_PIXELS = 6_000_000

# Uploads, summaries and questions together, for each visitor.
MAX_REQUESTS = 30
REQUEST_WINDOW_SECONDS = 10 * 60


class LimitExceeded(Exception):
    """The document is too large. The message is shown to the user."""
