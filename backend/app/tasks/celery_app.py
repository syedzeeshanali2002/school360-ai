from __future__ import annotations

from celery import Celery
from celery.schedules import crontab

from app.core.config import settings

celery_app = Celery(
    "school360",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=["app.tasks.reminders"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_default_queue="school360",
    broker_connection_retry_on_startup=True,
)

celery_app.conf.beat_schedule = {
    "queue-daily-fee-reminders": {
        "task": "app.tasks.reminders.queue_due_reminders",
        "schedule": crontab(hour=0, minute=30),
    },
    "dispatch-queued-notifications": {
        "task": "app.tasks.reminders.dispatch_queued_notifications",
        "schedule": crontab(minute="*/15"),
    },
    "mark-overdue-installments": {
        "task": "app.tasks.reminders.mark_overdue",
        "schedule": crontab(hour=0, minute=5),
    },
    "refresh-ai-financial-snapshots": {
        "task": "app.tasks.reminders.refresh_snapshots",
        "schedule": crontab(minute=0),
    },
}
