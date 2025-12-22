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
    PYTHONUNBUFFERED=1 \
    HF_HOME=/root/.cache/huggingface \
    HUGGINGFACE_HUB_CACHE=/root/.cache/huggingface

RUN pip install "poetry==$POETRY_VERSION"

WORKDIR /app

COPY apps/backend/pyproject.toml apps/backend/poetry.lock* ./apps/backend/
RUN cd apps/backend && poetry install --no-root

COPY apps/backend ./apps/backend

WORKDIR /app/apps/backend

# Pre-fetch the hi_res layout model used by unstructured (avoids runtime downloads).
RUN poetry run python - <<'PY'
from huggingface_hub import hf_hub_download
hf_hub_download(
    repo_id="unstructuredio/yolo_x_layout",
    filename="yolox_l0.05.onnx",
    repo_type="model",
    local_dir="/root/.cache/huggingface",
)
PY

# Download NLTK data required by unstructured
RUN poetry run python -c "import nltk; nltk.download('punkt_tab'); nltk.download('averaged_perceptron_tagger_eng')"

EXPOSE 8000

CMD ["poetry", "run", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
