"""Celery application configuration (Redis broker + result backend)."""

from app.core.config import get_settings

settings = get_settings()

try:
    from celery import Celery

    celery_app = Celery(
        "agentconnect",
        broker=settings.CELERY_BROKER_URL,
        backend=settings.CELERY_RESULT_BACKEND,
        include=["app.workers.tasks"],
    )
    celery_app.conf.update(
        task_serializer="json",
        result_serializer="json",
        accept_content=["json"],
        timezone="UTC",
        enable_utc=True,
        task_acks_late=True,
        worker_prefetch_multiplier=1,
    )
except ImportError:  # pragma: no cover
    celery_app = None
