from sqlalchemy.orm import Session

from app.models import Render, Script, WorkflowRun
from app.pipeline import run_audio as apply_audio


def run(db: Session, workflow_run: WorkflowRun, render: Render, script: Script) -> Render:
    return apply_audio(db, workflow_run, render, script)
