from sqlalchemy.orm import Session

from app.llm import gateway
from app.models import StoryBrief, UnderstandingReport, WorkflowRun
from app.pipeline import run_storytelling as extract_story


def run(db: Session, workflow_run: WorkflowRun, report: UnderstandingReport) -> StoryBrief:
    brief = extract_story(db, workflow_run, report)
    if not gateway.gateway_status(db)["configured"]:
        return brief
    result = gateway.complete_json(
        "You are the storytelling strategy agent. Use only sourced facts. Do not invent claims. Return JSON.",
        (
            "Return JSON with keys subject, audience, angle, hook_rationale, format, takeaway, required_facts.\n"
            f"Understanding summary: {report.summary}\n"
            f"Key facts: {report.key_facts}"
        ),
    )
    brief.subject = result.get("subject") or brief.subject
    brief.audience = result.get("audience") or brief.audience
    brief.angle = result.get("angle") or brief.angle
    brief.hook_rationale = result.get("hook_rationale") or brief.hook_rationale
    brief.format = result.get("format") or brief.format
    brief.takeaway = result.get("takeaway") or brief.takeaway
    brief.required_facts = result.get("required_facts") or brief.required_facts
    db.flush()
    return brief
