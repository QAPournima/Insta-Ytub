from urllib.parse import urlencode

import httpx
from sqlalchemy.orm import Session

from app.config import settings
from app.crypto import decrypt_text
from app.models import OauthAppCredential

YOUTUBE_SCOPES = [
    "openid",
    "email",
    "profile",
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/youtube.upload",
]
DEFAULT_REDIRECT = "http://127.0.0.1:5173/api/v1/channels/oauth/youtube/callback"


def load_youtube_app(db: Session) -> dict:
    row = db.get(OauthAppCredential, "youtube")
    if row:
        return {
            "client_id": row.client_id,
            "client_secret": decrypt_text(row.encrypted_client_secret),
            "redirect_uri": row.redirect_uri,
        }
    return {
        "client_id": settings.youtube_client_id,
        "client_secret": settings.youtube_client_secret,
        "redirect_uri": DEFAULT_REDIRECT,
    }


def youtube_app_configured(db: Session) -> bool:
    app = load_youtube_app(db)
    return bool(app["client_id"] and app["client_secret"])


def authorize_url(db: Session, state: str) -> str:
    app = load_youtube_app(db)
    query = urlencode(
        {
            "client_id": app["client_id"],
            "redirect_uri": app["redirect_uri"],
            "response_type": "code",
            "scope": " ".join(YOUTUBE_SCOPES),
            "access_type": "offline",
            "prompt": "consent select_account",
            "state": state,
        }
    )
    return f"https://accounts.google.com/o/oauth2/v2/auth?{query}"


def exchange_code(code: str, db: Session | None = None) -> dict:
    from app.db import SessionLocal

    owns = db is None
    session = db or SessionLocal()
    try:
        app = load_youtube_app(session)
        token_response = httpx.post(
            "https://oauth2.googleapis.com/token",
            data={
                "code": code,
                "client_id": app["client_id"],
                "client_secret": app["client_secret"],
                "redirect_uri": app["redirect_uri"],
                "grant_type": "authorization_code",
            },
            timeout=20.0,
        )
        token_response.raise_for_status()
        tokens = token_response.json()
        label = None
        userinfo = httpx.get(
            "https://openidconnect.googleapis.com/v1/userinfo",
            headers={"Authorization": f"Bearer {tokens['access_token']}"},
            timeout=20.0,
        )
        if userinfo.status_code == 200:
            label = userinfo.json().get("email")
        return {
            "access_token": tokens["access_token"],
            "refresh_token": tokens.get("refresh_token"),
            "expires_in": tokens.get("expires_in", 3600),
            "account_label": label,
        }
    finally:
        if owns:
            session.close()


def list_managed_channels(access_token: str) -> list[dict]:
    response = httpx.get(
        "https://www.googleapis.com/youtube/v3/channels",
        params={"part": "snippet", "mine": "true"},
        headers={"Authorization": f"Bearer {access_token}"},
        timeout=20.0,
    )
    response.raise_for_status()
    channels = []
    for item in response.json().get("items", []):
        channels.append(
            {
                "external_channel_id": item["id"],
                "title": item.get("snippet", {}).get("title") or item["id"],
            }
        )
    return channels


def refresh_access_token(refresh_token: str, db: Session) -> dict:
    app = load_youtube_app(db)
    response = httpx.post(
        "https://oauth2.googleapis.com/token",
        data={
            "refresh_token": refresh_token,
            "client_id": app["client_id"],
            "client_secret": app["client_secret"],
            "grant_type": "refresh_token",
        },
        timeout=20.0,
    )
    response.raise_for_status()
    return response.json()
