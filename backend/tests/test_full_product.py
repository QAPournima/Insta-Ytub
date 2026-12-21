from io import BytesIO
from pathlib import Path
from unittest.mock import patch

from PIL import Image, ImageDraw, ImageFont


def _video_bytes(tmp_path: Path) -> bytes:
    destination = tmp_path / "source.mp4"
    command = [
        "ffmpeg",
        "-y",
        "-f",
        "lavfi",
        "-i",
        "color=c=green:s=640x360:d=2",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        str(destination),
    ]
    import subprocess

    completed = subprocess.run(command, capture_output=True, text=True)
    assert completed.returncode == 0, completed.stderr
    return destination.read_bytes()


def test_workflow_includes_editing_and_audio_modules(auth_client):
    project = auth_client.post("/api/v1/projects", json={"title": "Full modules"}).json()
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
    storyboard = auth_client.get(f"/api/v1/projects/{project['id']}/storyboard").json()
    assert storyboard["status"] == "succeeded"
    assert storyboard["scenes"]


def test_text_idea_produces_narrated_reviewable_video(auth_client):
    project = auth_client.post("/api/v1/projects", json={"title": "Narrated idea"}).json()
    auth_client.post(
        f"/api/v1/projects/{project['id']}/assets",
        json={"input_type": "text", "text_content": "Heat pumps move heat instead of burning fuel."},
    )
    auth_client.post(f"/api/v1/projects/{project['id']}/workflow-runs")
    render = auth_client.get(f"/api/v1/projects/{project['id']}/renders").json()["renders"][0]
    package = auth_client.get(f"/api/v1/renders/{render['id']}/review-package").json()
    assert package["qa_report"]["passed"] is True
    assert package["audio_assets"]
    assert package["licence_records"]
    assert package["licence_records"][0]["commercial_use_allowed"] is True


def test_uploaded_video_is_edited_without_inventing_speech(auth_client, tmp_path):
    project = auth_client.post("/api/v1/projects", json={"title": "Uploaded clip"}).json()
    upload = auth_client.post(
        f"/api/v1/projects/{project['id']}/assets",
        files={"file": ("clip.mp4", _video_bytes(tmp_path), "video/mp4")},
    )
    assert upload.status_code == 200
    auth_client.post(f"/api/v1/projects/{project['id']}/workflow-runs")
    report = auth_client.get(f"/api/v1/projects/{project['id']}/understanding").json()
    assert any("transcript" in item.lower() or "speech" in item.lower() for item in report["missing_context"])
    render = auth_client.get(f"/api/v1/projects/{project['id']}/renders").json()["renders"][0]
    assert render["aspect_ratio"] == "9:16"
    package = auth_client.get(f"/api/v1/renders/{render['id']}/review-package").json()
    assert package["creative_decisions"]


def test_channel_matching_recommends_without_auto_selecting_every_account(auth_client):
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
            return_value=[
                {"external_channel_id": "UC111", "title": "Heat Pump Lab"},
                {"external_channel_id": "UC222", "title": "Travel Daily"},
            ],
        ),
    ):
        auth_client.get(
            f"/api/v1/channels/oauth/youtube/callback?code=auth-code&state={start['state']}",
            follow_redirects=False,
        )
    project = auth_client.post("/api/v1/projects", json={"title": "Heat pumps"}).json()
    auth_client.post(
        f"/api/v1/projects/{project['id']}/assets",
        json={"input_type": "text", "text_content": "Heat pumps move heat instead of burning fuel."},
    )
    auth_client.post(f"/api/v1/projects/{project['id']}/workflow-runs")
    matches = auth_client.get(f"/api/v1/projects/{project['id']}/channel-matches").json()
    titles = {item["title"]: item for item in matches["matches"]}
    assert titles["Heat Pump Lab"]["recommended"] is True
    assert titles["Travel Daily"]["recommended"] is False
    assert matches["selected_channel_ids"] == []
    heat_id = titles["Heat Pump Lab"]["channel_id"]
    selected = auth_client.post(
        f"/api/v1/projects/{project['id']}/channel-selection",
        json={"channel_ids": [heat_id]},
    )
    assert selected.status_code == 200
    renders = auth_client.get(f"/api/v1/projects/{project['id']}/renders").json()["renders"]
    assert any(render.get("channel_id") == heat_id for render in renders)


