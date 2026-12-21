from sqlalchemy.orm import Session

from app.models import Render, Script, UnderstandingReport, WorkflowRun
from app.pipeline import run_editing as edit_render


def run(db: Session, workflow_run: WorkflowRun, render: Render, report: UnderstandingReport, script: Script) -> Render:
    return edit_render(db, workflow_run, render, report, script)
