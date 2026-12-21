from uuid import UUID, uuid4

from fastapi import APIRouter, Body, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import require_operator
from app.db import get_db
from app.errors import api_error
from app.instagram import publish as instagram_publish
from app.models import Channel, Project, PublishJob, Render, ReviewDecision, Script
from app.youtube import publish as youtube_publish

router = APIRouter(dependencies=[Depends(require_operator)])


class PublishRequest(BaseModel):
    channel_ids: list[UUID] | None = None


def serialize_job(job: PublishJob) -> dict:
    return {
        "id": str(job.id),
        "render_id": str(job.render_id),
        "channel_id": str(job.channel_id) if job.channel_id else None,
        "platform": job.platform,
        "status": job.status,
        "platform_media_id": job.platform_media_id,
        "platform_url": job.platform_url,
        "error_message": job.error_message,
        "idempotency_key": job.idempotency_key,
    }


def connected_channels(db: Session, platform: str) -> list[Channel]:
    return list(
        db.scalars(
            select(Channel).where(Channel.platform == platform, Channel.connection_status == "connected")
        ).all()
    )


def youtube_channels(db: Session) -> list[Channel]:
    return connected_channels(db, "youtube")


def platform_connection_status(db: Session, platform: str) -> str:
    if connected_channels(db, platform):
        return "connected"
    return "not_connected"


@router.get("/platform-connections")
def platform_connections(db: Session = Depends(get_db)):
    return {
        "youtube": {"status": platform_connection_status(db, "youtube")},
        "instagram": {"status": platform_connection_status(db, "instagram")},
    }


@router.post("/platform-connections/{platform}/oauth/start")
def oauth_start(platform: str):
    if platform not in {"youtube", "instagram"}:
        raise api_error(404, "not_found", "Unknown platform.")
    raise api_error(501, "not_implemented", f"Use /channels/oauth/{platform}/start to add a channel.")


@router.get("/platform-connections/{platform}/oauth/callback")
def oauth_callback(platform: str):
    raise api_error(501, "not_implemented", f"{platform} OAuth callback lives under /channels/oauth.")


def _script_for_render(db: Session, render: Render) -> tuple[str, str]:
    project = db.get(Project, render.project_id)
    script = db.scalars(
        select(Script).where(Script.project_id == render.project_id).order_by(Script.version.desc())
    ).first()
    title = (project.title if project else "Studio video")[:100]
    description = script.body if script else title
    return title, description


def _publish_youtube(db: Session, render: Render, channels: list[Channel]) -> PublishJob:
    existing = db.scalars(
        select(PublishJob).where(PublishJob.render_id == render.id, PublishJob.platform == "youtube")
    ).first()
    if existing and existing.status == "published":
        return existing
    if not channels:
        if existing:
            return existing
        job = PublishJob(
            id=uuid4(),
            render_id=render.id,
            platform="youtube",
            idempotency_key=f"{render.id}:youtube",
            status="not_connected",
        )
        db.add(job)
        return job
    if len(channels) > 1:
        raise api_error(409, "conflict", "Select one YouTube channel before publishing.")
    channel = channels[0]
    job = existing or PublishJob(
        id=uuid4(),
        render_id=render.id,
        platform="youtube",
        channel_id=channel.id,
        idempotency_key=f"{render.id}:youtube:{channel.id}",
        status="queued",
    )
    if existing is None:
        db.add(job)
        db.flush()
    job.channel_id = channel.id
    job.attempt_count += 1
    job.status = "uploading"
    title, description = _script_for_render(db, render)
    try:
        result = youtube_publish.upload_render(db, render, channel, title, description)
        job.platform_media_id = result["platform_media_id"]
        job.platform_url = result["platform_url"]
        if result.get("status") == "processed":
            job.status = "published"
            job.error_message = None
        elif result.get("status") == "failed":
            job.status = "failed"
            job.error_message = "YouTube reported that processing failed."
        else:
            job.status = "processing"
            job.error_message = None
    except Exception as exc:
        job.status = "failed"
        job.error_message = str(exc)
    return job


def _publish_instagram(db: Session, render: Render, channels: list[Channel]) -> PublishJob:
    existing = db.scalars(
        select(PublishJob).where(PublishJob.render_id == render.id, PublishJob.platform == "instagram")
    ).first()
    if existing and existing.status == "published":
        return existing
    if not channels:
        if existing:
            return existing
        job = PublishJob(
            id=uuid4(),
            render_id=render.id,
            platform="instagram",
            idempotency_key=f"{render.id}:instagram",
            status="not_connected",
        )
        db.add(job)
        return job
    if len(channels) > 1:
        raise api_error(409, "conflict", "Select one Instagram account before publishing.")
    channel = channels[0]
    job = existing or PublishJob(
        id=uuid4(),
        render_id=render.id,
        platform="instagram",
        channel_id=channel.id,
        idempotency_key=f"{render.id}:instagram:{channel.id}",
        status="queued",
    )
    if existing is None:
        db.add(job)
        db.flush()
    job.channel_id = channel.id
    job.attempt_count += 1
    job.status = "uploading"
    _title, description = _script_for_render(db, render)
    try:
        result = instagram_publish.upload_render(db, render, channel, description)
        job.platform_media_id = result["platform_media_id"]
        job.platform_url = result["platform_url"]
        job.status = "published" if result.get("status") == "processed" else "processing"
        job.error_message = None
    except Exception as exc:
        job.status = "failed"
        job.error_message = str(exc)
    return job


@router.post("/renders/{render_id}/publish")
def publish_render(
    render_id: UUID,
    payload: PublishRequest | None = Body(default=None),
    db: Session = Depends(get_db),
):
    render = db.get(Render, render_id)
    if render is None:
        raise api_error(404, "not_found", "Render not found.")
    if render.deleted_at is not None:
        raise api_error(409, "conflict", "Restore this video from the bin before publishing.")
    approved = db.scalars(
        select(ReviewDecision).where(
            ReviewDecision.render_id == render.id,
            ReviewDecision.action == "approve",
        )
    ).first()
    if approved is None:
        raise api_error(409, "approval_required", "Publishing requires an approved review decision.")

    selected_youtube = youtube_channels(db)
    selected_instagram = connected_channels(db, "instagram")
    if render.channel_id:
        destination = db.get(Channel, render.channel_id)
        selected_youtube = [destination] if destination and destination.platform == "youtube" else []
        selected_instagram = [destination] if destination and destination.platform == "instagram" else []
    elif payload and payload.channel_ids:
        selected_youtube = [channel for channel in selected_youtube if channel.id in payload.channel_ids]
        selected_instagram = [channel for channel in selected_instagram if channel.id in payload.channel_ids]

    jobs = [_publish_youtube(db, render, selected_youtube)]
    jobs.append(_publish_instagram(db, render, selected_instagram))
    db.commit()
    for job in jobs:
        db.refresh(job)
    return {"jobs": [serialize_job(job) for job in jobs]}


@router.get("/publish-jobs")
def list_publish_jobs(db: Session = Depends(get_db)):
    jobs = db.scalars(select(PublishJob).order_by(PublishJob.created_at.desc())).all()
    return {"jobs": [serialize_job(job) for job in jobs]}


@router.get("/publish-jobs/{job_id}")
def get_publish_job(job_id: UUID, db: Session = Depends(get_db)):
    job = db.get(PublishJob, job_id)
    if job is None:
        raise api_error(404, "not_found", "Publish job not found.")
    return serialize_job(job)
