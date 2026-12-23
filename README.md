# Document Summary Assistant

Upload a PDF or image, get a summary with key points, and ask questions about it. Every answer shows the pages it comes from, with a quote that has been checked against the document.

**Live site:** https://document-summarizer.pages.dev

The free server sleeps when nobody uses it, so the first request can take about a minute.

## Features

- PDF, JPG, PNG and WEBP files, by drag and drop or file picker
- OCR for images and scanned pages, decided page by page
- Short, medium and long summaries with key points
- Questions about the document, answered with page numbers and exact quotes
- An honest "I couldn't find this in the document" when the answer isn't there

## How a question is answered

```mermaid
flowchart TD
    A[Upload] --> B[Read each page<br>OCR if it has no text]
    B --> C[Split pages into<br>overlapping chunks]
    C --> D[Turn chunks into embeddings<br>and index them with FAISS]
    Q[Question] --> E[Turn the question<br>into an embedding]
    D --> F[Find the 5 closest chunks]
    E --> F
    F --> G[Gemini answers from these chunks<br>and quotes its evidence]
    G --> H{Is each quote really<br>on the page it cites?}
    H -->|Yes| I[Show the answer<br>and its quotes]
    H -->|None of them| J[Don't show the answer]
    G -->|Answer not there| K[Say it wasn't found]
```

This is retrieval-augmented generation (RAG), written in plain Python:

| Step | File |
|---|---|
| Read pages | `backend/services/pdf_extractor.py`, `ocr.py` |
| Split into chunks | `backend/services/chunker.py` |
| Create embeddings | `backend/services/embedder.py` |
| Search | `backend/services/search.py` |
| Answer and check | `backend/services/answerer.py`, `quote_checker.py` |
| Keep documents for a short time | `backend/services/document_store.py` |

The quote check proves that a quote is on the page. It can't prove that the quote supports the answer, so read the quote before relying on an answer. Instructions hidden in a document are treated as content, but no protection against them is perfect.

## Evaluation

Measured on 23 December 2026 with the real Gemini API: one run of 15 questions about an invented 8-page handbook written for this project.

| Questions the document answers (10) | Result |
|---|---|
| The right page was among the 5 passages found | 9 of 10 |
| An answer was shown, citing the right page | 9 of 10 |

| Questions the document can't answer (5) | Result |
|---|---|
| Correctly said "not found" | 5 of 5 |

The miss was "How can I avoid paying the monthly fee?". The expected answer was volunteering (page 8), but the search found only the page about pausing a membership (page 2), and the answer was based on that.

This is a small test on a short, clearly written document, so expect weaker results on long or badly scanned ones. Results can also differ slightly between runs. To repeat it, with a Gemini key in `backend/.env`:

```bash
cd backend
venv/bin/python -m evaluation.evaluate
```

## Privacy

- **Google receives your document's text.** This app uses the free tier of the Gemini API, and Google may use that content to improve its products. Don't upload anything confidential.
- Documents are kept in the server's memory only. They are never written to disk, and their text is not logged.
- They are deleted 30 minutes after the upload, or earlier if the server restarts or newer documents need the space.
- Each document has a random ID that can't be guessed. There are no accounts.
- To limit requests, the server keeps visitors' IP addresses in memory for up to 10 minutes after their last request, or until the next request from anyone.

## Limits

| What | Limit |
|---|---|
| File size | 10 MB |
| Pages in a PDF | 100, of which 10 may be scanned |
| Image size | 25 megapixels, or 40 for a scanned page in a PDF |
| Text length for a summary | 500,000 characters |
| Text length for questions | 200,000 characters (about 70 full pages) |
| Question length | 500 characters |
| Requests per visitor | 30 in 10 minutes |
| Documents kept at once | 10 |

They fit Render's free tier, which has 512 MB of memory and a tenth of a processor. A scanned page full of text takes up to about a minute there. Google's own free limits apply as well. The numbers are in `backend/services/limits.py` and `document_store.py`.

A scanned page that also contains some real text, such as a typed footer, is not read with OCR.

## Tech stack

- **Frontend:** React, Vite and CSS, on Cloudflare Pages
- **Backend:** Python, FastAPI, PyMuPDF, Tesseract, Pillow, FAISS and the Gemini API, in Docker on Render

See [APPROACH.md](APPROACH.md) for the first version's approach.

## Run it locally

You need Python 3.13 or newer, Node.js, Tesseract and a free [Gemini API key](https://aistudio.google.com/apikey).

Backend, on http://localhost:8000:

```bash
cd backend
python3 -m venv venv
venv/bin/pip install -r requirements-dev.txt
cp .env.example .env   # then add your key
venv/bin/python -m uvicorn main:app --port 8000
```

Frontend, on http://localhost:5173:

```bash
cd frontend
cp .env.example .env
npm ci
npm run dev
```

## Tests

```bash
cd backend
venv/bin/python -m pytest
```

The tests never call Gemini. GitHub Actions runs them, together with the frontend lint and build, on every push.

## License

Copyright (C) 2026 [Zaid Bin Shams](https://github.com/zaidbinshams)

This project is licensed under the [GNU Affero General Public License v3.0](LICENSE). It uses [PyMuPDF](https://github.com/pymupdf/PyMuPDF), which is available under the same license. If you run a changed version for others, including as a website, you must offer them its source code.
