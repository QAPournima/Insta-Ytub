from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.audio import run as run_audio
from app.agents.editing import run as run_editing
from app.agents.production import run as run_production
from app.agents.qa import run as run_qa
from app.agents.research import run as run_research
from app.agents.scripting import run as run_script
from app.agents.storytelling import run as run_storytelling
from app.agents.understanding import run as run_understanding
from app.models import (
    AgentEvent,
    Project,
    Render,
    Script,
    SourceAsset,
    StoryBrief,
    UnderstandingReport,
    WorkflowRun,
    WorkflowStep,
)

AGENT_MODULES = [
    ("input_understanding", "understanding"),
    ("research_fact_verification", "researching"),
    ("storytelling_strategy", "storytelling"),
    ("script_storyboard", "scripting"),
    ("video_production", "producing"),
    ("editing_enhancement", "editing"),
    ("audio_voice_music", "audio"),
    ("quality_assurance", "qa"),
]


def _now() -> datetime:
    return datetime.now(timezone.utc)


def record_event(db: Session, run_id: UUID | None, agent_name: str, event_type: str, payload: dict) -> None:
    db.add(
        AgentEvent(
            id=uuid4(),
            workflow_run_id=run_id,
            agent_name=agent_name,
            event_type=event_type,
            payload=payload,
        )
    )


def start_workflow(db: Session, project: Project) -> WorkflowRun:
    assets = db.scalars(select(SourceAsset).where(SourceAsset.project_id == project.id)).all()
    if not assets:
        raise ValueError("Project has no source assets.")

    run = WorkflowRun(
        id=uuid4(),
        project_id=project.id,
        state="understanding",
        current_step="input_understanding",
    )
    db.add(run)
    db.flush()

    first_step = None
    for agent_name, state in AGENT_MODULES:
        step = WorkflowStep(
            id=uuid4(),
            workflow_run_id=run.id,
            agent_name=agent_name,
            state=state,
            status="queued",
            capability_status="working",
            attempt_count=0,
            input_ref={"source_asset_ids": [str(asset.id) for asset in assets]},
            output_ref={},
        )
        db.add(step)
        if first_step is None:
            first_step = step
    record_event(db, run.id, "orchestrator", "workflow_started", {"state": "understanding"})
    db.commit()
    db.refresh(run)
    db.refresh(first_step)
    enqueue_step(first_step.id)
    return run


def enqueue_step(step_id: UUID) -> None:
    from app.worker import run_agent_step

    try:
        run_agent_step.delay(str(step_id))
    except Exception:
        # Keep the step queued so a later worker or resume can pick it up.
        return


def _latest_report(db: Session, run: WorkflowRun) -> UnderstandingReport:
    report = db.scalars(
        select(UnderstandingReport)
        .where(UnderstandingReport.workflow_run_id == run.id)
        .order_by(UnderstandingReport.created_at.desc())
    ).first()
    if report is None:
        raise RuntimeError("Understanding must finish before later agents can run.")
    return report


def _latest_brief(db: Session, run: WorkflowRun) -> StoryBrief:
    brief = db.scalars(
        select(StoryBrief).where(StoryBrief.workflow_run_id == run.id).order_by(StoryBrief.created_at.desc())
    ).first()
    if brief is None:
        raise RuntimeError("Storytelling must finish before scripting.")
    return brief


def _latest_script(db: Session, run: WorkflowRun) -> Script:
    script = db.scalars(
        select(Script).where(Script.project_id == run.project_id).order_by(Script.version.desc())
    ).first()
    if script is None:
        raise RuntimeError("Scripting must finish before production.")
    return script


def _latest_render(db: Session, run: WorkflowRun) -> Render:
    render = db.scalars(
        select(Render).where(Render.workflow_run_id == run.id).order_by(Render.version.desc())
    ).first()
    if render is None:
        raise RuntimeError("Production must finish before QA.")
    return render


