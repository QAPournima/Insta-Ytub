from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import require_operator
from app.db import get_db
from app.errors import api_error
from app.models import (
    AgentEvent,
    Project,
    Render,
    ResearchClaim,
    Script,
    Storyboard,
    StoryBrief,
    UnderstandingReport,
    WorkflowRun,
    WorkflowStep,
)
from app.orchestrator import enqueue_step, serialize_run, start_workflow

router = APIRouter(dependencies=[Depends(require_operator)])


@router.post("/projects/{project_id}/workflow-runs")
def create_workflow_run(project_id: UUID, db: Session = Depends(get_db)):
    project = db.get(Project, project_id)
    if project is None:
        raise api_error(404, "not_found", "Project not found.")
    try:
        run = start_workflow(db, project)
    except ValueError as exc:
        raise api_error(422, "validation_error", str(exc)) from exc
    db.expire_all()
    run = db.get(WorkflowRun, run.id)
    return serialize_run(db, run)


@router.get("/projects/{project_id}/workflow-runs")
def list_project_workflow_runs(project_id: UUID, db: Session = Depends(get_db)):
    project = db.get(Project, project_id)
    if project is None:
        raise api_error(404, "not_found", "Project not found.")
    runs = db.scalars(
        select(WorkflowRun).where(WorkflowRun.project_id == project_id).order_by(WorkflowRun.created_at.desc())
    ).all()
    return {"runs": [serialize_run(db, run) for run in runs]}


@router.get("/workflow-runs/{run_id}")
def get_workflow_run(run_id: UUID, db: Session = Depends(get_db)):
    run = db.get(WorkflowRun, run_id)
    if run is None:
        raise api_error(404, "not_found", "Workflow run not found.")
    return serialize_run(db, run)


@router.post("/workflow-runs/{run_id}/resume")
def resume_workflow_run(run_id: UUID, db: Session = Depends(get_db)):
    run = db.get(WorkflowRun, run_id)
    if run is None:
        raise api_error(404, "not_found", "Workflow run not found.")
    steps = db.scalars(select(WorkflowStep).where(WorkflowStep.workflow_run_id == run.id)).all()
    order = [
        "input_understanding",
        "research_fact_verification",
        "storytelling_strategy",
        "script_storyboard",
        "video_production",
        "editing_enhancement",
        "audio_voice_music",
        "quality_assurance",
    ]
    by_name = {step.agent_name: step for step in steps}
    next_step = None
    for name in order:
        step = by_name.get(name)
        if step and step.status != "succeeded":
            next_step = step
            break
    if next_step is not None:
        next_step.status = "queued"
        enqueue_step(next_step.id)
    db.commit()
    db.refresh(run)
    return serialize_run(db, run)


@router.get("/workflow-runs/{run_id}/events")
def list_events(run_id: UUID, db: Session = Depends(get_db)):
    run = db.get(WorkflowRun, run_id)
    if run is None:
        raise api_error(404, "not_found", "Workflow run not found.")
    events = db.scalars(
        select(AgentEvent).where(AgentEvent.workflow_run_id == run.id).order_by(AgentEvent.created_at.asc())
    ).all()
    return {
        "events": [
            {
                "id": str(event.id),
                "agent_name": event.agent_name,
                "event_type": event.event_type,
                "payload": event.payload,
                "created_at": event.created_at.isoformat() if event.created_at else None,
            }
            for event in events
        ]
    }


@router.get("/projects/{project_id}/understanding")
def get_understanding(project_id: UUID, db: Session = Depends(get_db)):
    report = db.scalars(
        select(UnderstandingReport)
        .where(UnderstandingReport.project_id == project_id)
        .order_by(UnderstandingReport.created_at.desc())
    ).first()
    if report is None:
        return {"capability_status": "placeholder", "status": "not_implemented"}
    return {
        "id": str(report.id),
        "subject": report.subject,
        "intended_audience": report.intended_audience,
        "summary": report.summary,
        "key_facts": report.key_facts,
        "missing_context": report.missing_context,
        "source_map": report.source_map,
        "capability_status": report.capability_status,
        "status": "succeeded",
    }


def placeholder_payload():
    return {"capability_status": "placeholder", "status": "not_implemented"}


@router.get("/projects/{project_id}/claims")
def get_claims(project_id: UUID, db: Session = Depends(get_db)):
    claims = db.scalars(select(ResearchClaim).where(ResearchClaim.project_id == project_id)).all()
    if not claims:
        return placeholder_payload()
    return {
        "status": "succeeded",
        "capability_status": "working",
        "claims": [
            {
                "id": str(claim.id),
                "claim_text": claim.claim_text,
                "status": claim.status,
                "source_url": claim.source_url,
                "evidence_excerpt": claim.evidence_excerpt,
            }
            for claim in claims
        ],
    }


@router.get("/projects/{project_id}/story-brief")
def get_story_brief(project_id: UUID, db: Session = Depends(get_db)):
    brief = db.scalars(
        select(StoryBrief).where(StoryBrief.project_id == project_id).order_by(StoryBrief.created_at.desc())
    ).first()
    if brief is None:
        return placeholder_payload()
    return {
        "status": "succeeded",
        "capability_status": "working",
        "subject": brief.subject,
        "audience": brief.audience,
        "angle": brief.angle,
        "format": brief.format,
        "takeaway": brief.takeaway,
        "structure": brief.structure,
    }


@router.get("/projects/{project_id}/script")
def get_script(project_id: UUID, db: Session = Depends(get_db)):
    script = db.scalars(select(Script).where(Script.project_id == project_id).order_by(Script.version.desc())).first()
    if script is None:
        return placeholder_payload()
    return {
        "status": "succeeded",
        "capability_status": "working",
        "body": script.body,
        "captions_draft": script.captions_draft,
        "version": script.version,
    }


@router.get("/projects/{project_id}/storyboard")
def get_storyboard(project_id: UUID, db: Session = Depends(get_db)):
    script = db.scalars(select(Script).where(Script.project_id == project_id).order_by(Script.version.desc())).first()
    if script is None:
        return placeholder_payload()
    storyboard = db.scalars(select(Storyboard).where(Storyboard.script_id == script.id)).first()
    if storyboard is None:
        return placeholder_payload()
    return {
        "status": "succeeded",
        "capability_status": "working",
        "scenes": storyboard.scenes,
    }


@router.get("/projects/{project_id}/renders")
def list_renders(project_id: UUID, db: Session = Depends(get_db)):
    renders = db.scalars(
        select(Render)
        .where(Render.project_id == project_id, Render.deleted_at.is_(None))
        .order_by(Render.version.desc())
    ).all()
    return {
        "status": "succeeded" if renders else "not_implemented",
        "capability_status": "working" if renders else "placeholder",
        "renders": [
            {
                "id": str(render.id),
                "version": render.version,
                "storage_key": render.storage_key,
                "duration_seconds": float(render.duration_seconds) if render.duration_seconds is not None else None,
                "width": render.width,
                "height": render.height,
                "aspect_ratio": render.aspect_ratio,
                "status": render.status,
                "channel_id": str(render.channel_id) if render.channel_id else None,
            }
            for render in renders
        ],
    }
