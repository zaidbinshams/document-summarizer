import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, UploadFile, File, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from google.genai.errors import APIError
from pydantic import BaseModel
from starlette.formparsers import MultiPartParser

from services.answerer import CheckedAnswer, answer_question
from services.document_store import DocumentNotFound, DocumentStore
from services.limits import (
    MAX_QUESTION_CHARACTERS,
    MAX_REQUESTS,
    MAX_SUMMARY_CHARACTERS,
    REQUEST_WINDOW_SECONDS,
    LimitExceeded,
)
from services.pages import join_pages
from services.pdf_extractor import extract_pdf_pages
from services.ocr import extract_image_pages
from services.rate_limiter import RateLimiter
from services.summarizer import LENGTH_INSTRUCTIONS, Summary, generate_summary


CLEANUP_SECONDS = 60

store = DocumentStore()
rate_limiter = RateLimiter(MAX_REQUESTS, REQUEST_WINDOW_SECONDS)


async def remove_expired_documents():
    """Delete old documents even when nobody is using the site."""
    while True:
        await asyncio.sleep(CLEANUP_SECONDS)
        store.remove_expired()


@asynccontextmanager
async def lifespan(app: FastAPI):
    cleanup = asyncio.create_task(remove_expired_documents())
    yield
    cleanup.cancel()


app = FastAPI(title="Document Summary Assistant", lifespan=lifespan)

MAX_FILE_SIZE = 10 * 1024 * 1024

# An upload is slightly larger than its file, because of the form around it.
MAX_REQUEST_SIZE = MAX_FILE_SIZE + 64 * 1024

# By default, files over 1 MB are moved to a temporary file on disk. Keep every
# accepted upload in memory instead: documents must never be written to disk.
MultiPartParser.spool_max_size = MAX_REQUEST_SIZE

ALLOWED_TYPES = [
    "application/pdf",
    "image/jpeg",
    "image/png",
    "image/webp",
]


def get_visitor(request: Request) -> str:
    """Return the visitor's IP address.

    On Render, every request comes through Cloudflare, which puts the real
    address in this header and overwrites whatever the visitor sent. The better
    known X-Forwarded-For is not used, because a visitor can fake it.
    """
    address = request.headers.get("cf-connecting-ip")

    return address or (request.client.host if request.client else "unknown")


async def refuse(request: Request, status: int, message: str) -> JSONResponse:
    # Read and throw away the data, so the browser gets to see the error.
    async for _ in request.stream():
        pass

    return JSONResponse({"detail": message}, status_code=status)


@app.middleware("http")
async def limit_requests(request: Request, call_next):
    """Refuse too many or too large requests before they are kept in memory."""
    if request.method == "POST":
        size = request.headers.get("content-length")

        if size is None:
            return JSONResponse(
                {"detail": "The request size is missing."}, status_code=411
            )

        if not rate_limiter.allow(get_visitor(request)):
            return await refuse(
                request, 429, "Too many requests. Please try again in a few minutes."
            )

        if int(size) > MAX_REQUEST_SIZE:
            return await refuse(request, 400, "File size must be less than 10 MB.")

    return await call_next(request)


# Added last, so that the errors above also reach the browser.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "https://document-summarizer.pages.dev",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class SummaryRequest(BaseModel):
    text: str
    length: str = "medium"


class QuestionRequest(BaseModel):
    document_id: str
    question: str


@app.get("/")
def root():
    return {
        "message": "Document Summary Assistant API"
    }


@app.get("/health")
def health():
    return {
        "status": "ok"
    }

# The endpoints below do slow work, so they use "def" instead of "async def".
# FastAPI then runs them in a separate thread, and other requests need not wait.
@app.post("/api/extract")
def extract_text(file: UploadFile = File(...)):
    if not file.filename:
        raise HTTPException(
            status_code=400,
            detail="No file selected."
        )

    if file.content_type not in ALLOWED_TYPES:
        raise HTTPException(
            status_code=400,
            detail="Only PDF, JPG, PNG and WEBP files are supported."
        )

    file_bytes = file.file.read()

    if not file_bytes:
        raise HTTPException(
            status_code=400,
            detail="The uploaded file is empty."
        )

    if len(file_bytes) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=400,
            detail="File size must be less than 10 MB."
        )

    try:
        if file.content_type == "application/pdf":
            pages = extract_pdf_pages(file_bytes)
        else:
            pages = extract_image_pages(file_bytes)

        text = join_pages(pages)

        if not text:
            raise HTTPException(
                status_code=400,
                detail="Could not extract any text from the document."
            )

        if len(text) > MAX_SUMMARY_CHARACTERS:
            raise LimitExceeded("This document has too much text to summarize.")

        return {
            "document_id": store.add(pages),
            "filename": file.filename,
            "text": text,
            "characters": len(text),
        }

    except HTTPException:
        raise

    except LimitExceeded as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Unable to extract text from this document."
        )


def explain_gemini_error(error: APIError) -> HTTPException:
    if error.code == 429:
        return HTTPException(
            status_code=429,
            detail="The free usage limit has been reached. Please try again later."
        )

    return HTTPException(
        status_code=502,
        detail="The AI service is not available right now. Please try again."
    )


@app.post("/api/summarize")
def summarize_document(request: SummaryRequest) -> Summary:
    if not request.text.strip():
        raise HTTPException(
            status_code=400,
            detail="No document text provided."
        )

    if len(request.text) > MAX_SUMMARY_CHARACTERS:
        raise HTTPException(
            status_code=400,
            detail="This document has too much text to summarize."
        )

    if request.length not in LENGTH_INSTRUCTIONS:
        raise HTTPException(
            status_code=400,
            detail="Summary length must be short, medium, or long."
        )

    try:
        result = generate_summary(
            request.text,
            request.length
        )

        return result

    except APIError as error:
        raise explain_gemini_error(error)

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Unable to summarize this document. Please try again."
        )


@app.post("/api/ask")
def ask_question(request: QuestionRequest) -> CheckedAnswer:
    question = request.question.strip()

    if not question:
        raise HTTPException(
            status_code=400,
            detail="Please enter a question."
        )

    if len(question) > MAX_QUESTION_CHARACTERS:
        raise HTTPException(
            status_code=400,
            detail=f"Your question can have at most {MAX_QUESTION_CHARACTERS} characters."
        )

    try:
        document = store.get(request.document_id)

        return answer_question(document, question)

    except DocumentNotFound as error:
        raise HTTPException(
            status_code=404,
            detail=str(error)
        )

    except APIError as error:
        raise explain_gemini_error(error)

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Unable to answer this question. Please try again."
        )
