"""Measure how well questions about the sample handbook are answered.

Uses the real Gemini API (about 35 requests), so it needs a key in
backend/.env and is not part of the tests. Run from backend/:

    venv/bin/python -m evaluation.evaluate
"""

import json
from pathlib import Path
import time

from google.genai.errors import APIError

from services.answerer import ask_model, check_answer
from services.document_store import Document
from services.pages import Page
from services.search import find_passages


FOLDER = Path(__file__).parent


def with_retries(action):
    """Wait and try again when the free limit per minute has been reached."""
    for wait in (15, 30, 60):
        try:
            return action()
        except APIError as error:
            if error.code not in (429, 503):
                raise

            print(f"  Gemini is busy ({error.code}), waiting {wait} seconds...")
            time.sleep(wait)

    return action()


def share(results: list[bool]) -> str:
    return f"{sum(results)} of {len(results)}"


def main():
    texts = (FOLDER / "handbook.txt").read_text("utf-8").split("=== PAGE ===")
    pages = [Page(n, text.strip()) for n, text in enumerate(texts, start=1)]
    questions = json.loads((FOLDER / "questions.json").read_text("utf-8"))
    document = Document(pages, expires_at=0)

    first, found, cited, refused, wrongly_refused = [], [], [], [], []

    for item in questions:
        question, page = item["question"], item["page"]
        passages = with_retries(lambda: find_passages(document, question))
        reply = with_retries(lambda: ask_model(question, passages))
        result = check_answer(reply, pages)

        passage_pages = [passage.page_number for passage in passages]
        cited_pages = sorted({citation.page for citation in result.citations})

        print(f"\n{question}")
        print(f"  expected page: {page}, passages from pages: {passage_pages}")
        print(f"  {result.status}, cites {cited_pages}: {result.answer}")

        if page is None:
            refused.append(result.status == "not_found")
        else:
            first.append(passage_pages[0] == page)
            found.append(page in passage_pages)
            cited.append(page in cited_pages)
            wrongly_refused.append(result.status != "answered")

    print("\nQuestions the document answers")
    print(f"  Right page was the best match:     {share(first)}")
    print(f"  Right page was among the matches:  {share(found)}")
    print(f"  Answer shown, citing right page:   {share(cited)}")
    print(f"  No answer shown, although there:   {share(wrongly_refused)}")
    print("Questions the document can't answer")
    print(f"  Correctly said 'not found':        {share(refused)}")


if __name__ == "__main__":
    main()
