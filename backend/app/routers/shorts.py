from pathlib import Path
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, File, Form, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import require_operator
from app.config import settings
from app.db import get_db
from app.errors import api_error
from app.models import Channel, EditDecision, Project, Render
from app.shorts import create_shorts_from_source, download_youtube_video, source_from_channel_video
from app.youtube.catalog import classify_youtube_format

router = APIRouter(dependencies=[Depends(require_operator)])


def _platforms(raw: str | None) -> list[str]:
    values = [item.strip() for item in (raw or "youtube,instagram").split(",") if item.strip()]
    allowed = [item for item in values if item in {"youtube", "instagram"}]
    return allowed or ["youtube", "instagram"]


@router.post("/shorts")
async def create_shorts(
    db: Session = Depends(get_db),
    file: UploadFile | None = File(default=None),
    title: str | None = Form(default=None),
    part_count: int | None = Form(default=None),
    full_video_url: str | None = Form(default=None),
    channel_video_id: str | None = Form(default=None),
    platforms: str | None = Form(default="youtube,instagram"),
):
    source_path = None
    channel_id = None
    source_url = full_video_url
    resolved_title = (title or "").strip()
    temp_dir = Path(settings.object_store_root) / "tmp" / str(uuid4())
    temp_dir.mkdir(parents=True, exist_ok=True)

    try:
        if channel_video_id:
            try:
                content, youtube_url = source_from_channel_video(db, channel_video_id)
            except ValueError as exc:
                raise api_error(404, "not_found", str(exc)) from exc
            channel = db.get(Channel, content.channel_id)
            if channel is None or channel.connection_status != "connected":
                raise api_error(409, "conflict", "Reconnect the channel before cutting its YouTube videos.")
            channel_id = channel.id
            metadata = content.metadata_json or {}
            content_format = metadata.get("content_format") or classify_youtube_format(
                metadata.get("duration"), metadata.get("width"), metadata.get("height")
            )
            if content_format == "short":
                raise api_error(422, "validation_error", "Choose a long YouTube video. Existing YouTube Shorts are not split again.")
            full_video_url = full_video_url or youtube_url
            resolved_title = resolved_title or (content.title or "YouTube video")
            source_url = youtube_url
            if file is None:
                source_path = temp_dir / "source.mp4"
                try:
                    download_youtube_video(youtube_url, source_path)
                except RuntimeError as exc:
                    raise api_error(502, "conflict", str(exc)) from exc
        if file is not None:
            source_path = temp_dir / (file.filename or "source.mp4")
            source_path.write_bytes(await file.read())
        if source_path is None or not source_path.exists():
            raise api_error(422, "validation_error", "Upload a long video or choose a monitored YouTube video.")
        if not full_video_url:
            raise api_error(422, "validation_error", "Add the full YouTube video link so each part can point viewers to it.")
        if not resolved_title:
            resolved_title = source_path.stem
        payload = create_shorts_from_source(
            db,
            title=resolved_title,
            source_path=source_path,
            full_video_url=full_video_url,
            part_count=part_count,
            platforms=_platforms(platforms),
            channel_id=channel_id,
            source_url=source_url,
        )
        db.commit()
        return payload
    except Exception as exc:
        db.rollback()
        if hasattr(exc, "status_code"):
            raise
        raise api_error(500, "conflict", f"Could not create shorts: {exc}") from exc
    finally:
        if temp_dir.exists():
            for child in temp_dir.glob("*"):
                child.unlink(missing_ok=True)
            temp_dir.rmdir()


@router.get("/shorts/{project_id}")
def get_shorts(project_id: UUID, db: Session = Depends(get_db)):
    project = db.get(Project, project_id)
    if project is None:
        raise api_error(404, "not_found", "Project not found.")
    renders = db.scalars(
        select(Render)
        .where(Render.project_id == project.id, Render.deleted_at.is_(None))
        .order_by(Render.version.asc())
    ).all()
    clips = []
    for render in renders:
        edit = db.scalars(select(EditDecision).where(EditDecision.render_id == render.id)).first()
        decisions = edit.decisions if edit else {}
        clips.append(
            {
                "render_id": str(render.id),
                "part_number": decisions.get("part_number") or render.version,
                "part_label": decisions.get("part_label") or f"Part {render.version}",
                "duration_seconds": float(render.duration_seconds) if render.duration_seconds is not None else None,
                "aspect_ratio": render.aspect_ratio,
                "preview_url": f"/api/v1/renders/{render.id}/file",
                "poster_url": f"/api/v1/renders/{render.id}/poster",
                "cta": decisions.get("cta"),
                "full_video_url": decisions.get("full_video_url"),
                "platforms": decisions.get("platforms") or [],
                "status": render.status,
            }
        )
    return {"project_id": str(project.id), "title": project.title, "clips": clips}
