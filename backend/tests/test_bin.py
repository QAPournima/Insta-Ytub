from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID

from app.config import settings
from app.db import SessionLocal
from app.models import Render


def _create_reviewable_render(auth_client) -> dict:
    project = auth_client.post("/api/v1/projects", json={"title": "Bin test video"}).json()
    auth_client.post(
        f"/api/v1/projects/{project['id']}/assets",
        json={"input_type": "text", "text_content": "Keep created videos recoverable for 30 days."},
    )
    auth_client.post(f"/api/v1/projects/{project['id']}/workflow-runs")
    renders = auth_client.get(f"/api/v1/projects/{project['id']}/renders").json()["renders"]
    assert renders
    return renders[0]


def test_created_video_moves_to_bin_and_can_be_restored(auth_client):
    render = _create_reviewable_render(auth_client)
    moved = auth_client.post(f"/api/v1/renders/{render['id']}/bin")
    assert moved.status_code == 200
    assert moved.json()["days_remaining"] == 30

    library = auth_client.get("/api/v1/library").json()["renders"]
    assert all(item["id"] != render["id"] for item in library)
    queue = auth_client.get("/api/v1/review-queue").json()["items"]
    assert all(item["render_id"] != render["id"] for item in queue)

    binned = auth_client.get("/api/v1/bin").json()
    assert binned["retention_days"] == 30
    assert any(item["id"] == render["id"] for item in binned["renders"])

    restored = auth_client.post(f"/api/v1/renders/{render['id']}/restore")
    assert restored.status_code == 200
    library = auth_client.get("/api/v1/library").json()["renders"]
    assert any(item["id"] == render["id"] for item in library)
    assert auth_client.get("/api/v1/bin").json()["renders"] == []


def test_bin_permanently_deletes_after_30_days(auth_client):
    render = _create_reviewable_render(auth_client)
    video_path = Path(settings.object_store_root) / render["storage_key"]
    assert video_path.exists()
    auth_client.post(f"/api/v1/renders/{render['id']}/bin")

    db = SessionLocal()
    try:
        row = db.get(Render, UUID(render["id"]))
        assert row is not None
        row.purge_after = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.commit()
    finally:
        db.close()

    binned = auth_client.get("/api/v1/bin").json()["renders"]
    assert all(item["id"] != render["id"] for item in binned)
    assert auth_client.get(f"/api/v1/renders/{render['id']}/file").status_code == 404
    assert not video_path.exists()
