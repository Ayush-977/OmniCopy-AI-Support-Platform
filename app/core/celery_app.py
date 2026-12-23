import os

from celery import Celery
from dotenv import load_dotenv

load_dotenv()

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

celery_app = Celery(
    "omnicopy", broker=REDIS_URL, backend=REDIS_URL, include=["app.tasks.ticket_tasks"]
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Asia/Kolkata",
    enable_utc=True,
)
from celery.signals import worker_process_init


@worker_process_init.connect
def init_worker(**kwargs):
    from app.services.instrument import configure_tracing

    configure_tracing()
