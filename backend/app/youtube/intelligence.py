import httpx
from sqlalchemy.orm import Session

from app.crypto import decrypt_json
from app.models import Channel, ChannelProfile, SocialPlatformAccount
from app.youtube.oauth import refresh_access_token
from app.crypto import encrypt_json


def _token(db: Session, channel: Channel) -> str:
    account = db.get(SocialPlatformAccount, channel.social_platform_account_id) if channel.social_platform_account_id else None
    if account is None or not account.encrypted_token_blob:
        raise RuntimeError("Channel tokens are missing.")
    tokens = decrypt_json(account.encrypted_token_blob)
    if tokens.get("refresh_token"):
        refreshed = refresh_access_token(tokens["refresh_token"], db)
        tokens["access_token"] = refreshed["access_token"]
        account.encrypted_token_blob = encrypt_json(tokens)
        db.flush()
    return tokens["access_token"]


def refresh_channel_profile(db: Session, channel: Channel) -> dict:
    token = _token(db, channel)
    channel_response = httpx.get(
        "https://www.googleapis.com/youtube/v3/channels",
        params={"part": "snippet,statistics,brandingSettings", "id": channel.external_channel_id},
        headers={"Authorization": f"Bearer {token}"},
        timeout=20.0,
    )
    channel_response.raise_for_status()
    items = channel_response.json().get("items") or []
    snippet = items[0].get("snippet", {}) if items else {}
    videos = httpx.get(
        "https://www.googleapis.com/youtube/v3/search",
        params={"part": "snippet", "channelId": channel.external_channel_id, "maxResults": 10, "order": "date", "type": "video"},
        headers={"Authorization": f"Bearer {token}"},
        timeout=20.0,
    )
    titles = []
    if videos.status_code == 200:
        titles = [item.get("snippet", {}).get("title", "") for item in videos.json().get("items", [])]
    keywords = [word for title in titles for word in title.split() if len(word) > 3][:12]
    profile = db.query(ChannelProfile).filter(ChannelProfile.channel_id == channel.id).one_or_none()
    payload = {
        "niche": channel.niche or (profile.niche if profile and profile.niche else None) or snippet.get("title") or channel.title,
        "topics": (profile.topics if profile and profile.topics else titles[:5]),
        "tone": (profile.tone if profile and profile.tone else (snippet.get("description", "")[:180] or "Channel tone pending more official uploads.")),
        "keywords": keywords,
    }
    if profile:
        if not profile.niche:
            profile.niche = payload["niche"]
        if not profile.topics:
            profile.topics = payload["topics"]
        if not profile.tone:
            profile.tone = payload["tone"]
        profile.keywords = payload["keywords"]
        profile.capability_status = "working"
        if not channel.niche:
            channel.niche = payload["niche"]
        db.flush()
    return payload
