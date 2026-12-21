from pathlib import Path

import httpx
from sqlalchemy.orm import Session

from app.config import settings
from app.crypto import decrypt_json
from app.models import Channel, Render, SocialPlatformAccount


def _account_token(db: Session, channel: Channel) -> str:
    if not channel.social_platform_account_id:
        raise RuntimeError("Instagram account is not linked.")
    account = db.get(SocialPlatformAccount, channel.social_platform_account_id)
    if account is None or not account.encrypted_token_blob:
        raise RuntimeError("Instagram tokens are missing.")
    return decrypt_json(account.encrypted_token_blob)["access_token"]


def upload_render(db: Session, render: Render, channel: Channel, caption: str) -> dict:
    token = _account_token(db, channel)
    path = Path(settings.object_store_root) / (render.storage_key or "")
    if not path.exists():
        raise RuntimeError("Render file is missing.")
    created = httpx.post(
        f"https://graph.facebook.com/v21.0/{channel.external_channel_id}/media",
        data={
            "media_type": "REELS",
            "upload_type": "resumable",
            "caption": caption[:2100],
            "access_token": token,
        },
        timeout=30.0,
    )
    created.raise_for_status()
    payload = created.json()
    container_id = payload.get("id")
    upload_uri = payload.get("uri")
    if not container_id or not upload_uri:
        raise RuntimeError("Instagram did not return a resumable upload container.")
    uploaded = httpx.post(
        upload_uri,
        headers={
            "Authorization": f"OAuth {token}",
            "offset": "0",
            "file_size": str(path.stat().st_size),
        },
        content=path.read_bytes(),
        timeout=120.0,
    )
    uploaded.raise_for_status()
    published = httpx.post(
        f"https://graph.facebook.com/v21.0/{channel.external_channel_id}/media_publish",
        data={"creation_id": container_id, "access_token": token},
        timeout=30.0,
    )
    published.raise_for_status()
    media_id = published.json().get("id")
    if not media_id:
        raise RuntimeError("Instagram did not confirm a media id.")
    status = httpx.get(
        f"https://graph.facebook.com/v21.0/{container_id}",
        params={"fields": "status_code", "access_token": token},
        timeout=20.0,
    )
    status_code = status.json().get("status_code") if status.status_code == 200 else "IN_PROGRESS"
    return {
        "platform_media_id": media_id,
        "platform_url": f"https://www.instagram.com/reel/{media_id}/",
        "status": "processed" if status_code in {"FINISHED", "PUBLISHED"} else "processing",
    }
