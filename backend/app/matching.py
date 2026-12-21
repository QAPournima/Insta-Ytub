import re
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Channel, ChannelProfile, ChannelSelection, Project, Render, Script, UnderstandingReport, WorkflowRun
from app.pipeline import run_audio, run_editing, run_production, run_qa


def _tokens(text: str) -> set[str]:
    return {token for token in re.findall(r"[a-z0-9]+", text.lower()) if len(token) > 2}


def recommend_channels(db: Session, project_id: UUID) -> dict:
    report = db.scalars(
        select(UnderstandingReport)
        .where(UnderstandingReport.project_id == project_id)
        .order_by(UnderstandingReport.created_at.desc())
    ).first()
    channels = db.scalars(select(Channel).where(Channel.connection_status == "connected")).all()
    source_tokens = _tokens(" ".join([report.subject or "", report.summary if report else "", " ".join(report.key_facts or [])])) if report else set()
    matches = []
    for channel in channels:
        profile = db.scalars(select(ChannelProfile).where(ChannelProfile.channel_id == channel.id)).first()
        channel_tokens = _tokens(
            " ".join(
                [
                    channel.title,
                    channel.niche or "",
                    profile.niche or "" if profile else "",
                    " ".join(profile.topics or []) if profile else "",
                    " ".join(profile.keywords or []) if profile else "",
                ]
            )
        )
        overlap = sorted(source_tokens & channel_tokens)
        matches.append(
            {
                "channel_id": str(channel.id),
                "title": channel.title,
                "platform": channel.platform,
                "recommended": bool(overlap),
                "reason": f"Shared terms: {', '.join(overlap)}" if overlap else "No shared topic terms with this source.",
            }
        )
    selected = db.scalars(select(ChannelSelection).where(ChannelSelection.project_id == project_id)).all()
    return {
        "matches": matches,
        "selected_channel_ids": [str(item.channel_id) for item in selected],
    }


def select_channels(db: Session, project: Project, channel_ids: list[UUID]) -> dict:
    existing = db.scalars(select(ChannelSelection).where(ChannelSelection.project_id == project.id)).all()
    for row in existing:
        db.delete(row)
    db.flush()
    for channel_id in channel_ids:
        channel = db.get(Channel, channel_id)
        if channel is None or channel.connection_status != "connected":
            continue
        db.add(ChannelSelection(id=uuid4(), project_id=project.id, channel_id=channel.id))
    db.flush()

    run = db.scalars(
        select(WorkflowRun).where(WorkflowRun.project_id == project.id).order_by(WorkflowRun.created_at.desc())
    ).first()
    script = db.scalars(select(Script).where(Script.project_id == project.id).order_by(Script.version.desc())).first()
    report = db.scalars(
        select(UnderstandingReport)
        .where(UnderstandingReport.project_id == project.id)
        .order_by(UnderstandingReport.created_at.desc())
    ).first()
    if run and script and report:
        for channel_id in channel_ids:
            channel = db.get(Channel, channel_id)
            if channel is None:
                continue
            already = db.scalars(
                select(Render).where(Render.project_id == project.id, Render.channel_id == channel.id)
            ).first()
            if already:
                continue
            render = run_production(db, run, script)
            render.channel_id = channel.id
            edited = run_editing(db, run, render, report, script)
            edited.channel_id = channel.id
            voiced = run_audio(db, run, edited, script)
            voiced.channel_id = channel.id
            run_qa(db, run, voiced, report)
    db.commit()
    return recommend_channels(db, project.id)
