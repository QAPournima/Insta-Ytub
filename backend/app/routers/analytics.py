from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import api_error

from app.analytics import refresh_published_metrics
from app.auth import require_operator
from app.channel_monitor import list_monitored_videos, monitor_connected_youtube_channels
from app.db import get_db
from app.models import Channel, ChannelProfile, ContentIntelligenceMemory, MetricSnapshot, PublishJob

router = APIRouter(dependencies=[Depends(require_operator)])


def _latest_snapshots(db: Session) -> list[MetricSnapshot]:
    jobs = db.scalars(select(PublishJob).where(PublishJob.status == "published")).all()
    snapshots = []
    for job in jobs:
        snapshot = db.scalars(
            select(MetricSnapshot)
            .where(MetricSnapshot.publish_job_id == job.id)
            .order_by(MetricSnapshot.captured_at.desc())
        ).first()
        if snapshot:
            snapshots.append(snapshot)
    return snapshots


@router.get("/analytics/overview")
def analytics_overview(db: Session = Depends(get_db)):
    snapshots = _latest_snapshots(db)
    published = db.scalars(select(PublishJob).where(PublishJob.status == "published")).all()
    videos = list_monitored_videos(db)
    connected = db.scalars(select(Channel).where(Channel.connection_status == "connected")).all()
    if videos:
        return {
            "status": "succeeded",
            "capability_status": "working",
            "totals": {
                "published_videos": len(videos),
                "views": sum(item["views"] or 0 for item in videos),
                "likes": sum(item["likes"] or 0 for item in videos),
                "comments": sum(item["comments"] or 0 for item in videos),
                "shares": None,
                "saves": None,
            },
            "series": [
                {
                    "title": item["title"],
                    "views": item["views"],
                    "likes": item["likes"],
                    "comments": item["comments"],
                    "captured_at": item["captured_at"],
                }
                for item in videos
            ],
            "videos": videos,
        }
    if not snapshots:
        return {
            "status": "awaiting_official_snapshot" if connected or published else "not_connected",
            "capability_status": "working",
            "totals": {
                "published_videos": len(published),
                "views": None,
                "likes": None,
                "comments": None,
                "shares": None,
                "saves": None,
            },
            "series": [],
            "videos": [],
        }
    return {
        "status": "succeeded",
        "capability_status": "working",
        "totals": {
            "published_videos": len(published),
            "views": sum(item.views or 0 for item in snapshots),
            "likes": sum(item.likes or 0 for item in snapshots),
            "comments": sum(item.comments or 0 for item in snapshots),
            "shares": sum(item.shares or 0 for item in snapshots) if any(item.shares is not None for item in snapshots) else None,
            "saves": sum(item.saves or 0 for item in snapshots) if any(item.saves is not None for item in snapshots) else None,
        },
        "series": [
            {
                "publish_job_id": str(item.publish_job_id),
                "views": item.views,
                "likes": item.likes,
                "comments": item.comments,
                "captured_at": item.captured_at.isoformat() if item.captured_at else None,
            }
            for item in snapshots
        ],
        "videos": [],
    }


@router.post("/analytics/refresh")
def refresh_analytics(db: Session = Depends(get_db)):
    captured = refresh_published_metrics(db)
    try:
        captured += monitor_connected_youtube_channels(db)
    except Exception as exc:
        db.rollback()
        raise api_error(502, "conflict", f"Official channel video monitoring failed: {exc}") from exc
    db.commit()
    return {"captured": captured, **analytics_overview(db)}


@router.get("/analytics/videos/{publish_job_id}")
def analytics_video(publish_job_id: UUID, db: Session = Depends(get_db)):
    snapshots = db.scalars(
        select(MetricSnapshot)
        .where(MetricSnapshot.publish_job_id == publish_job_id)
        .order_by(MetricSnapshot.captured_at.desc())
    ).all()
    return {
        "publish_job_id": str(publish_job_id),
        "status": "succeeded" if snapshots else "not_connected",
        "capability_status": "working",
        "snapshots": [
            {
                "views": item.views,
                "likes": item.likes,
                "comments": item.comments,
                "shares": item.shares,
                "saves": item.saves,
                "captured_at": item.captured_at.isoformat() if item.captured_at else None,
            }
            for item in snapshots
        ],
    }


@router.get("/intelligence/memory")
def intelligence_memory(db: Session = Depends(get_db)):
    items = db.scalars(select(ContentIntelligenceMemory).order_by(ContentIntelligenceMemory.created_at.desc())).all()
    channels = db.scalars(select(Channel)).all()
    profiles = []
    for channel in channels:
        profile = db.scalars(select(ChannelProfile).where(ChannelProfile.channel_id == channel.id)).first()
        profiles.append(
            {
                "id": str(channel.id),
                "title": channel.title,
                "platform": channel.platform,
                "niche": channel.niche,
                "connection_status": channel.connection_status,
                "topics": profile.topics if profile else [],
                "keywords": profile.keywords if profile else [],
                "performance": profile.performance if profile else {},
            }
        )
    return {
        "capability_status": "working",
        "status": "succeeded" if items or channels else "empty",
        "items": [
            {
                "id": str(item.id),
                "project_id": str(item.project_id),
                "render_id": str(item.render_id),
                "lessons": item.lessons,
                "causation_notes": item.causation_notes,
                "performance_summary": item.performance_summary,
            }
            for item in items
        ],
        "channel_profiles": profiles,
        "videos": list_monitored_videos(db),
    }
