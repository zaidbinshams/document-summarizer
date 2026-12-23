from dataclasses import dataclass


@dataclass(frozen=True)
class Page:
    """The text of one page. Numbers start at 1, as a reader would count."""

    number: int
    text: str


def join_pages(pages: list[Page]) -> str:
    """Join the pages into one text, leaving out pages with no text."""
    return "\n\n".join(page.text for page in pages if page.text)
