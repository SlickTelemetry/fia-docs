# syntax=docker/dockerfile:1.4
FROM python:3.11-slim AS base

RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        libgl1 \
        libglib2.0-0 \
        poppler-utils \
        tesseract-ocr && \
    rm -rf /var/lib/apt/lists/*

ENV POETRY_VERSION=1.8.3 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN pip install "poetry==$POETRY_VERSION"

WORKDIR /app

COPY apps/backend/pyproject.toml apps/backend/poetry.lock* ./apps/backend/
RUN cd apps/backend && poetry install --no-root

COPY apps/backend ./apps/backend

WORKDIR /app/apps/backend

EXPOSE 8000

CMD ["poetry", "run", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
