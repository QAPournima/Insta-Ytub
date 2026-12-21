from unittest.mock import patch


def test_settings_store_llm_gateway_without_returning_secrets(auth_client):
    saved = auth_client.put(
        "/api/v1/settings",
        json={
            "llm_provider": "openai",
            "llm_base_url": "https://api.openai.com/v1",
            "llm_model": "gpt-4o-mini",
            "llm_api_key": "sk-test-secret",
        },
    )
    assert saved.status_code == 200
    body = auth_client.get("/api/v1/settings").json()
    assert body["llm_provider"] == "openai"
    assert body["llm_model"] == "gpt-4o-mini"
    assert body["llm_api_key_configured"] is True
    assert "sk-test-secret" not in str(body)
    assert "llm_api_key" not in body


def test_workflow_records_separate_agent_modules(auth_client):
    project = auth_client.post("/api/v1/projects", json={"title": "Agent modules"}).json()
    auth_client.post(
        f"/api/v1/projects/{project['id']}/assets",
        json={"input_type": "text", "text_content": "Heat pumps move heat instead of burning fuel."},
    )
    run = auth_client.post(f"/api/v1/projects/{project['id']}/workflow-runs").json()
    fetched = auth_client.get(f"/api/v1/workflow-runs/{run['id']}").json()
    names = [step["agent_name"] for step in fetched["steps"]]
    assert names == [
        "input_understanding",
        "research_fact_verification",
        "storytelling_strategy",
        "script_storyboard",
        "video_production",
        "editing_enhancement",
        "audio_voice_music",
        "quality_assurance",
    ]
    assert all(step["status"] == "succeeded" for step in fetched["steps"])


def test_understanding_uses_llm_gateway_when_configured(auth_client):
    auth_client.put(
        "/api/v1/settings",
        json={"llm_api_key": "sk-test-secret", "llm_model": "gpt-4o-mini"},
    )
    project = auth_client.post("/api/v1/projects", json={"title": "LLM understanding"}).json()
    auth_client.post(
        f"/api/v1/projects/{project['id']}/assets",
        json={"input_type": "text", "text_content": "Heat pumps move heat instead of burning fuel."},
    )

    def fake_complete(system: str, user: str) -> dict:
        if "understanding" in system.lower():
            return {
                "subject": "Heat pumps",
                "intended_audience": "Homeowners",
                "summary": "Heat pumps move heat instead of burning fuel.",
                "key_facts": ["Heat pumps move heat instead of burning fuel."],
                "missing_context": [],
            }
        if "story" in system.lower():
            return {
                "subject": "Heat pumps",
                "audience": "Homeowners",
                "angle": "Heat pumps move heat instead of burning fuel.",
                "hook_rationale": "Lead with the source claim.",
                "format": "explainer",
                "takeaway": "Heat pumps move heat instead of burning fuel.",
                "required_facts": ["Heat pumps move heat instead of burning fuel."],
            }
        return {"body": "Heat pumps move heat instead of burning fuel.", "captions_draft": "Heat pumps move heat."}

    with patch("app.llm.gateway.complete_json", side_effect=fake_complete):
        auth_client.post(f"/api/v1/projects/{project['id']}/workflow-runs")
    report = auth_client.get(f"/api/v1/projects/{project['id']}/understanding").json()
    assert report["subject"] == "Heat pumps"
    assert report["intended_audience"] == "Homeowners"
    script = auth_client.get(f"/api/v1/projects/{project['id']}/script").json()
    assert "Heat pumps" in script["body"]


def test_youtube_oauth_start_returns_google_authorize_url(auth_client):
    auth_client.put(
        "/api/v1/settings",
        json={"youtube_client_id": "client-id", "youtube_client_secret": "client-secret"},
    )
    response = auth_client.post("/api/v1/channels/oauth/youtube/start")
    assert response.status_code == 200
    url = response.json()["authorize_url"]
    assert "accounts.google.com" in url
    assert "client-id" in url
    assert "youtube" in url


