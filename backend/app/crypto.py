import base64
import hashlib
import json

from cryptography.fernet import Fernet

from app.config import settings


def _fernet() -> Fernet:
    digest = hashlib.sha256(settings.token_encryption_key.encode()).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_text(value: str) -> bytes:
    return _fernet().encrypt(value.encode())


def decrypt_text(blob: bytes) -> str:
    return _fernet().decrypt(blob).decode()


def encrypt_json(payload: dict) -> bytes:
    return encrypt_text(json.dumps(payload))


def decrypt_json(blob: bytes) -> dict:
    return json.loads(decrypt_text(blob))