def test_invite_teammate_records_pending_invite_without_claiming_email_was_sent(auth_client):
    response = auth_client.post("/api/v1/workspace/invites", json={"email": "teammate@example.com"})
    assert response.status_code == 200
    body = response.json()
    assert body["email"] == "teammate@example.com"
    assert body["status"] == "pending"
    assert body["email_sent"] is False
    workspace = auth_client.get("/api/v1/workspace").json()
    assert any(invite["email"] == "teammate@example.com" for invite in workspace["invites"])


def test_instagram_oauth_is_honest_when_unconfigured(auth_client):
    response = auth_client.post("/api/v1/channels/oauth/instagram/start")
    assert response.status_code == 501
    assert response.json()["error"]["code"] == "not_implemented"


def test_instagram_oauth_callback_discovers_professional_accounts(auth_client):
    auth_client.put(
        "/api/v1/settings",
        json={"instagram_app_id": "ig-app", "instagram_app_secret": "ig-secret"},
    )
    start = auth_client.post("/api/v1/channels/oauth/instagram/start")
    assert start.status_code == 200
    assert "facebook.com" in start.json()["authorize_url"]
    with (
        patch(
            "app.instagram.oauth.exchange_code",
            return_value={
                "access_token": "ig-access",
                "expires_in": 3600,
                "account_label": "studio.page",
            },
        ),
        patch(
            "app.instagram.oauth.list_managed_accounts",
            return_value=[{"external_channel_id": "178414", "title": "Studio Reels"}],
        ),
    ):
        callback = auth_client.get(
            f"/api/v1/channels/oauth/instagram/callback?code=auth-code&state={start.json()['state']}",
            follow_redirects=False,
        )
    assert callback.status_code in {200, 302, 307}
    channels = auth_client.get("/api/v1/channels").json()["channels"]
    assert channels[0]["title"] == "Studio Reels"
    assert channels[0]["platform"] == "instagram"
    assert "ig-access" not in str(channels)


def test_analytics_and_intelligence_stay_empty_until_official_data_exists(auth_client):
    overview = auth_client.get("/api/v1/analytics/overview").json()
    assert overview["totals"]["views"] is None
    assert overview["series"] == []
    memory = auth_client.get("/api/v1/intelligence/memory").json()
    assert memory["items"] == []


def test_channel_disconnect_and_profile_refresh(auth_client):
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
        patch(
            "app.youtube.intelligence.refresh_channel_profile",
            return_value={
                "niche": "Education",
                "topics": ["heat pumps"],
                "tone": "plain explainer",
                "keywords": ["heat", "pumps"],
            },
        ),
    ):
        auth_client.get(
            f"/api/v1/channels/oauth/youtube/callback?code=auth-code&state={start['state']}",
            follow_redirects=False,
        )
        channel_id = auth_client.get("/api/v1/channels").json()["channels"][0]["id"]
        refreshed = auth_client.post(f"/api/v1/channels/{channel_id}/refresh-profile")
        assert refreshed.status_code == 200
        assert refreshed.json()["niche"] == "Education"
        disconnected = auth_client.post(f"/api/v1/channels/{channel_id}/disconnect")
        assert disconnected.status_code == 200
    channels = auth_client.get("/api/v1/channels").json()["channels"]
    assert channels[0]["connection_status"] == "disconnected"


