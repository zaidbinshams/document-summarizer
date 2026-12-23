"""Show which passages of a PDF are found for a question.

Uses the real Gemini API, so it needs a key in backend/.env. Run from backend/:

    venv/bin/python -m scripts.try_search file.pdf "What is the refund period?"
"""

import sys

from services.document_store import DocumentStore
from services.pdf_extractor import extract_pdf_pages
from services.search import find_passages


if len(sys.argv) != 3:
    sys.exit(__doc__)

path, question = sys.argv[1:]

with open(path, "rb") as file:
    pages = extract_pdf_pages(file.read())

store = DocumentStore()
document_id = store.add(pages)

if document_id is None:
    sys.exit("This document is too long to search.")

for chunk in find_passages(store.get(document_id), question):
    print(f"--- Page {chunk.page_number}\n{chunk.text}\n")
