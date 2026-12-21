from sqlalchemy.orm import Session

from app.models import QaReport, Render, UnderstandingReport, WorkflowRun
from app.pipeline import run_qa as inspect_render


def run(db: Session, workflow_run: WorkflowRun, render: Render, report: UnderstandingReport) -> QaReport:
    return inspect_render(db, workflow_run, render, report)
