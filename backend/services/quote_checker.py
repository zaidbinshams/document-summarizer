import re


# A shorter quote, such as "the", would be found almost anywhere.
MIN_QUOTE_LENGTH = 8

# We ask for short quotes. A very long one would also be slow to check.
MAX_QUOTE_LENGTH = 500

# PDFs often use special characters where a model writes plain ones.
PLAIN_CHARACTERS = str.maketrans(
    {
        "\u00ad": "",  # Soft hyphen: an invisible "may be split here" mark.
        "\u2010": "-", "\u2011": "-", "\u2012": "-",
        "\u2013": "-", "\u2014": "-", "\u2212": "-",
        "\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"',
        "\ufb00": "ff", "\ufb01": "fi", "\ufb02": "fl",
        "\ufb03": "ffi", "\ufb04": "ffl",
    }
)

LETTER = r"[^\W\d_]"
HYPHEN_BETWEEN_LETTERS = re.compile(rf"(?<={LETTER})\s*-\s*(?={LETTER})")


def quote_is_on_page(quote: str, page_text: str) -> bool:
    """Check that the quote really appears on the page.

    Spacing, line breaks and hyphens inside words may differ. The words and
    numbers themselves must be the same, including capital letters.
    """
    quote = quote.translate(PLAIN_CHARACTERS)
    quote = HYPHEN_BETWEEN_LETTERS.sub("", quote)
    quote = "".join(quote.split())

    if not MIN_QUOTE_LENGTH <= len(quote) <= MAX_QUOTE_LENGTH:
        return False

    page_text = page_text.translate(PLAIN_CHARACTERS)

    return re.search(build_pattern(quote), page_text) is not None


def build_pattern(quote: str) -> str:
    """Build a search pattern that allows spaces between any two characters,
    and also a hyphen between two letters.
    """
    pattern = re.escape(quote[0])

    for previous, current in zip(quote, quote[1:]):
        if previous.isalpha() and current.isalpha():
            pattern += r"\s*(?:-\s*)?"
        else:
            pattern += r"\s*"

        pattern += re.escape(current)

    return start_rule(quote[0]) + pattern + end_rule(quote[-1])


# Without these two rules, the quote "5 days after delivery" would be found
# inside "15 days after delivery", which means something else.


def start_rule(first: str) -> str:
    if first.isdigit():
        # Not inside a longer number (15, 1.5), and not after a minus sign.
        return r"(?<!\w)(?<!\d[.,])(?<![\s(]-)"

    return r"(?<!\w)" if is_part_of_word(first) else ""


def end_rule(last: str) -> str:
    if last.isdigit():
        return r"(?!\w)(?![.,]\d)"

    return r"(?!\w)" if is_part_of_word(last) else ""


def is_part_of_word(character: str) -> bool:
    # Languages such as Thai, Chinese and Japanese (from U+0E00 on) don't put
    # spaces between words, so a quote may start or end next to a letter.
    return character.isalnum() and ord(character) < 0x0E00
