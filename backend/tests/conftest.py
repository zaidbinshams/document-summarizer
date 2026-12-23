import os

# The app refuses to start without a key. This fake one must be set before the
# app is imported, and it wins over a real key in backend/.env.
os.environ["GEMINI_API_KEY"] = "fake-key-for-tests"

from io import BytesIO
import re
from types import SimpleNamespace
import zlib

from PIL import Image, ImageDraw, ImageFont
import pymupdf
import pytest

import main
from services import gemini


@pytest.fixture(autouse=True)
def no_real_gemini_calls(monkeypatch):
    """Make a test fail if it forgets to replace Gemini with a fake."""

    def refuse(*args, **kwargs):
        raise AssertionError("A test tried to call the real Gemini API")

    monkeypatch.setattr(gemini.client.models, "generate_content", refuse)
    monkeypatch.setattr(gemini.client.models, "embed_content", refuse)


@pytest.fixture
def fake_embeddings(monkeypatch):
    """Replace the embedding model, and return the list of calls made to it.

    Each word adds 1 at a position chosen by its spelling, so texts that share
    words get similar vectors. That is enough to test the search itself.
    """
    calls = []

    def embed_content(*, model, contents, config):
        prompts = [content.parts[0].text for content in contents]
        calls.append(prompts)
        embeddings = []

        for prompt in prompts:
            values = [0.0] * config.output_dimensionality

            # Leave out the instructions before the last "|".
            for word in re.findall(r"\w+", prompt.split("|")[-1].lower()):
                values[zlib.crc32(word.encode()) % len(values)] += 1.0

            embeddings.append(SimpleNamespace(values=values))

        return SimpleNamespace(embeddings=embeddings)

    monkeypatch.setattr(gemini.client.models, "embed_content", embed_content)

    return calls


@pytest.fixture(autouse=True)
def fresh_rate_limiter():
    """Stop one test from using up the requests of the next."""
    main.rate_limiter.requests.clear()


def make_image(text: str) -> bytes:
    """Return a PNG picture of the text, like a scan."""
    image = Image.new("RGB", (1200, 400), "white")
    font = ImageFont.load_default(size=60)
    ImageDraw.Draw(image).text((60, 150), text, fill="black", font=font)

    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def make_pdf(*pages: tuple[str, str]) -> bytes:
    """Build a PDF from (kind, text) pairs: "text", "scan" or "blank"."""
    with pymupdf.open() as document:
        for kind, text in pages:
            page = document.new_page()

            if kind == "text":
                page.insert_text((72, 100), text, fontsize=14)
            elif kind == "scan":
                page.insert_image(
                    pymupdf.Rect(50, 100, 550, 267), stream=make_image(text)
                )

        return document.tobytes()
