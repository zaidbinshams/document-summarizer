FROM python:3.13-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends tesseract-ocr \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Give the memory of large pictures (over 1 MB) back as soon as they are closed.
# Otherwise each thread keeps some, and a few photos at once fill all 512 MB.
ENV MALLOC_MMAP_THRESHOLD_=1048576

CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port ${PORT:-10000}"]