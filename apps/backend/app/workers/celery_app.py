from __future__ import annotations

import os

from celery import Celery

default_broker = os.getenv("REDIS_URL", "redis://localhost:6379/0")
broker_url = os.getenv("CELERY_BROKER_URL", default_broker)
backend_url = os.getenv("CELERY_RESULT_BACKEND", broker_url)

celery_app = Celery(
    "ai_document_workers",
    broker=broker_url,
    backend=backend_url,
)

celery_app.autodiscover_tasks(["app.workers.tasks"])
