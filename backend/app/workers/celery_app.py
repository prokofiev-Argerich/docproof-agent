import os

from celery import Celery

_broker_url = os.environ.get(
    "CELERY_BROKER_URL",
    os.environ.get("REDIS_URL", "redis://localhost:6379/0"),
)
_backend_url = os.environ.get(
    "CELERY_RESULT_BACKEND",
    _broker_url,
)

celery_app = Celery(
    "docproof",
    broker=_broker_url,
    backend=_backend_url,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
)

celery_app.autodiscover_tasks(["app.workers"])
