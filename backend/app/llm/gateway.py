import json

import httpx
from sqlalchemy.orm import Session

from app.config import settings
from app.crypto import decrypt_text, encrypt_text
from app.db import SessionLocal
from app.models import LlmGatewayConfig


def load_gateway_config(db: Session | None = None) -> dict:
    owns_session = db is None
    session = db or SessionLocal()
    try:
        row = session.get(LlmGatewayConfig, 1)
        api_key = ""
        if row and row.encrypted_api_key:
            api_key = decrypt_text(row.encrypted_api_key)
        elif settings.llm_api_key:
            api_key = settings.llm_api_key
        return {
            "provider": row.provider if row else settings.llm_provider,
            "base_url": (row.base_url if row else settings.llm_base_url).rstrip("/"),
            "model": row.model if row else settings.llm_model,
            "api_key": api_key,
        }
    finally:
        if owns_session:
            session.close()


def gateway_status(db: Session | None = None) -> dict:
    config = load_gateway_config(db)
    return {
        "provider": config["provider"],
        "base_url": config["base_url"],
        "model": config["model"],
        "configured": bool(config["api_key"]),
    }


def save_gateway_config(
    db: Session,
    provider: str | None = None,
    base_url: str | None = None,
    model: str | None = None,
    api_key: str | None = None,
) -> None:
    row = db.get(LlmGatewayConfig, 1)
    if row is None:
        row = LlmGatewayConfig(
            id=1,
            provider="openai",
            base_url="https://api.openai.com/v1",
            model="gpt-4o-mini",
        )
        db.add(row)
    if provider:
        row.provider = provider
    if base_url:
        row.base_url = base_url.rstrip("/")
    if model:
        row.model = model
    if api_key:
        row.encrypted_api_key = encrypt_text(api_key)
    db.flush()


def complete_json(system: str, user: str) -> dict:
    config = load_gateway_config()
    if not config["api_key"]:
        raise RuntimeError("LLM gateway is not configured.")
    response = httpx.post(
        f"{config['base_url']}/chat/completions",
        headers={"Authorization": f"Bearer {config['api_key']}"},
        json={
            "model": config["model"],
            "temperature": 0.2,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        },
        timeout=60.0,
    )
    response.raise_for_status()
    content = response.json()["choices"][0]["message"]["content"]
    return json.loads(content)
