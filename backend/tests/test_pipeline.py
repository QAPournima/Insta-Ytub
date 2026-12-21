from pathlib import Path

from app.config import settings


def _create_text_project(auth_client, title: str, text: str) -> dict:
    project = auth_client.post("/api/v1/projects", json={"title": title}).json()
    auth_client.post(
        f"/api/v1/projects/{project['id']}/assets",
        json={"input_type": "text", "text_content": text},
    )
    return project


def test_text_workflow_writes_sourced_understanding(auth_client):
    project = _create_text_project(
        auth_client,
        "Heat pumps",
        "Heat pumps move heat instead of burning fuel. They can heat and cool a home.",
    )
    run = auth_client.post(f"/api/v1/projects/{project['id']}/workflow-runs").json()
    report = auth_client.get(f"/api/v1/projects/{project['id']}/understanding").json()
    assert report["status"] == "succeeded"
    assert report["capability_status"] == "working"
    assert "Heat pumps" in report["summary"] or "heat" in report["summary"].lower()
    assert report["source_map"]
    fetched = auth_client.get(f"/api/v1/workflow-runs/{run['id']}").json()
    assert fetched["state"] == "awaiting_review"


def test_pipeline_creates_reviewable_render(auth_client):
    project = _create_text_project(auth_client, "Studio test", "Channel intelligence keeps each account separate.")
    auth_client.post(f"/api/v1/projects/{project['id']}/workflow-runs")
    renders = auth_client.get(f"/api/v1/projects/{project['id']}/renders").json()["renders"]
    assert len(renders) >= 1
    render = renders[0]
    video_path = Path(settings.object_store_root) / render["storage_key"]
    assert video_path.exists()
    queue = auth_client.get("/api/v1/review-queue").json()["items"]
    assert len(queue) == 1
    package = auth_client.get(f"/api/v1/renders/{render['id']}/review-package").json()
    assert package["qa_report"]["passed"] is True
    assert package["script"]["body"]


def test_approval_still_required_before_publish(auth_client):
    project = _create_text_project(auth_client, "Approval gate", "Publishing waits for a human.")
    auth_client.post(f"/api/v1/projects/{project['id']}/workflow-runs")
    render_id = auth_client.get(f"/api/v1/projects/{project['id']}/renders").json()["renders"][0]["id"]
    blocked = auth_client.post(f"/api/v1/renders/{render_id}/publish")
    assert blocked.status_code == 409
    approved = auth_client.post(
        f"/api/v1/renders/{render_id}/review-decisions",
        json={"action": "approve", "feedback": "Looks good"},
    )
    assert approved.status_code == 200
    published = auth_client.post(f"/api/v1/renders/{render_id}/publish")
    assert published.status_code == 200
    statuses = {job["status"] for job in published.json()["jobs"]}
    assert "published" not in statuses
