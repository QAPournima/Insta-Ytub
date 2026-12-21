import os
from uuid import UUID

from celery import Celery
from celery.signals import worker_ready

from app.config import settings
from app.db import SessionLocal, apply_schema
from app.bin import purge_expired_renders
from app.orchestrator import execute_pipeline, recover_unfinished_runs

celery_app = Celery("studio", broker=settings.redis_url, backend=settings.redis_url)
celery_app.conf.task_acks_late = True
celery_app.conf.worker_prefetch_multiplier = 1
if os.getenv("CELERY_TASK_ALWAYS_EAGER") == "1":
    celery_app.conf.task_always_eager = True
    celery_app.conf.task_eager_propagates = True


@worker_ready.connect
def setup_recovery(**kwargs):
    apply_schema()
    db = SessionLocal()
    try:
        recover_unfinished_runs(db)
        purge_expired_renders(db)
    finally:
        db.close()


@celery_app.task(name="run_agent_step")
def run_agent_step(step_id: str) -> dict:
    db = SessionLocal()
    try:
        step = execute_pipeline(db, UUID(step_id))
        return {"step_id": str(step.id), "status": step.status}
    finally:
        db.close()
