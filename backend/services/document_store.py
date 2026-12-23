from collections.abc import Callable
import secrets
from threading import Lock
import time

from services.pages import Page


# Counted from the upload, whether or not the document is being used.
LIFETIME_SECONDS = 30 * 60

# Render's free tier has 512 MB of memory. The app alone needs about 150 MB, and
# OCR needs room too. Ten documents of the largest size add only about 25 MB.
MAX_DOCUMENTS = 10

# Roughly 70 full pages. This gives about 250 chunks, so embedding one document
# takes at most about 25 calls to Gemini.
MAX_CHARACTERS = 200_000


class DocumentNotFound(Exception):
    """The document expired, was replaced, or was lost in a restart."""

    def __init__(self):
        super().__init__(
            "This document is no longer available. Please upload it again."
        )


class Document:
    def __init__(self, pages: list[Page], expires_at: float):
        self.pages = pages
        self.expires_at = expires_at
        self.lock = Lock()
        self.index = None  # Built by services/search.py on the first question.


class DocumentStore:
    """Keeps a few documents in memory, for a short time."""

    def __init__(self, clock: Callable[[], float] = time.monotonic):
        self.clock = clock
        self.documents: dict[str, Document] = {}
        self.lock = Lock()

    def add(self, pages: list[Page]) -> str | None:
        """Store the pages and return their ID, or None if they are too long."""
        if sum(len(page.text) for page in pages) > MAX_CHARACTERS:
            return None

        # 32 random bytes: nobody can guess the ID of another user's document.
        document_id = secrets.token_urlsafe(32)
        document = Document(pages, self.clock() + LIFETIME_SECONDS)

        self.remove_expired()

        with self.lock:
            # A dict keeps its insertion order, so the first key is the oldest.
            while len(self.documents) >= MAX_DOCUMENTS:
                del self.documents[next(iter(self.documents))]

            self.documents[document_id] = document

        return document_id

    def get(self, document_id: str) -> Document:
        self.remove_expired()

        with self.lock:
            document = self.documents.get(document_id)

        if document is None:
            raise DocumentNotFound()

        return document

    def remove_expired(self) -> None:
        now = self.clock()

        with self.lock:
            self.documents = {
                document_id: document
                for document_id, document in self.documents.items()
                if document.expires_at > now
            }