def _run_module(db: Session, run: WorkflowRun, agent_name: str) -> dict:
    if agent_name == "input_understanding":
        report = run_understanding(db, run)
        return {"understanding_report_id": str(report.id)}
    if agent_name == "research_fact_verification":
        claims = run_research(db, run, _latest_report(db, run))
        return {"claim_count": len(claims)}
    if agent_name == "storytelling_strategy":
        brief = run_storytelling(db, run, _latest_report(db, run))
        return {"story_brief_id": str(brief.id)}
    if agent_name == "script_storyboard":
        script = run_script(db, run, _latest_brief(db, run), _latest_report(db, run))
        return {"script_id": str(script.id)}
    if agent_name == "video_production":
        render = run_production(db, run, _latest_script(db, run))
        return {"render_id": str(render.id)}
    if agent_name == "editing_enhancement":
        render = run_editing(db, run, _latest_render(db, run), _latest_report(db, run), _latest_script(db, run))
        return {"render_id": str(render.id)}
    if agent_name == "audio_voice_music":
        render = run_audio(db, run, _latest_render(db, run), _latest_script(db, run))
        return {"render_id": str(render.id)}
    if agent_name == "quality_assurance":
        qa = run_qa(db, run, _latest_render(db, run), _latest_report(db, run))
        return {"qa_report_id": str(qa.id), "passed": qa.passed}
    raise RuntimeError(f"Unknown agent module: {agent_name}")


def _next_queued_step(db: Session, run_id: UUID) -> WorkflowStep | None:
    steps = {
        step.agent_name: step
        for step in db.scalars(select(WorkflowStep).where(WorkflowStep.workflow_run_id == run_id)).all()
    }
    for agent_name, _state in AGENT_MODULES:
        step = steps.get(agent_name)
        if step and step.status in {"queued", "retrying", "failed"}:
            return step
    return None


def execute_placeholder_step(db: Session, step_id: UUID) -> WorkflowStep:
    return execute_pipeline(db, step_id)


def execute_pipeline(db: Session, step_id: UUID) -> WorkflowStep:
    step = db.scalars(select(WorkflowStep).where(WorkflowStep.id == step_id).with_for_update()).first()
    if step is None:
        raise ValueError("Workflow step not found.")
    if step.status == "succeeded":
        db.commit()
        return step
    run = db.get(WorkflowRun, step.workflow_run_id)
    if run is None:
        raise ValueError("Workflow run not found.")

    step.status = "running"
    step.attempt_count += 1
    step.started_at = _now()
    run.state = step.state
    run.current_step = step.agent_name
    db.commit()

    try:
        output = _run_module(db, run, step.agent_name)
        step.status = "succeeded"
        step.capability_status = "working"
        step.finished_at = _now()
        step.output_ref = output
        record_event(db, run.id, step.agent_name, "succeeded", output)
        db.commit()
    except Exception as exc:
        db.rollback()
        step = db.get(WorkflowStep, step_id)
        run = db.get(WorkflowRun, step.workflow_run_id) if step else None
        if step is not None:
            step.status = "failed"
            step.error_message = str(exc)
            step.finished_at = _now()
        if run is not None:
            run.state = "failed"
            record_event(db, run.id, step.agent_name if step else "orchestrator", "failed", {"error": str(exc)})
        db.commit()
        raise

    next_step = _next_queued_step(db, run.id)
    if next_step is not None and next_step.id != step.id:
        enqueue_step(next_step.id)
    elif run.state not in {"awaiting_review", "failed"}:
        record_event(db, run.id, "orchestrator", "pipeline_completed", {"state": run.state})
        db.commit()
    db.refresh(step)
    return step


def recover_unfinished_runs(db: Session) -> int:
    run_ids = db.scalars(select(WorkflowRun.id)).all()
    recovered = 0
    for run_id in run_ids:
        step = _next_queued_step(db, run_id)
        if step is None:
            running = db.scalars(
                select(WorkflowStep).where(
                    WorkflowStep.workflow_run_id == run_id,
                    WorkflowStep.status == "running",
                )
            ).first()
            step = running
        if step is None:
            continue
        step.status = "queued"
        enqueue_step(step.id)
        recovered += 1
        record_event(db, run_id, "orchestrator", "recovered", {"step_id": str(step.id)})
    if recovered:
        db.commit()
    return recovered


def serialize_run(db: Session, run: WorkflowRun) -> dict:
    steps = db.scalars(select(WorkflowStep).where(WorkflowStep.workflow_run_id == run.id)).all()
    order = {name: index for index, (name, _state) in enumerate(AGENT_MODULES)}
    steps = sorted(steps, key=lambda step: order.get(step.agent_name, 99))
    return {
        "id": str(run.id),
        "project_id": str(run.project_id),
        "state": run.state,
        "current_step": run.current_step,
        "approved_render_id": str(run.approved_render_id) if run.approved_render_id else None,
        "steps": [
            {
                "id": str(step.id),
                "agent_name": step.agent_name,
                "state": step.state,
                "status": step.status,
                "capability_status": step.capability_status,
                "attempt_count": step.attempt_count,
                "output_ref": step.output_ref,
                "error_message": step.error_message,
            }
            for step in steps
        ],
    }
