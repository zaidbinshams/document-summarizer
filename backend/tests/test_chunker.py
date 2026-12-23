from services.chunker import CHUNK_SIZE, split_pages, split_text
from services.pages import Page


def numbered_words(count):
    return [f"word{number}" for number in range(count)]


def test_short_page_is_one_chunk():
    assert split_text("A short page.") == ["A short page."]


def test_long_text_is_split_without_losing_or_cutting_words():
    words = numbered_words(1000)
    pieces = split_text(" ".join(words))

    assert len(pieces) > 1
    assert all(len(piece) <= CHUNK_SIZE for piece in pieces)

    found = [word for piece in pieces for word in piece.split()]
    assert set(found) == set(words)


def test_neighbouring_chunks_overlap():
    pieces = split_text(" ".join(numbered_words(1000)))

    for first, second in zip(pieces, pieces[1:]):
        shared = set(first.split()) & set(second.split())
        assert len(" ".join(shared)) > 100


def test_text_without_spaces_is_still_split_completely():
    text = "".join(chr(0x4E00 + number) for number in range(3000))
    pieces = split_text(text)

    assert all(len(piece) <= CHUNK_SIZE for piece in pieces)
    assert set("".join(pieces)) == set(text)


def test_chunks_remember_their_page_and_blank_pages_give_none():
    long_text = " ".join(numbered_words(300))
    chunks = split_pages([Page(1, "One"), Page(2, ""), Page(3, long_text)])

    assert [chunk.page_number for chunk in chunks][:2] == [1, 3]
    assert {chunk.page_number for chunk in chunks} == {1, 3}
