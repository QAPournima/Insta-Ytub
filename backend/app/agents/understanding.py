from sqlalchemy.orm import Session

from app.llm import gateway
from app.models import UnderstandingReport, WorkflowRun
from app.pipeline import run_understanding as extract_understanding


def run(db: Session, run: WorkflowRun) -> UnderstandingReport:
    report = extract_understanding(db, run)
    if not gateway.gateway_status(db)["configured"]:
        return report
    result = gateway.complete_json(
        "You are the input understanding agent. Use only the supplied source. Do not invent facts. Return JSON.",
        (
            "Return JSON with keys subject, intended_audience, summary, key_facts, missing_context.\n"
            f"Source material:\n{report.summary}\n"
            f"Existing missing context: {report.missing_context}"
        ),
    )
    report.subject = result.get("subject") or report.subject
    report.intended_audience = result.get("intended_audience") or report.intended_audience
    report.summary = result.get("summary") or report.summary
    report.key_facts = result.get("key_facts") or report.key_facts
    report.missing_context = list(report.missing_context or []) + list(result.get("missing_context") or [])
    db.flush()
    return report
