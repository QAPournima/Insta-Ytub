from pathlib import Path
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import require_operator
from app.config import settings
from app.db import get_db
from app.errors import api_error
from app.bin import serialize_created_video
from app.models import (
    AudioAsset,
    Channel,
    EditDecision,
    LicenceRecord,
    Project,
    QaReport,
    Render,
    ReviewDecision,
    ReviewNotification,
    Script,
    WorkflowRun,
)

router = APIRouter(dependencies=[Depends(require_operator)])

ACTION_TO_NOTIFICATION = {
    "approve": "approved",
    "reject": "rejected",
    "edit": "changes_requested",
    "regenerate": "regenerate_requested",
    "request_changes": "changes_requested",
}


class ReviewDecisionRequest(BaseModel):
    action: str
    feedback: str | None = None
    requested_changes: dict | None = None


@router.get("/review-queue")
def review_queue(db: Session = Depends(get_db)):
    notifications = db.scalars(
        select(ReviewNotification)
        .where(ReviewNotification.status == "awaiting_review")
        .order_by(ReviewNotification.created_at.desc())
    ).all()
    items = []
    for item in notifications:
        render = db.get(Render, item.render_id)
        if render is None or render.deleted_at is not None:
            continue
        video = serialize_created_video(db, render)
        project = db.get(Project, item.project_id)
        items.append(
            {
                "id": str(item.id),
                "project_id": str(item.project_id),
                "render_id": str(item.render_id),
                "status": item.status,
                "channel_id": str(render.channel_id) if render.channel_id else None,
                "title": video["title"],
                "folder_title": video["folder_title"],
                "part_label": video["part_label"],
                "part_number": video["part_number"],
                "preview_url": video["preview_url"],
                "project_created_at": project.created_at.isoformat() if project and project.created_at else None,
            }
        )
    folders: dict[str, dict] = {}
    for item in items:
        folder = folders.get(item["project_id"])
        if folder is None:
            folder = {
                "project_id": item["project_id"],
                "title": item["folder_title"],
                "created_at": item["project_created_at"],
                "video_count": 0,
                "items": [],
            }
            folders[item["project_id"]] = folder
        folder["items"].append(item)
    grouped = list(folders.values())
    for folder in grouped:
        folder["items"].sort(key=lambda entry: entry.get("part_number") or 0)
        folder["video_count"] = len(folder["items"])
    grouped.sort(key=lambda item: item.get("created_at") or "", reverse=True)
    return {"items": items, "folders": grouped}


@router.get("/renders/{render_id}/review-package")
def review_package(render_id: UUID, db: Session = Depends(get_db)):
    render = db.get(Render, render_id)
    if render is None:
        raise api_error(404, "not_found", "Render not found.")
    qa = db.scalars(
        select(QaReport).where(QaReport.render_id == render.id).order_by(QaReport.created_at.desc())
    ).first()
    script = db.scalars(
        select(Script).where(Script.project_id == render.project_id).order_by(Script.version.desc())
    ).first()
    audio_assets = db.scalars(select(AudioAsset).where(AudioAsset.render_id == render.id)).all()
    licence_ids = [asset.licence_record_id for asset in audio_assets if asset.licence_record_id]
    licences = [db.get(LicenceRecord, licence_id) for licence_id in licence_ids]
    edits = db.scalars(select(EditDecision).where(EditDecision.render_id == render.id)).all()
    channel = db.get(Channel, render.channel_id) if render.channel_id else None
    return {
        "render": {
            "id": str(render.id),
            "status": render.status,
            "aspect_ratio": render.aspect_ratio,
            "duration_seconds": float(render.duration_seconds) if render.duration_seconds is not None else None,
            "preview_url": f"/api/v1/renders/{render.id}/file",
            "channel_id": str(render.channel_id) if render.channel_id else None,
            "channel_title": channel.title if channel else None,
        },
        "script": None
        if script is None
        else {"body": script.body, "status": "succeeded", "capability_status": "working"},
        "captions": None
        if script is None
        else {"body": script.captions_draft, "status": "succeeded", "capability_status": "working"},
        "qa_report": None
        if qa is None
        else {"id": str(qa.id), "passed": qa.passed, "checks": qa.checks},
        "audio_assets": [
            {"id": str(asset.id), "kind": asset.kind, "storage_key": asset.storage_key} for asset in audio_assets
        ],
        "licence_records": [
            {
                "id": str(licence.id),
                "asset_name": licence.asset_name,
                "licence_name": licence.licence_name,
                "commercial_use_allowed": licence.commercial_use_allowed,
            }
            for licence in licences
            if licence is not None
        ],
        "creative_decisions": [edit.decisions for edit in edits],
        "platform_previews": {
            "youtube": {"title": script.body[:70] if script else None, "channel": channel.title if channel and channel.platform == "youtube" else None},
            "instagram": {"caption": script.captions_draft if script else None, "channel": channel.title if channel and channel.platform == "instagram" else None},
        },
    }


@router.get("/renders/{render_id}/file")
def render_file(render_id: UUID, db: Session = Depends(get_db)):
    render = db.get(Render, render_id)
    if render is None or not render.storage_key:
        raise api_error(404, "not_found", "Render file not found.")
    path = Path(settings.object_store_root) / render.storage_key
    if not path.exists():
        raise api_error(404, "not_found", "Render file not found.")
    return FileResponse(path, media_type="video/mp4")


@router.get("/renders/{render_id}/poster")
def render_poster(render_id: UUID, db: Session = Depends(get_db)):
    render = db.get(Render, render_id)
    if render is None or not render.storage_key:
        raise api_error(404, "not_found", "Render poster not found.")
    path = (Path(settings.object_store_root) / render.storage_key).with_name("poster.jpg")
    if not path.exists():
        raise api_error(404, "not_found", "Render poster not found.")
    return FileResponse(path, media_type="image/jpeg")


@router.post("/renders/{render_id}/review-decisions")
def create_review_decision(render_id: UUID, payload: ReviewDecisionRequest, db: Session = Depends(get_db)):
    if payload.action not in ACTION_TO_NOTIFICATION:
        raise api_error(422, "validation_error", "Unsupported review action.")
    render = db.get(Render, render_id)
    if render is None:
        raise api_error(404, "not_found", "Render not found.")

    qa = db.scalars(
        select(QaReport).where(QaReport.render_id == render.id).order_by(QaReport.created_at.desc())
    ).first()
    if payload.action == "approve" and (qa is None or not qa.passed):
        raise api_error(409, "qa_required", "Approval requires a passed QA report.")

    decision = ReviewDecision(
        id=uuid4(),
        render_id=render.id,
        action=payload.action,
        feedback=payload.feedback,
        requested_changes=payload.requested_changes,
    )
    db.add(decision)

    notification = db.scalars(
        select(ReviewNotification).where(ReviewNotification.render_id == render.id)
    ).first()
    if notification:
        notification.status = ACTION_TO_NOTIFICATION[payload.action]

    run = db.get(WorkflowRun, render.workflow_run_id)
    if payload.action == "approve":
        render.status = "approved"
        if run:
            run.state = "approved"
            run.approved_render_id = render.id
            run.current_step = "human_review"
    elif payload.action == "reject":
        render.status = "rejected"
        if run:
            run.state = "storytelling"
            run.current_step = "storytelling_strategy"

    db.commit()
    return {
        "id": str(decision.id),
        "render_id": str(render.id),
        "action": decision.action,
        "feedback": decision.feedback,
    }
