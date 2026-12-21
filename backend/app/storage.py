import hashlib
from pathlib import Path
from uuid import UUID

from app.config import settings


def store_bytes(project_id: UUID, asset_id: UUID, filename: str, data: bytes) -> tuple[str, str]:
    root = Path(settings.object_store_root)
    relative = Path("projects") / str(project_id) / "sources" / str(asset_id) / (filename or "original")
    destination = root / relative
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(data)
    checksum = hashlib.sha256(data).hexdigest()
    return str(relative), checksum
