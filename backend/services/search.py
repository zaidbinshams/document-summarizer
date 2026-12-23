import faiss
import numpy as np

from services.chunker import Chunk, split_pages
from services.document_store import Document
from services.embedder import DIMENSIONS, embed_chunks, embed_question


# How many chunks to give the model when it answers a question.
PASSAGE_COUNT = 5


class ChunkIndex:
    """The chunks of one document, searchable by meaning."""

    def __init__(self, chunks: list[Chunk], vectors: np.ndarray):
        self.chunks = chunks

        # After normalizing, every vector has length 1. The inner product
        # ("IP") of two vectors is then their cosine similarity: closer to 1
        # means closer in meaning. "Flat" compares with every chunk, which is
        # exact, and fast enough for one document.
        faiss.normalize_L2(vectors)
        self.index = faiss.IndexFlatIP(DIMENSIONS)
        self.index.add(vectors)

    def search(self, question_vector: np.ndarray, count: int) -> list[Chunk]:
        """Return the chunks closest to the question, best first."""
        faiss.normalize_L2(question_vector)
        count = min(count, len(self.chunks))
        _, positions = self.index.search(question_vector, count)

        return [self.chunks[position] for position in positions[0]]


def find_passages(
    document: Document, question: str, count: int = PASSAGE_COUNT
) -> list[Chunk]:
    # The index is built when the first question arrives. The lock stops two
    # questions at the same moment from building it twice.
    with document.lock:
        if document.index is None:
            chunks = split_pages(document.pages)
            vectors = embed_chunks([chunk.text for chunk in chunks])
            document.index = ChunkIndex(chunks, vectors)

    return document.index.search(embed_question(question), count)
