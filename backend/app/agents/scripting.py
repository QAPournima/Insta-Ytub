from sqlalchemy.orm import Session

from app.llm import gateway
from app.models import Script, StoryBrief, UnderstandingReport, WorkflowRun
from app.pipeline import run_script as extract_script


def run(db: Session, workflow_run: WorkflowRun, brief: StoryBrief, report: UnderstandingReport) -> Script:
    script = extract_script(db, workflow_run, brief, report)
    if not gateway.gateway_status(db)["configured"]:
        return script
    result = gateway.complete_json(
        "You are the script agent. Write only from the story brief and sourced facts. Return JSON.",
        (
            "Return JSON with keys body and captions_draft.\n"
            f"Angle: {brief.angle}\nTakeaway: {brief.takeaway}\nFacts: {brief.required_facts}\nSource: {report.summary}"
        ),
    )
    script.body = result.get("body") or script.body
    script.captions_draft = result.get("captions_draft") or script.captions_draft
    db.flush()
    return script
