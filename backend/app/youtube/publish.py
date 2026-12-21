from pathlib import Path

import httpx
from sqlalchemy.orm import Session

from app.config import settings
from app.crypto import decrypt_json, encrypt_json
from app.models import Channel, Render, SocialPlatformAccount
from app.youtube.oauth import refresh_access_token


def _account_tokens(db: Session, channel: Channel) -> dict:
    if not channel.social_platform_account_id:
        raise RuntimeError("Channel is not linked to a Google account.")
    account = db.get(SocialPlatformAccount, channel.social_platform_account_id)
    if account is None or not account.encrypted_token_blob:
        raise RuntimeError("Google account tokens are missing.")
    tokens = decrypt_json(account.encrypted_token_blob)
    if tokens.get("refresh_token"):
        refreshed = refresh_access_token(tokens["refresh_token"], db)
        tokens["access_token"] = refreshed["access_token"]
        account.encrypted_token_blob = encrypt_json(tokens)
        db.flush()
    return tokens


def confirm_video(access_token: str, video_id: str) -> str:
    response = httpx.get(
        "https://www.googleapis.com/youtube/v3/videos",
        params={"part": "status,processingDetails", "id": video_id},
        headers={"Authorization": f"Bearer {access_token}"},
        timeout=20.0,
    )
    response.raise_for_status()
    items = response.json().get("items") or []
    if not items:
        return "processing"
    item = items[0]
    processing = (item.get("processingDetails") or {}).get("processingStatus")
    upload_status = (item.get("status") or {}).get("uploadStatus")
    if processing == "succeeded" or upload_status == "processed":
        return "processed"
    if processing in {"failed", "terminated"} or upload_status in {"failed", "rejected", "deleted"}:
        return "failed"
    return "processing"


def upload_render(db: Session, render: Render, channel: Channel, title: str, description: str) -> dict:
    tokens = _account_tokens(db, channel)
    path = Path(settings.object_store_root) / (render.storage_key or "")
    if not path.exists():
        raise RuntimeError("Render file is missing.")
    metadata = {
        "snippet": {
            "title": title[:100],
            "description": description[:4900],
            "categoryId": "22",
        },
        "status": {"privacyStatus": "private", "selfDeclaredMadeForKids": False},
    }
    init = httpx.post(
        "https://www.googleapis.com/upload/youtube/v3/videos",
        params={"uploadType": "resumable", "part": "snippet,status"},
        headers={
            "Authorization": f"Bearer {tokens['access_token']}",
            "Content-Type": "application/json; charset=UTF-8",
            "X-Upload-Content-Type": "video/mp4",
        },
        json=metadata,
        timeout=30.0,
    )
    init.raise_for_status()
    upload_url = init.headers.get("Location")
    if not upload_url:
        raise RuntimeError("YouTube did not return an upload URL.")
    uploaded = httpx.put(
        upload_url,
        headers={"Authorization": f"Bearer {tokens['access_token']}", "Content-Type": "video/mp4"},
        content=path.read_bytes(),
        timeout=120.0,
    )
    uploaded.raise_for_status()
    payload = uploaded.json()
    video_id = payload.get("id")
    if not video_id:
        raise RuntimeError("YouTube did not confirm a video id.")
    confirmed = confirm_video(tokens["access_token"], video_id)
    return {
        "platform_media_id": video_id,
        "platform_url": f"https://www.youtube.com/watch?v={video_id}",
        "status": confirmed,
    }
