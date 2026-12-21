from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth import require_operator
from app.bin import (
    group_created_videos,
    list_bin_renders,
    list_library_renders,
    move_render_to_bin,
    restore_render_from_bin,
    serialize_created_video,
)
from app.db import get_db
from app.errors import api_error

router = APIRouter(dependencies=[Depends(require_operator)])


@router.get("/library")
def library(db: Session = Depends(get_db)):
    renders = list_library_renders(db)
    return {
        "renders": [serialize_created_video(db, render) for render in renders],
        "folders": group_created_videos(db, renders),
    }


@router.get("/bin")
def bin_items(db: Session = Depends(get_db)):
    renders = list_bin_renders(db)
    return {
        "retention_days": 30,
        "renders": [serialize_created_video(db, render) for render in renders],
        "folders": group_created_videos(db, renders),
    }


@router.post("/renders/{render_id}/bin")
def move_to_bin(render_id: UUID, db: Session = Depends(get_db)):
    try:
        render = move_render_to_bin(db, render_id)
    except ValueError as exc:
        raise api_error(404, "not_found", str(exc)) from exc
    db.commit()
    db.refresh(render)
    return serialize_created_video(db, render)


@router.post("/renders/{render_id}/restore")
def restore_from_bin(render_id: UUID, db: Session = Depends(get_db)):
    try:
        render = restore_render_from_bin(db, render_id)
    except ValueError as exc:
        status = 404 if "not in the bin" in str(exc) else 409
        raise api_error(status, "conflict" if status == 409 else "not_found", str(exc)) from exc
    db.commit()
    db.refresh(render)
    return serialize_created_video(db, render)
