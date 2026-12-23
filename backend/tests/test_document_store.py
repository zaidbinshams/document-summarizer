import pytest

from services.document_store import (
    LIFETIME_SECONDS,
    MAX_CHARACTERS,
    MAX_DOCUMENTS,
    DocumentNotFound,
    DocumentStore,
)
from services.pages import Page


class FakeClock:
    now = 0.0

    def __call__(self):
        return self.now


def test_document_can_be_found_by_its_id():
    store = DocumentStore()
    document_id = store.add([Page(1, "Hello")])

    assert store.get(document_id).pages == [Page(1, "Hello")]


def test_ids_are_long_and_never_the_same():
    store = DocumentStore()
    ids = {store.add([Page(1, "Same text")]) for _ in range(50)}

    assert len(ids) == 50
    assert all(len(document_id) >= 43 for document_id in ids)


def test_document_expires_and_is_really_deleted():
    clock = FakeClock()
    store = DocumentStore(clock)
    document_id = store.add([Page(1, "Hello")])

    clock.now = LIFETIME_SECONDS - 1
    assert store.get(document_id)

    clock.now = LIFETIME_SECONDS
    with pytest.raises(DocumentNotFound, match="upload it again"):
        store.get(document_id)

    assert store.documents == {}


def test_unknown_id_asks_for_a_new_upload():
    with pytest.raises(DocumentNotFound, match="upload it again"):
        DocumentStore().get("lost-in-a-restart")


def test_oldest_document_makes_room_for_a_new_one():
    store = DocumentStore()
    ids = [store.add([Page(1, "Hello")]) for _ in range(MAX_DOCUMENTS + 1)]

    assert len(store.documents) == MAX_DOCUMENTS
    assert ids[0] not in store.documents
    assert ids[1] in store.documents
    assert ids[-1] in store.documents


def test_too_long_document_is_not_stored():
    store = DocumentStore()

    assert store.add([Page(1, "x" * (MAX_CHARACTERS + 1))]) is None
    assert store.documents == {}
