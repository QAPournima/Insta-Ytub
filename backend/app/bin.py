import math
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.config import settings
from app.models import (
    AudioAsset,
    ContentIntelligenceMemory,
    EditDecision,
    MetricSnapshot,
    PlatformPackage,
    Project,
    PublishJob,
    QaReport,
    Render,
    ReviewDecision,
    ReviewNotification,
    WorkflowRun,
)

BIN_RETENTION_DAYS = 30


def _now() -> datetime:
    return datetime.now(timezone.utc)


def days_remaining(purge_after: datetime | None) -> int:
    if purge_after is None:
        return BIN_RETENTION_DAYS
    remaining = purge_after - _now()
    return max(0, math.ceil(remaining.total_seconds() / 86400))


def serialize_created_video(db: Session, render: Render) -> dict:
    project = db.get(Project, render.project_id)
    edit = db.scalars(select(EditDecision).where(EditDecision.render_id == render.id)).first()
    decisions = edit.decisions if edit else {}
    part_number = decisions.get("part_number") or render.version
    part_count = decisions.get("part_count")
    part_label = decisions.get("part_label") or (f"Part {part_number} of {part_count}" if part_count else f"Version {render.version}")
    folder_title = project.title if project else "Created video"
    return {
        "id": str(render.id),
        "project_id": str(render.project_id),
        "title": folder_title,
        "folder_title": folder_title,
        "part_label": part_label,
        "part_number": part_number,
        "part_count": part_count,
        "source_url": decisions.get("full_video_url") or (project.operator_notes if project else None),
        "version": render.version,
        "status": render.status,
        "aspect_ratio": render.aspect_ratio,
        "duration_seconds": float(render.duration_seconds) if render.duration_seconds is not None else None,
        "preview_url": f"/api/v1/renders/{render.id}/file",
        "poster_url": f"/api/v1/renders/{render.id}/poster",
        "deleted_at": render.deleted_at.isoformat() if render.deleted_at else None,
        "purge_after": render.purge_after.isoformat() if render.purge_after else None,
        "days_remaining": days_remaining(render.purge_after) if render.deleted_at else None,
        "created_at": render.created_at.isoformat() if render.created_at else None,
        "project_created_at": project.created_at.isoformat() if project and project.created_at else None,
    }


def group_created_videos(db: Session, renders: list[Render]) -> list[dict]:
    folders: dict[str, dict] = {}
    for render in renders:
        video = serialize_created_video(db, render)
        folder = folders.get(video["project_id"])
        if folder is None:
            folder = {
                "project_id": video["project_id"],
                "title": video["folder_title"],
                "source_url": video["source_url"],
                "created_at": video["project_created_at"] or video["created_at"],
                "video_count": 0,
                "videos": [],
            }
            folders[video["project_id"]] = folder
        folder["videos"].append(video)
    grouped = list(folders.values())
    for folder in grouped:
        folder["videos"].sort(key=lambda item: (item.get("part_number") or item.get("version") or 0))
        folder["video_count"] = len(folder["videos"])
    grouped.sort(key=lambda item: item.get("created_at") or "", reverse=True)
    return grouped


def _delete_render_files(render: Render) -> None:
    if not render.storage_key:
        return
    folder = (Path(settings.object_store_root) / render.storage_key).parent
    if not folder.exists():
        return
    for child in folder.iterdir():
        if child.is_file():
            child.unlink(missing_ok=True)
    try:
        folder.rmdir()
    except OSError:
        pass


def permanently_delete_render(db: Session, render: Render) -> None:
    jobs = db.scalars(select(PublishJob).where(PublishJob.render_id == render.id)).all()
    for job in jobs:
        for snapshot in db.scalars(select(MetricSnapshot).where(MetricSnapshot.publish_job_id == job.id)).all():
            db.delete(snapshot)
        db.delete(job)
    for model in (
        ReviewDecision,
        ReviewNotification,
        QaReport,
        EditDecision,
        PlatformPackage,
        ContentIntelligenceMemory,
    ):
        for row in db.scalars(select(model).where(model.render_id == render.id)).all():
            db.delete(row)
        db.flush()
    for asset in db.scalars(select(AudioAsset).where(AudioAsset.render_id == render.id)).all():
        db.delete(asset)
    for run in db.scalars(select(WorkflowRun).where(WorkflowRun.approved_render_id == render.id)).all():
        run.approved_render_id = None
    db.execute(text("UPDATE generated_videos SET render_id = NULL WHERE render_id = :render_id"), {"render_id": render.id})
    db.flush()
    _delete_render_files(render)
    db.delete(render)
    db.flush()


def purge_expired_renders(db: Session) -> int:
    expired = db.scalars(
        select(Render).where(Render.deleted_at.is_not(None), Render.purge_after.is_not(None), Render.purge_after <= _now())
    ).all()
    for render in expired:
        permanently_delete_render(db, render)
    if expired:
        db.commit()
    return len(expired)


def move_render_to_bin(db: Session, render_id: UUID) -> Render:
    render = db.get(Render, render_id)
    if render is None:
        raise ValueError("Created video not found.")
    if render.deleted_at is not None:
        return render
    now = _now()
    render.deleted_at = now
    render.purge_after = now + timedelta(days=BIN_RETENTION_DAYS)
    db.flush()
    return render


def restore_render_from_bin(db: Session, render_id: UUID) -> Render:
    render = db.get(Render, render_id)
    if render is None or render.deleted_at is None:
        raise ValueError("This video is not in the bin.")
    if render.purge_after and render.purge_after <= _now():
        permanently_delete_render(db, render)
        raise ValueError("This video already passed the 30-day bin window and was permanently deleted.")
    render.deleted_at = None
    render.purge_after = None
    db.flush()
    return render


def list_library_renders(db: Session) -> list[Render]:
    purge_expired_renders(db)
    return db.scalars(
        select(Render).where(Render.deleted_at.is_(None)).order_by(Render.created_at.desc())
    ).all()


def list_bin_renders(db: Session) -> list[Render]:
    purge_expired_renders(db)
    return db.scalars(
        select(Render).where(Render.deleted_at.is_not(None)).order_by(Render.deleted_at.desc())
    ).all()
