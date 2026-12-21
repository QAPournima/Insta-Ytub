import secrets
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from fastapi import APIRouter, Depends
from fastapi.responses import RedirectResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import require_operator
from app.bootstrap import ensure_default_workspace
from app.channel_monitor import list_monitored_videos, monitor_channel_videos
from app.crypto import encrypt_json
from app.db import get_db
from app.errors import api_error
from app.instagram import oauth as instagram_oauth
from app.models import Channel, ChannelProfile, OauthState, SocialPlatformAccount
from app.youtube import intelligence as youtube_intelligence
from app.youtube import oauth as youtube_oauth

router = APIRouter()


class ChannelProfileUpdate(BaseModel):
    niche: str | None = None
    topics: list[str] | None = None
    tone: str | None = None


def serialize_channel(channel: Channel, profile: ChannelProfile | None) -> dict:
    return {
        "id": str(channel.id),
        "platform": channel.platform,
        "external_channel_id": channel.external_channel_id,
        "title": channel.title,
        "niche": channel.niche,
        "connection_status": channel.connection_status,
        "permission_status": channel.permission_status,
        "profile": None
        if profile is None
        else {
            "niche": profile.niche,
            "topics": profile.topics,
            "tone": profile.tone,
            "keywords": profile.keywords,
            "performance": profile.performance,
            "capability_status": profile.capability_status,
        },
    }


@router.get("/channels", dependencies=[Depends(require_operator)])
def list_channels(db: Session = Depends(get_db)):
    workspace = ensure_default_workspace(db)
    channels = db.scalars(select(Channel).where(Channel.workspace_id == workspace.id)).all()
    payload = []
    for channel in channels:
        profile = db.scalars(select(ChannelProfile).where(ChannelProfile.channel_id == channel.id)).first()
        payload.append(serialize_channel(channel, profile))
    return {"channels": payload}


@router.post("/channels/oauth/{platform}/start", dependencies=[Depends(require_operator)])
def start_oauth(platform: str, db: Session = Depends(get_db)):
    if platform not in {"youtube", "instagram"}:
        raise api_error(404, "not_found", "Unknown platform.")
    if platform == "youtube" and not youtube_oauth.youtube_app_configured(db):
        raise api_error(
            501,
            "not_implemented",
            "YouTube OAuth is not configured yet. Save the Google client ID and secret in Platform Settings.",
        )
    if platform == "instagram" and not instagram_oauth.instagram_app_configured(db):
        raise api_error(
            501,
            "not_implemented",
            "Instagram OAuth is not configured yet. Save the Meta app ID and secret in Platform Settings.",
        )
    workspace = ensure_default_workspace(db)
    state = secrets.token_urlsafe(24)
    db.add(OauthState(state=state, workspace_id=workspace.id, platform=platform))
    db.commit()
    authorize = youtube_oauth.authorize_url(db, state) if platform == "youtube" else instagram_oauth.authorize_url(db, state)
    return {"authorize_url": authorize, "state": state}


def _store_discovered_channels(db: Session, stored: OauthState, tokens: dict, discovered: list[dict], platform: str) -> None:
    expires_at = datetime.now(timezone.utc) + timedelta(seconds=int(tokens.get("expires_in") or 3600))
    account = SocialPlatformAccount(
        id=uuid4(),
        workspace_id=stored.workspace_id,
        platform=platform,
        account_label=tokens.get("account_label"),
        encrypted_token_blob=encrypt_json(
            {
                "access_token": tokens["access_token"],
                "refresh_token": tokens.get("refresh_token"),
            }
        ),
        expires_at=expires_at,
        status="connected",
    )
    db.add(account)
    db.flush()
    for item in discovered:
        existing = db.scalars(
            select(Channel).where(
                Channel.workspace_id == stored.workspace_id,
                Channel.platform == platform,
                Channel.external_channel_id == item["external_channel_id"],
            )
        ).first()
        if existing:
            existing.social_platform_account_id = account.id
            existing.title = item["title"]
            existing.connection_status = "connected"
            existing.permission_status = "granted"
            channel = existing
        else:
            channel = Channel(
                id=uuid4(),
                workspace_id=stored.workspace_id,
                social_platform_account_id=account.id,
                platform=platform,
                external_channel_id=item["external_channel_id"],
                title=item["title"],
                connection_status="connected",
                permission_status="granted",
            )
            db.add(channel)
            db.flush()
        profile = db.scalars(select(ChannelProfile).where(ChannelProfile.channel_id == channel.id)).first()
        if profile is None:
            db.add(ChannelProfile(id=uuid4(), channel_id=channel.id, capability_status="planned"))


@router.get("/channels/oauth/youtube/callback")
def youtube_oauth_callback(code: str | None = None, state: str | None = None, db: Session = Depends(get_db)):
    if not code or not state:
        raise api_error(422, "validation_error", "OAuth callback requires code and state.")
    stored = db.get(OauthState, state)
    if stored is None or stored.platform != "youtube":
        raise api_error(400, "validation_error", "OAuth state is invalid or expired.")
    tokens = youtube_oauth.exchange_code(code)
    discovered = youtube_oauth.list_managed_channels(tokens["access_token"])
    _store_discovered_channels(db, stored, tokens, discovered, "youtube")
    db.delete(stored)
    db.commit()
    return RedirectResponse(url="http://127.0.0.1:5173/channels?connected=youtube", status_code=302)


