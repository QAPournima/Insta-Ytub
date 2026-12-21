from uuid import uuid4

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.crypto import decrypt_json, encrypt_json
from app.models import Channel, ContentIntelligenceMemory, MetricSnapshot, PublishJob, Render, SocialPlatformAccount
from app.youtube.oauth import refresh_access_token


def _youtube_token(db: Session, channel: Channel) -> str:
    account = db.get(SocialPlatformAccount, channel.social_platform_account_id) if channel.social_platform_account_id else None
    if account is None or not account.encrypted_token_blob:
        raise RuntimeError("YouTube tokens are missing.")
    tokens = decrypt_json(account.encrypted_token_blob)
    if tokens.get("refresh_token"):
        refreshed = refresh_access_token(tokens["refresh_token"], db)
        tokens["access_token"] = refreshed["access_token"]
        account.encrypted_token_blob = encrypt_json(tokens)
        db.flush()
    return tokens["access_token"]


def refresh_published_metrics(db: Session) -> int:
    jobs = db.scalars(select(PublishJob).where(PublishJob.status == "published")).all()
    captured = 0
    for job in jobs:
        if not job.platform_media_id or not job.channel_id:
            continue
        channel = db.get(Channel, job.channel_id)
        if channel is None or channel.connection_status != "connected":
            continue
        raw = {}
        views = likes = comments = shares = saves = None
        if job.platform == "youtube":
            token = _youtube_token(db, channel)
            response = httpx.get(
                "https://www.googleapis.com/youtube/v3/videos",
                params={"part": "statistics", "id": job.platform_media_id},
                headers={"Authorization": f"Bearer {token}"},
                timeout=20.0,
            )
            response.raise_for_status()
            raw = response.json()
            stats = ((raw.get("items") or [{}])[0]).get("statistics") or {}
            views = int(stats["viewCount"]) if stats.get("viewCount") is not None else None
            likes = int(stats["likeCount"]) if stats.get("likeCount") is not None else None
            comments = int(stats["commentCount"]) if stats.get("commentCount") is not None else None
        elif job.platform == "instagram":
            account = db.get(SocialPlatformAccount, channel.social_platform_account_id)
            token = decrypt_json(account.encrypted_token_blob)["access_token"]
            response = httpx.get(
                f"https://graph.facebook.com/v21.0/{job.platform_media_id}/insights",
                params={"metric": "plays,likes,comments,shares,saved", "access_token": token},
                timeout=20.0,
            )
            if response.status_code != 200:
                continue
            raw = response.json()
            values = {item.get("name"): ((item.get("values") or [{}])[0]).get("value") for item in raw.get("data", [])}
            views = values.get("plays")
            likes = values.get("likes")
            comments = values.get("comments")
            shares = values.get("shares")
            saves = values.get("saved")
        snapshot = MetricSnapshot(
            id=uuid4(),
            publish_job_id=job.id,
            views=views,
            likes=likes,
            comments=comments,
            shares=shares,
            saves=saves,
            raw_payload=raw,
        )
        db.add(snapshot)
        render = db.get(Render, job.render_id)
        if render:
            db.add(
                ContentIntelligenceMemory(
                    id=uuid4(),
                    project_id=render.project_id,
                    render_id=render.id,
                    creative_decisions={"channel_id": str(channel.id), "platform": job.platform},
                    performance_summary={"views": views, "likes": likes, "comments": comments},
                    audience_response={"comments": comments},
                    lessons={"note": "Use this snapshot as an experiment input for this channel only."},
                    causation_notes="These official metrics are observations. They do not prove that a hook or format caused the result.",
                )
            )
        captured += 1
    db.commit()
    return captured
