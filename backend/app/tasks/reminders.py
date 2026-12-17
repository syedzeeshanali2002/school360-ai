from __future__ import annotations

import logging

from app.db.session import SessionLocal
from app.services import fee_service, notification_service
from app.tasks.celery_app import celery_app

logger = logging.getLogger("school360.tasks")


@celery_app.task(name="app.tasks.reminders.queue_due_reminders", bind=True, max_retries=3)
def queue_due_reminders(self):
    db = SessionLocal()
    try:
        result = notification_service.run_due_reminders_for_all(db)
        db.commit()
        logger.info("Daily reminder run complete: %s", result)
        return result
    except Exception as exc:
        db.rollback()
        logger.exception("Reminder run failed")
        raise self.retry(exc=exc, countdown=120)
    finally:
        db.close()


@celery_app.task(name="app.tasks.reminders.dispatch_queued_notifications", bind=True, max_retries=3)
def dispatch_queued_notifications(self):
    db = SessionLocal()
    try:
        result = notification_service.dispatch_queued(db, limit=500)
        db.commit()
        return result
    except Exception as exc:
        db.rollback()
        raise self.retry(exc=exc, countdown=60)
    finally:
        db.close()


@celery_app.task(name="app.tasks.reminders.mark_overdue")
def mark_overdue():
    db = SessionLocal()
    try:
        count = fee_service.mark_overdue_installments(db)
        db.commit()
        return {"updated": count}
    finally:
        db.close()


@celery_app.task(name="app.tasks.reminders.refresh_snapshots")
def refresh_snapshots():
    """Placeholder hook for precomputing analytics caches in Redis."""
    return {"status": "ok"}
