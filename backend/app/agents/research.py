from sqlalchemy.orm import Session

from app.models import ResearchClaim, UnderstandingReport, WorkflowRun
from app.pipeline import run_research as extract_research


def run(db: Session, workflow_run: WorkflowRun, report: UnderstandingReport) -> list[ResearchClaim]:
    return extract_research(db, workflow_run, report)
