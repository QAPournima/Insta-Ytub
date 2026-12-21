from sqlalchemy.orm import Session

from app.models import Render, Script, WorkflowRun
from app.pipeline import run_production as render_video


def run(db: Session, workflow_run: WorkflowRun, script: Script) -> Render:
    return render_video(db, workflow_run, script)
