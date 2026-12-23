from dataclasses import dataclass

from services.pages import Page


# About 150 to 200 English words: enough to hold a full idea, but short enough
# to be about one topic.
CHUNK_SIZE = 1000

# Neighbouring chunks share this many characters, so a sentence at a cut is
# still complete in one of them.
CHUNK_OVERLAP = 200


@dataclass(frozen=True)
class Chunk:
    page_number: int
    text: str


def split_pages(pages: list[Page]) -> list[Chunk]:
    """Split each page on its own, so every chunk belongs to exactly one page."""
    return [
        Chunk(page_number=page.number, text=text)
        for page in pages
        for text in split_text(page.text)
    ]


def split_text(text: str) -> list[str]:
    pieces = []
    start = 0

    while start < len(text):
        end = start + CHUNK_SIZE

        if end < len(text):
            end = last_space(text, start + CHUNK_SIZE // 2, end)

        piece = text[start:end].strip()

        if piece:
            pieces.append(piece)

        if end >= len(text):
            break

        # Step back for the overlap, then forward to the start of a word.
        start = next_space(text, end - CHUNK_OVERLAP, end)

    return pieces


def last_space(text: str, start: int, end: int) -> int:
    """Find the last space in the range, or return its end if there is none."""
    for position in range(end, start, -1):
        if text[position].isspace():
            return position

    return end


def next_space(text: str, start: int, end: int) -> int:
    """Find the first space in the range, or return its start if there is none."""
    for position in range(start, end):
        if text[position].isspace():
            return position

    return start
