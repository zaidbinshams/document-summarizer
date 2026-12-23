from google.genai import types
import numpy as np

from services.gemini import client


MODEL = "gemini-embedding-2"

# How many numbers describe each text. The model can return 3072, but Google
# also recommends 768, which needs a quarter of the memory.
DIMENSIONS = 768

# The model accepts 8192 tokens, and the documentation doesn't say clearly if
# that is per text or per call. Ten chunks of 1000 characters stay within it
# in most languages, even if it is per call.
BATCH_SIZE = 10


def embed_chunks(texts: list[str]) -> np.ndarray:
    """Return one row of numbers per text."""
    batches = [
        embed([f"title: none | text: {text}" for text in texts[i:i + BATCH_SIZE]])
        for i in range(0, len(texts), BATCH_SIZE)
    ]

    return np.concatenate(batches)


def embed_question(question: str) -> np.ndarray:
    """Return a single row of numbers for the question."""
    return embed([f"task: question answering | query: {question}"])


def embed(prompts: list[str]) -> np.ndarray:
    response = client.models.embed_content(
        model=MODEL,
        # Each text needs its own Content object. Otherwise this model mixes
        # them all into a single embedding.
        contents=[
            types.Content(parts=[types.Part.from_text(text=prompt)])
            for prompt in prompts
        ],
        config=types.EmbedContentConfig(output_dimensionality=DIMENSIONS),
    )

    vectors = np.array(
        [embedding.values for embedding in response.embeddings or []],
        dtype="float32",
    )

    if vectors.shape != (len(prompts), DIMENSIONS):
        raise RuntimeError("Gemini returned an unexpected set of embeddings")

    return vectors
