from datetime import datetime
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Channel, ChannelContent, ChannelProfile, ChannelVideoSnapshot
from app.youtube import catalog as youtube_catalog
from app.youtube.catalog import classify_youtube_format

CAUSATION_NOTES = (
    "These official YouTube metrics are observations from existing channel videos. "
    "They do not prove that a title, hook, or format caused the result."
)


def _parse_published_at(value: str | None) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def latest_snapshot(db: Session, content_id) -> ChannelVideoSnapshot | None:
    return db.scalars(
        select(ChannelVideoSnapshot)
        .where(ChannelVideoSnapshot.channel_content_id == content_id)
        .order_by(ChannelVideoSnapshot.captured_at.desc(), ChannelVideoSnapshot.id.desc())
    ).first()


def serialize_channel_video(content: ChannelContent, snapshot: ChannelVideoSnapshot | None) -> dict:
    metadata = content.metadata_json or {}
    return {
        "id": str(content.id),
        "channel_id": str(content.channel_id),
        "external_content_id": content.external_content_id,
        "title": content.title,
        "published_at": content.published_at.isoformat() if content.published_at else None,
        "duration": metadata.get("duration"),
        "content_format": metadata.get("content_format")
        or classify_youtube_format(metadata.get("duration"), metadata.get("width"), metadata.get("height")),
        "width": metadata.get("width"),
        "height": metadata.get("height"),
        "views": snapshot.views if snapshot else None,
        "likes": snapshot.likes if snapshot else None,
        "comments": snapshot.comments if snapshot else None,
        "captured_at": snapshot.captured_at.isoformat() if snapshot and snapshot.captured_at else None,
        "url": f"https://www.youtube.com/watch?v={content.external_content_id}" if content.external_content_id else None,
        "embed_url": f"https://www.youtube-nocookie.com/embed/{content.external_content_id}" if content.external_content_id else None,
        "thumbnail_url": f"https://i.ytimg.com/vi/{content.external_content_id}/hqdefault.jpg" if content.external_content_id else None,
    }


def list_monitored_videos(db: Session, channel_id=None) -> list[dict]:
    query = select(ChannelContent).order_by(ChannelContent.published_at.desc().nullslast())
    if channel_id is not None:
        query = query.where(ChannelContent.channel_id == channel_id)
    rows = db.scalars(query).all()
    payload = []
    for content in rows:
        payload.append(serialize_channel_video(content, latest_snapshot(db, content.id)))
    return payload


def monitor_channel_videos(db: Session, channel: Channel) -> dict:
    catalog = youtube_catalog.list_channel_videos(db, channel)
    captured = 0
    for item in catalog.get("videos") or []:
        content = db.scalars(
            select(ChannelContent).where(
                ChannelContent.channel_id == channel.id,
                ChannelContent.external_content_id == item["external_content_id"],
            )
        ).first()
        if content is None:
            content = ChannelContent(
                id=uuid4(),
                channel_id=channel.id,
                external_content_id=item["external_content_id"],
            )
            db.add(content)
            db.flush()
        content.title = item.get("title")
        content.published_at = _parse_published_at(item.get("published_at"))
        width = item.get("width")
        height = item.get("height")
        content.metadata_json = {
            "duration": item.get("duration"),
            "width": width,
            "height": height,
            "content_format": item.get("content_format")
            or classify_youtube_format(item.get("duration"), width, height),
        }
        db.add(
            ChannelVideoSnapshot(
                id=uuid4(),
                channel_content_id=content.id,
                views=item.get("views"),
                likes=item.get("likes"),
                comments=item.get("comments"),
                raw_payload=item.get("raw") or item,
            )
        )
        captured += 1

    db.flush()
    videos = list_monitored_videos(db, channel.id)
    profile = db.scalars(select(ChannelProfile).where(ChannelProfile.channel_id == channel.id)).first()
    channel_stats = catalog.get("channel") or {}
    performance = {
        "subscriber_count": channel_stats.get("subscriber_count"),
        "channel_views": channel_stats.get("view_count"),
        "video_count": channel_stats.get("video_count") if channel_stats.get("video_count") is not None else len(videos),
        "monitored_videos": len(videos),
        "views": sum(item["views"] or 0 for item in videos),
        "likes": sum(item["likes"] or 0 for item in videos),
        "comments": sum(item["comments"] or 0 for item in videos),
        "top_videos": [
            {"title": item["title"], "views": item["views"], "external_content_id": item["external_content_id"]}
            for item in sorted(videos, key=lambda row: row["views"] or 0, reverse=True)[:5]
        ],
        "causation_notes": CAUSATION_NOTES,
        "unavailable_metrics": [
            "average_watch_duration",
            "retention",
            "shares",
        ],
        "unavailable_reason": "Watch time, retention, and shares need YouTube Analytics access. Current monitoring uses official YouTube Data API video statistics.",
    }
    if profile:
        profile.performance = performance
        profile.capability_status = "working"
        titles = [item["title"] for item in videos if item.get("title")]
        if titles and not profile.keywords:
            profile.keywords = [word for title in titles for word in title.split() if len(word) > 3][:12]
    db.flush()
    return {"captured": captured, "videos": videos, "performance": performance}


def monitor_connected_youtube_channels(db: Session) -> int:
    channels = db.scalars(
        select(Channel).where(Channel.platform == "youtube", Channel.connection_status == "connected")
    ).all()
    captured = 0
    for channel in channels:
        captured += monitor_channel_videos(db, channel)["captured"]
    return captured