def test_youtube_oauth_callback_discovers_channels_without_exposing_tokens(auth_client):
    auth_client.put(
        "/api/v1/settings",
        json={"youtube_client_id": "client-id", "youtube_client_secret": "client-secret"},
    )
    start = auth_client.post("/api/v1/channels/oauth/youtube/start").json()
    state = start["state"]

    def fake_exchange(code: str) -> dict:
        assert code == "auth-code"
        return {
            "access_token": "access-token",
            "refresh_token": "refresh-token",
            "expires_in": 3600,
            "account_label": "owner@gmail.com",
        }

    def fake_channels(access_token: str) -> list[dict]:
        assert access_token == "access-token"
        return [{"external_channel_id": "UC123", "title": "Studio Channel"}]

    with (
        patch("app.youtube.oauth.exchange_code", side_effect=fake_exchange),
        patch("app.youtube.oauth.list_managed_channels", side_effect=fake_channels),
    ):
        callback = auth_client.get(
            f"/api/v1/channels/oauth/youtube/callback?code=auth-code&state={state}",
            follow_redirects=False,
        )
    assert callback.status_code in {200, 302, 307}
    channels = auth_client.get("/api/v1/channels").json()["channels"]
    assert len(channels) == 1
    assert channels[0]["title"] == "Studio Channel"
    assert channels[0]["external_channel_id"] == "UC123"
    assert "access-token" not in str(channels)
    assert "refresh-token" not in str(channels)


def test_second_google_account_adds_another_channel(auth_client):
    auth_client.put(
        "/api/v1/settings",
        json={"youtube_client_id": "client-id", "youtube_client_secret": "client-secret"},
    )

    def connect(label: str, channel_id: str, title: str) -> None:
        start = auth_client.post("/api/v1/channels/oauth/youtube/start").json()
        with (
            patch(
                "app.youtube.oauth.exchange_code",
                return_value={
                    "access_token": f"token-{channel_id}",
                    "refresh_token": f"refresh-{channel_id}",
                    "expires_in": 3600,
                    "account_label": label,
                },
            ),
            patch(
                "app.youtube.oauth.list_managed_channels",
                return_value=[{"external_channel_id": channel_id, "title": title}],
            ),
        ):
            auth_client.get(
                f"/api/v1/channels/oauth/youtube/callback?code=auth-code&state={start['state']}",
                follow_redirects=False,
            )

    connect("one@gmail.com", "UC111", "First Channel")
    connect("two@gmail.com", "UC222", "Second Channel")
    channels = auth_client.get("/api/v1/channels").json()["channels"]
    titles = {channel["title"] for channel in channels}
    assert titles == {"First Channel", "Second Channel"}


def test_youtube_publish_marks_published_only_after_api_confirmation(auth_client):
    auth_client.put(
        "/api/v1/settings",
        json={"youtube_client_id": "client-id", "youtube_client_secret": "client-secret"},
    )
    start = auth_client.post("/api/v1/channels/oauth/youtube/start").json()
    with (
        patch(
            "app.youtube.oauth.exchange_code",
            return_value={
                "access_token": "access-token",
                "refresh_token": "refresh-token",
                "expires_in": 3600,
                "account_label": "owner@gmail.com",
            },
        ),
        patch(
            "app.youtube.oauth.list_managed_channels",
            return_value=[{"external_channel_id": "UC123", "title": "Studio Channel"}],
        ),
    ):
        auth_client.get(
            f"/api/v1/channels/oauth/youtube/callback?code=auth-code&state={start['state']}",
            follow_redirects=False,
        )

    project = auth_client.post("/api/v1/projects", json={"title": "Publish gate"}).json()
    auth_client.post(
        f"/api/v1/projects/{project['id']}/assets",
        json={"input_type": "text", "text_content": "Publish only after YouTube confirms the upload."},
    )
    auth_client.post(f"/api/v1/projects/{project['id']}/workflow-runs")
    render_id = auth_client.get(f"/api/v1/projects/{project['id']}/renders").json()["renders"][0]["id"]
    auth_client.post(f"/api/v1/renders/{render_id}/review-decisions", json={"action": "approve"})

    with patch(
        "app.youtube.publish.upload_render",
        return_value={
            "platform_media_id": "yt123",
            "platform_url": "https://www.youtube.com/watch?v=yt123",
            "status": "processed",
        },
    ):
        published = auth_client.post(f"/api/v1/renders/{render_id}/publish")
    assert published.status_code == 200
    youtube_job = next(job for job in published.json()["jobs"] if job["platform"] == "youtube")
    assert youtube_job["status"] == "published"
    assert youtube_job["platform_url"] == "https://www.youtube.com/watch?v=yt123"
    assert "access-token" not in str(published.json())
    assert "refresh-token" not in str(published.json())
