from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.auth import require_operator
from app.config import settings
from app.crypto import encrypt_text
from app.db import get_db
from app.llm.gateway import gateway_status, save_gateway_config
from app.models import AppSettings, OauthAppCredential
from app.instagram.oauth import DEFAULT_REDIRECT as INSTAGRAM_REDIRECT
from app.instagram.oauth import instagram_app_configured, load_instagram_app
from app.youtube.oauth import DEFAULT_REDIRECT, load_youtube_app, youtube_app_configured

router = APIRouter(dependencies=[Depends(require_operator)])


class SettingsUpdate(BaseModel):
    llm_provider: str | None = None
    llm_base_url: str | None = None
    llm_model: str | None = None
    default_aspect_ratios: list[str] | None = None
    llm_api_key: str | None = None
    youtube_client_id: str | None = None
    youtube_client_secret: str | None = None
    youtube_redirect_uri: str | None = None
    instagram_app_id: str | None = None
    instagram_app_secret: str | None = None
    instagram_redirect_uri: str | None = None


@router.get("/settings")
def get_settings(db: Session = Depends(get_db)):
    row = db.get(AppSettings, 1)
    gateway = gateway_status(db)
    youtube = load_youtube_app(db)
    instagram = load_instagram_app(db)
    return {
        "llm_provider": gateway["provider"] or (row.llm_provider if row else settings.llm_provider),
        "llm_base_url": gateway["base_url"],
        "llm_model": gateway["model"],
        "default_aspect_ratios": row.default_aspect_ratios if row else ["9:16", "16:9"],
        "llm_api_key_configured": gateway["configured"],
        "object_store_root": settings.object_store_root,
        "youtube_configured": youtube_app_configured(db),
        "youtube_client_id": youtube["client_id"] or None,
        "youtube_redirect_uri": youtube["redirect_uri"] or DEFAULT_REDIRECT,
        "instagram_configured": instagram_app_configured(db),
        "instagram_app_id": instagram["client_id"] or None,
        "instagram_redirect_uri": instagram["redirect_uri"] or INSTAGRAM_REDIRECT,
        "transcription_available": True,
    }


@router.put("/settings")
def update_settings(payload: SettingsUpdate, db: Session = Depends(get_db)):
    row = db.get(AppSettings, 1)
    if row is None:
        row = AppSettings(id=1, llm_provider="openai", default_aspect_ratios=["9:16", "16:9"])
        db.add(row)
    if payload.llm_provider:
        row.llm_provider = payload.llm_provider
    if payload.default_aspect_ratios:
        row.default_aspect_ratios = payload.default_aspect_ratios
    save_gateway_config(
        db,
        provider=payload.llm_provider,
        base_url=payload.llm_base_url,
        model=payload.llm_model,
        api_key=payload.llm_api_key,
    )
    if payload.youtube_client_id or payload.youtube_client_secret or payload.youtube_redirect_uri:
        current = load_youtube_app(db)
        client_id = payload.youtube_client_id or current["client_id"]
        client_secret = payload.youtube_client_secret or current["client_secret"]
        redirect_uri = payload.youtube_redirect_uri or current["redirect_uri"] or DEFAULT_REDIRECT
        if client_id and client_secret:
            stored = db.get(OauthAppCredential, "youtube")
            if stored is None:
                stored = OauthAppCredential(
                    platform="youtube",
                    client_id=client_id,
                    encrypted_client_secret=encrypt_text(client_secret),
                    redirect_uri=redirect_uri,
                )
                db.add(stored)
            else:
                stored.client_id = client_id
                stored.encrypted_client_secret = encrypt_text(client_secret)
                stored.redirect_uri = redirect_uri
    if payload.instagram_app_id or payload.instagram_app_secret or payload.instagram_redirect_uri:
        current = load_instagram_app(db)
        client_id = payload.instagram_app_id or current["client_id"]
        client_secret = payload.instagram_app_secret or current["client_secret"]
        redirect_uri = payload.instagram_redirect_uri or current["redirect_uri"] or INSTAGRAM_REDIRECT
        if client_id and client_secret:
            stored = db.get(OauthAppCredential, "instagram")
            if stored is None:
                stored = OauthAppCredential(
                    platform="instagram",
                    client_id=client_id,
                    encrypted_client_secret=encrypt_text(client_secret),
                    redirect_uri=redirect_uri,
                )
                db.add(stored)
            else:
                stored.client_id = client_id
                stored.encrypted_client_secret = encrypt_text(client_secret)
                stored.redirect_uri = redirect_uri
    db.commit()
    return get_settings(db)
