from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import pytest

from services import gemini
from services.document_store import Document
from services.embedder import BATCH_SIZE, embed_chunks
from services.pages import Page
from services.search import find_passages


def make_document():
    return Document(
        [
            Page(1, "Our office is open from Monday to Friday."),
            Page(2, "A refund is possible within thirty days of purchase."),
            Page(3, "Contact support by email for technical problems."),
        ],
        expires_at=0,
    )


def test_best_passage_comes_first_with_its_page(fake_embeddings):
    passages = find_passages(make_document(), "Is a refund possible?")

    assert passages[0].page_number == 2
    assert "thirty days" in passages[0].text
    assert len(passages) == 3


def test_count_limits_the_number_of_passages(fake_embeddings):
    assert len(find_passages(make_document(), "refund", count=1)) == 1


def test_document_is_embedded_only_once(fake_embeddings):
    document = make_document()
    questions = ["refund", "office", "email", "support"]

    with ThreadPoolExecutor() as pool:
        list(pool.map(lambda q: find_passages(document, q), questions))

    calls_for_chunks = [
        prompts for prompts in fake_embeddings if prompts[0].startswith("title:")
    ]
    assert len(calls_for_chunks) == 1
    assert len(fake_embeddings) == 1 + len(questions)


def test_a_failed_embedding_can_be_tried_again(fake_embeddings, monkeypatch):
    document = make_document()

    with monkeypatch.context() as patch:
        def fail(**kwargs):
            raise RuntimeError("Gemini is unavailable")

        patch.setattr(gemini.client.models, "embed_content", fail)

        with pytest.raises(RuntimeError):
            find_passages(document, "refund")

    assert find_passages(document, "refund")[0].page_number == 2


def test_many_chunks_are_sent_in_batches_and_keep_their_order(fake_embeddings):
    texts = [f"unique{number}" for number in range(BATCH_SIZE * 2 + 1)]
    vectors = embed_chunks(texts)

    assert [len(prompts) for prompts in fake_embeddings] == [BATCH_SIZE] * 2 + [1]
    assert (vectors[-1] == embed_chunks(texts[-1:])[0]).all()


def test_one_mixed_embedding_for_several_texts_is_refused(monkeypatch):
    def mix(**kwargs):
        return SimpleNamespace(embeddings=[SimpleNamespace(values=[0.0] * 768)])

    monkeypatch.setattr(gemini.client.models, "embed_content", mix)

    with pytest.raises(RuntimeError, match="unexpected"):
        embed_chunks(["one", "two"])
