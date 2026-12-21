from urllib.parse import urlencode

import httpx
from sqlalchemy.orm import Session

from app.config import settings
from app.crypto import decrypt_text
from app.models import OauthAppCredential

INSTAGRAM_SCOPES = [
    "instagram_basic",
    "instagram_content_publish",
    "instagram_manage_insights",
    "pages_show_list",
    "pages_read_engagement",
]
DEFAULT_REDIRECT = "http://127.0.0.1:5173/api/v1/channels/oauth/instagram/callback"


def load_instagram_app(db: Session) -> dict:
    row = db.get(OauthAppCredential, "instagram")
    if row:
        return {
            "client_id": row.client_id,
            "client_secret": decrypt_text(row.encrypted_client_secret),
            "redirect_uri": row.redirect_uri,
        }
    return {
        "client_id": settings.instagram_app_id,
        "client_secret": settings.instagram_app_secret,
        "redirect_uri": DEFAULT_REDIRECT,
    }


def instagram_app_configured(db: Session) -> bool:
    app = load_instagram_app(db)
    return bool(app["client_id"] and app["client_secret"])


def authorize_url(db: Session, state: str) -> str:
    app = load_instagram_app(db)
    query = urlencode(
        {
            "client_id": app["client_id"],
            "redirect_uri": app["redirect_uri"],
            "response_type": "code",
            "scope": ",".join(INSTAGRAM_SCOPES),
            "state": state,
        }
    )
    return f"https://www.facebook.com/v21.0/dialog/oauth?{query}"


def exchange_code(code: str, db: Session | None = None) -> dict:
    from app.db import SessionLocal

    owns = db is None
    session = db or SessionLocal()
    try:
        app = load_instagram_app(session)
        token_response = httpx.get(
            "https://graph.facebook.com/v21.0/oauth/access_token",
            params={
                "client_id": app["client_id"],
                "client_secret": app["client_secret"],
                "redirect_uri": app["redirect_uri"],
                "code": code,
            },
            timeout=20.0,
        )
        token_response.raise_for_status()
        tokens = token_response.json()
        label = None
        me = httpx.get(
            "https://graph.facebook.com/v21.0/me",
            params={"fields": "id,name", "access_token": tokens["access_token"]},
            timeout=20.0,
        )
        if me.status_code == 200:
            label = me.json().get("name")
        return {
            "access_token": tokens["access_token"],
            "refresh_token": None,
            "expires_in": tokens.get("expires_in", 3600),
            "account_label": label,
        }
    finally:
        if owns:
            session.close()


def list_managed_accounts(access_token: str) -> list[dict]:
    response = httpx.get(
        "https://graph.facebook.com/v21.0/me/accounts",
        params={
            "fields": "name,instagram_business_account{id,username,name}",
            "access_token": access_token,
        },
        timeout=20.0,
    )
    response.raise_for_status()
    accounts = []
    for page in response.json().get("data", []):
        ig = page.get("instagram_business_account") or {}
        if not ig.get("id"):
            continue
        accounts.append(
            {
                "external_channel_id": ig["id"],
                "title": ig.get("name") or ig.get("username") or page.get("name") or ig["id"],
            }
        )
    return accounts