@router.get("/channels/oauth/instagram/callback")
def instagram_oauth_callback(code: str | None = None, state: str | None = None, db: Session = Depends(get_db)):
    if not code or not state:
        raise api_error(422, "validation_error", "OAuth callback requires code and state.")
    stored = db.get(OauthState, state)
    if stored is None or stored.platform != "instagram":
        raise api_error(400, "validation_error", "OAuth state is invalid or expired.")
    tokens = instagram_oauth.exchange_code(code)
    discovered = instagram_oauth.list_managed_accounts(tokens["access_token"])
    _store_discovered_channels(db, stored, tokens, discovered, "instagram")
    db.delete(stored)
    db.commit()
    return RedirectResponse(url="http://127.0.0.1:5173/channels?connected=instagram", status_code=302)


@router.get("/channels/{channel_id}/profile", dependencies=[Depends(require_operator)])
def get_channel_profile(channel_id: str, db: Session = Depends(get_db)):
    channel = db.get(Channel, channel_id)
    if channel is None:
        raise api_error(404, "not_found", "Channel not found.")
    profile = db.scalars(select(ChannelProfile).where(ChannelProfile.channel_id == channel.id)).first()
    if profile is None:
        return {"capability_status": "planned", "status": "not_implemented"}
    return serialize_channel(channel, profile)["profile"]


@router.put("/channels/{channel_id}/profile", dependencies=[Depends(require_operator)])
def update_channel_profile(channel_id: str, payload: ChannelProfileUpdate, db: Session = Depends(get_db)):
    channel = db.get(Channel, channel_id)
    if channel is None:
        raise api_error(404, "not_found", "Channel not found.")
    profile = db.scalars(select(ChannelProfile).where(ChannelProfile.channel_id == channel.id)).first()
    if profile is None:
        profile = ChannelProfile(id=uuid4(), channel_id=channel.id, capability_status="working")
        db.add(profile)
        db.flush()
    if payload.niche is not None:
        niche = payload.niche.strip()
        if not niche:
            raise api_error(422, "validation_error", "Niche is required.")
        channel.niche = niche
        profile.niche = niche
    if payload.topics is not None:
        profile.topics = [topic.strip() for topic in payload.topics if topic.strip()]
    if payload.tone is not None:
        profile.tone = payload.tone.strip() or None
    profile.capability_status = "working"
    db.commit()
    db.refresh(channel)
    db.refresh(profile)
    return serialize_channel(channel, profile)


@router.post("/channels/{channel_id}/monitor", dependencies=[Depends(require_operator)])
def monitor_channel(channel_id: str, db: Session = Depends(get_db)):
    channel = db.get(Channel, channel_id)
    if channel is None:
        raise api_error(404, "not_found", "Channel not found.")
    if channel.connection_status != "connected":
        raise api_error(409, "conflict", "Reconnect this channel before monitoring its videos.")
    if channel.platform != "youtube":
        raise api_error(501, "not_implemented", "Instagram video monitoring needs official insights after the account is connected.")
    try:
        payload = monitor_channel_videos(db, channel)
    except Exception as exc:
        db.rollback()
        raise api_error(502, "conflict", f"Official channel video monitoring failed: {exc}") from exc
    db.commit()
    return payload


@router.get("/channels/{channel_id}/videos", dependencies=[Depends(require_operator)])
def channel_videos(channel_id: str, db: Session = Depends(get_db)):
    channel = db.get(Channel, channel_id)
    if channel is None:
        raise api_error(404, "not_found", "Channel not found.")
    return {"videos": list_monitored_videos(db, channel.id)}


@router.post("/channels/{channel_id}/refresh-profile", dependencies=[Depends(require_operator)])
def refresh_profile(channel_id: str, db: Session = Depends(get_db)):
    channel = db.get(Channel, channel_id)
    if channel is None:
        raise api_error(404, "not_found", "Channel not found.")
    if channel.platform != "youtube":
        raise api_error(501, "not_implemented", "Instagram profile refresh needs official insights after publish.")
    try:
        payload = youtube_intelligence.refresh_channel_profile(db, channel)
    except Exception as exc:
        raise api_error(502, "conflict", f"Official channel profile refresh failed: {exc}") from exc
    db.commit()
    return payload


@router.post("/channels/{channel_id}/disconnect", dependencies=[Depends(require_operator)])
def disconnect_channel(channel_id: str, db: Session = Depends(get_db)):
    channel = db.get(Channel, channel_id)
    if channel is None:
        raise api_error(404, "not_found", "Channel not found.")
    channel.connection_status = "disconnected"
    channel.permission_status = "revoked"
    db.commit()
    return {"id": str(channel.id), "connection_status": channel.connection_status}