def test_operator_can_set_channel_niche(auth_client):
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
            return_value=[{"external_channel_id": "UC123", "title": "Example Channel"}],
        ),
    ):
        auth_client.get(
            f"/api/v1/channels/oauth/youtube/callback?code=auth-code&state={start['state']}",
            follow_redirects=False,
        )
    channel_id = auth_client.get("/api/v1/channels").json()["channels"][0]["id"]
    saved = auth_client.put(
        f"/api/v1/channels/{channel_id}/profile",
        json={
            "niche": "Educational explainers",
            "topics": ["Education", "Tutorials"],
        },
    )
    assert saved.status_code == 200
    channel = auth_client.get("/api/v1/channels").json()["channels"][0]
    assert channel["niche"] == "Educational explainers"
    assert channel["profile"]["topics"] == ["Education", "Tutorials"]


def test_monitor_channel_videos_stores_official_youtube_stats(auth_client):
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
            return_value=[{"external_channel_id": "UC123", "title": "Example Channel"}],
        ),
    ):
        auth_client.get(
            f"/api/v1/channels/oauth/youtube/callback?code=auth-code&state={start['state']}",
            follow_redirects=False,
        )
    channel_id = auth_client.get("/api/v1/channels").json()["channels"][0]["id"]
    empty = auth_client.get("/api/v1/analytics/overview").json()
    assert empty["videos"] == []
    with patch(
        "app.youtube.catalog.list_channel_videos",
        return_value={
            "channel": {
                "subscriber_count": 12,
                "view_count": 340,
                "video_count": 2,
            },
            "videos": [
                {
                    "external_content_id": "vid-old",
                    "title": "QA interview basics",
                    "published_at": "2025-01-02T00:00:00Z",
                    "views": 200,
                    "likes": 10,
                    "comments": 3,
                    "duration": "PT8M",
                    "width": 1920,
                    "height": 1080,
                    "content_format": "video",
                },
                {
                    "external_content_id": "vid-new",
                    "title": "Engineering podcast clip",
                    "published_at": "2026-01-02T00:00:00Z",
                    "views": 140,
                    "likes": 8,
                    "comments": 1,
                    "duration": "PT45S",
                    "width": 1080,
                    "height": 1920,
                    "content_format": "short",
                },
            ],
        },
    ):
        refreshed = auth_client.post(f"/api/v1/channels/{channel_id}/monitor")
    assert refreshed.status_code == 200
    payload = refreshed.json()
    assert payload["captured"] == 2
    overview = auth_client.get("/api/v1/analytics/overview").json()
    assert overview["totals"]["views"] == 340
    assert overview["totals"]["likes"] == 18
    titles = [item["title"] for item in overview["videos"]]
    assert titles == ["Engineering podcast clip", "QA interview basics"]
    videos = auth_client.get(f"/api/v1/channels/{channel_id}/videos").json()["videos"]
    assert videos[0]["views"] == 140
    formats = {item["title"]: item["content_format"] for item in overview["videos"]}
    assert formats["QA interview basics"] == "video"
    assert formats["Engineering podcast clip"] == "short"
    memory = auth_client.get("/api/v1/intelligence/memory").json()
    profile = memory["channel_profiles"][0]
    assert profile["performance"]["video_count"] == 2
    assert "do not prove" in profile["performance"]["causation_notes"]


