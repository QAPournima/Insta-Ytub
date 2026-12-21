from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import require_operator
from app.db import get_db
from app.detect import detect_input_type
from app.errors import api_error
from app.bootstrap import ensure_default_workspace
from app.matching import recommend_channels, select_channels
from app.models import Project, SourceAsset
from app.storage import store_bytes

router = APIRouter(dependencies=[Depends(require_operator)])


class ProjectCreate(BaseModel):
    title: str
    operator_notes: str | None = None


class AssetJson(BaseModel):
    input_type: str
    source_url: str | None = None
    text_content: str | None = None


class ChannelSelectionRequest(BaseModel):
    channel_ids: list[UUID]


def serialize_project(project: Project) -> dict:
    return {
        "id": str(project.id),
        "title": project.title,
        "operator_notes": project.operator_notes,
        "created_at": project.created_at.isoformat() if project.created_at else None,
    }


def serialize_asset(asset: SourceAsset) -> dict:
    return {
        "source_asset_id": str(asset.id),
        "project_id": str(asset.project_id),
        "input_type": asset.input_type,
        "original_filename": asset.original_filename,
        "source_url": asset.source_url,
        "storage_key": asset.storage_key,
        "mime_type": asset.mime_type,
        "byte_size": asset.byte_size,
        "checksum_sha256": asset.checksum_sha256,
        "text_content": asset.text_content,
    }


@router.post("/projects")
def create_project(payload: ProjectCreate, db: Session = Depends(get_db)):
    if not payload.title.strip():
        raise api_error(422, "validation_error", "Title is required.")
    workspace = ensure_default_workspace(db)
    project = Project(
        id=uuid4(),
        workspace_id=workspace.id,
        title=payload.title.strip(),
        operator_notes=payload.operator_notes,
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return serialize_project(project)


@router.get("/projects")
def list_projects(db: Session = Depends(get_db)):
    projects = db.scalars(select(Project).order_by(Project.created_at.desc())).all()
    return {"projects": [serialize_project(project) for project in projects]}


@router.get("/projects/{project_id}")
def get_project(project_id: UUID, db: Session = Depends(get_db)):
    project = db.get(Project, project_id)
    if project is None:
        raise api_error(404, "not_found", "Project not found.")
    assets = db.scalars(select(SourceAsset).where(SourceAsset.project_id == project.id)).all()
    return {**serialize_project(project), "assets": [serialize_asset(asset) for asset in assets]}


@router.post("/projects/{project_id}/assets")
async def create_asset(
    project_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    file: UploadFile | None = File(default=None),
    input_type: str | None = Form(default=None),
    source_url: str | None = Form(default=None),
    text_content: str | None = Form(default=None),
):
    project = db.get(Project, project_id)
    if project is None:
        raise api_error(404, "not_found", "Project not found.")

    content_type = request.headers.get("content-type", "")
    if content_type.startswith("application/json"):
        payload = AssetJson.model_validate(await request.json())
        input_type = payload.input_type
        source_url = payload.source_url
        text_content = payload.text_content

    asset_id = uuid4()
    storage_key = None
    checksum = None
    byte_size = None
    mime_type = None
    filename = None

    if file is not None:
        data = await file.read()
        filename = file.filename
        mime_type = file.content_type
        storage_key, checksum = store_bytes(project.id, asset_id, filename or "upload", data)
        byte_size = len(data)
        detected = detect_input_type(filename, mime_type, input_type)
    elif input_type == "url" and source_url:
        detected = "url"
    elif input_type in {"text", "script"} and text_content:
        detected = input_type
    else:
        raise api_error(422, "validation_error", "Provide a file, URL, or text input.")

    asset = SourceAsset(
        id=asset_id,
        project_id=project.id,
        input_type=detected,
        original_filename=filename,
        source_url=source_url,
        storage_key=storage_key,
        mime_type=mime_type,
        byte_size=byte_size,
        checksum_sha256=checksum,
        text_content=text_content,
    )
    db.add(asset)
    db.commit()
    db.refresh(asset)
    return serialize_asset(asset)


@router.get("/projects/{project_id}/channel-matches")
def channel_matches(project_id: UUID, db: Session = Depends(get_db)):
    project = db.get(Project, project_id)
    if project is None:
        raise api_error(404, "not_found", "Project not found.")
    return recommend_channels(db, project.id)


@router.post("/projects/{project_id}/channel-selection")
def choose_channels(project_id: UUID, payload: ChannelSelectionRequest, db: Session = Depends(get_db)):
    project = db.get(Project, project_id)
    if project is None:
        raise api_error(404, "not_found", "Project not found.")
    return select_channels(db, project, payload.channel_ids)
