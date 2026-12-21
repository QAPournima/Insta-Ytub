def test_health_is_public(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["postgres"] == "ok"


def test_projects_require_session(client):
    response = client.get("/api/v1/projects")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthenticated"


def test_create_project_and_text_asset(auth_client):
    project = auth_client.post("/api/v1/projects", json={"title": "AI discussion"}).json()
    asset = auth_client.post(
        f"/api/v1/projects/{project['id']}/assets",
        json={"input_type": "text", "text_content": "Explain transformers simply"},
    )
    assert asset.status_code == 200
    body = asset.json()
    assert body["input_type"] == "text"
    assert body["text_content"] == "Explain transformers simply"


def test_channels_start_empty(auth_client):
    response = auth_client.get("/api/v1/channels")
    assert response.status_code == 200
    assert response.json()["channels"] == []


def test_youtube_oauth_is_honest_when_unconfigured(auth_client):
    response = auth_client.post("/api/v1/channels/oauth/youtube/start")
    assert response.status_code == 501
    assert response.json()["error"]["code"] == "not_implemented"


def test_workflow_runs_text_pipeline(auth_client):
    project = auth_client.post("/api/v1/projects", json={"title": "Heat pumps"}).json()
    auth_client.post(
        f"/api/v1/projects/{project['id']}/assets",
        json={"input_type": "text", "text_content": "How heat pumps work"},
    )
    run = auth_client.post(f"/api/v1/projects/{project['id']}/workflow-runs").json()
    fetched = auth_client.get(f"/api/v1/workflow-runs/{run['id']}").json()
    assert fetched["state"] == "awaiting_review"
    assert fetched["steps"][0]["status"] == "succeeded"
    assert fetched["steps"][0]["capability_status"] == "working"


def test_publish_requires_approval(auth_client):
    response = auth_client.post("/api/v1/renders/00000000-0000-0000-0000-000000000001/publish")
    assert response.status_code in {404, 409}


def test_invite_teammate_is_not_silently_successful(auth_client):
    response = auth_client.post("/api/v1/workspace/invites", json={"email": "teammate@example.com"})
    assert response.status_code == 200
    assert response.json()["email_sent"] is False
    assert response.json()["status"] == "pending"