def test_long_video_can_be_cut_into_numbered_shorts_with_full_video_link(auth_client, tmp_path):
    destination = tmp_path / "long.mp4"
    import subprocess

    completed = subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "color=c=blue:s=640x360:d=4",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(destination),
        ],
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0, completed.stderr
    created = auth_client.post(
        "/api/v1/shorts",
        data={
            "title": "Can AI Replace Software Testers",
            "part_count": "2",
            "full_video_url": "https://www.youtube.com/watch?v=RzhezKZQQ-o",
            "platforms": "youtube,instagram",
        },
        files={"file": ("long.mp4", destination.read_bytes(), "video/mp4")},
    )
    assert created.status_code == 200, created.text
    payload = created.json()
    assert payload["part_count"] == 2
    assert payload["full_video_url"] == "https://www.youtube.com/watch?v=RzhezKZQQ-o"
    assert [clip["part_label"] for clip in payload["clips"]] == ["Part 1 of 2", "Part 2 of 2"]
    assert all(clip["aspect_ratio"] == "9:16" for clip in payload["clips"])
    assert all("Watch the full video" in clip["cta"] for clip in payload["clips"])
    assert all("https://www.youtube.com/watch?v=RzhezKZQQ-o" in clip["cta"] for clip in payload["clips"])
    assert payload["platforms"] == ["youtube", "instagram"]
    first = payload["clips"][0]
    video = auth_client.get(f"/api/v1/renders/{first['render_id']}/file")
    assert video.status_code == 200
    assert video.headers["content-type"].startswith("video/")
    queue = auth_client.get("/api/v1/review-queue").json()
    assert len(queue["items"]) == 2
    assert len(queue["folders"]) == 1
    assert queue["folders"][0]["title"] == "Can AI Replace Software Testers"
    assert queue["folders"][0]["video_count"] == 2
    library = auth_client.get("/api/v1/library").json()
    matching = [folder for folder in library["folders"] if folder["project_id"] == payload["project_id"]]
    assert len(matching) == 1
    assert matching[0]["video_count"] == 2
    assert [video["part_label"] for video in matching[0]["videos"]] == ["Part 1 of 2", "Part 2 of 2"]
    poster = auth_client.get(f"/api/v1/renders/{first['render_id']}/poster")
    assert poster.status_code == 200
    assert poster.headers["content-type"].startswith("image/")


def test_youtube_upload_classification_separates_videos_and_shorts():
    from app.youtube.catalog import classify_youtube_format

    assert classify_youtube_format("PT8M", 1920, 1080) == "video"
    assert classify_youtube_format("PT45S", 1080, 1920) == "short"
    assert classify_youtube_format("PT1M6S", 1080, 1920) == "short"
    assert classify_youtube_format("PT30S", 1920, 1080) == "video"
    assert classify_youtube_format("PT3M20S", 1080, 1920) == "video"


def test_shorts_split_rejects_existing_youtube_shorts(auth_client):
    from unittest.mock import patch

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
            return_value=[{"external_channel_id": "UC123", "title": "Example Channel"}],
        ),
    ):
        auth_client.get(
            f"/api/v1/channels/oauth/youtube/callback?code=auth-code&state={start['state']}",
            follow_redirects=False,
        )
    channel_id = auth_client.get("/api/v1/channels").json()["channels"][0]["id"]
    with patch(
        "app.youtube.catalog.list_channel_videos",
        return_value={
            "channel": {"subscriber_count": 12, "view_count": 340, "video_count": 1},
            "videos": [
                {
                    "external_content_id": "short-1",
                    "title": "Already a Short",
                    "published_at": "2026-01-02T00:00:00Z",
                    "views": 10,
                    "likes": 1,
                    "comments": 0,
                    "duration": "PT45S",
                    "width": 1080,
                    "height": 1920,
                    "content_format": "short",
                }
            ],
        },
    ):
        auth_client.post(f"/api/v1/channels/{channel_id}/monitor")
    video_id = auth_client.get(f"/api/v1/channels/{channel_id}/videos").json()["videos"][0]["id"]
    rejected = auth_client.post("/api/v1/shorts", data={"channel_video_id": video_id, "platforms": "youtube"})
    assert rejected.status_code == 422
    assert "YouTube video" in rejected.json()["error"]["message"]


def test_short_part_count_stays_within_shorts_length():
    from app.shorts import resolved_part_count, suggested_part_count

    assert suggested_part_count(49) == 1
    assert suggested_part_count(66) == 2
    assert suggested_part_count(1101) == 19
    assert resolved_part_count(66, 1) == 2
    assert resolved_part_count(66, 4) == 4
