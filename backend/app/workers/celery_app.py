"""Celery application configuration for scalable async video & forensic jobs."""

from celery import Celery
from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "veritrust_worker",
    broker=settings.CELERY_BROKER_URL or "redis://localhost:6379/0",
    backend=settings.CELERY_RESULT_BACKEND or "redis://localhost:6379/1",
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
)
