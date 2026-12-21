import re

import httpx
from sqlalchemy.orm import Session

from app.models import Channel
from app.youtube.intelligence import _token

MAX_VIDEOS = 200
SHORTS_MAX_SECONDS = 180


def duration_seconds(value: str | None) -> float | None:
    if not value:
        return None
    match = re.fullmatch(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", value)
    if not match:
        return None
    hours, minutes, seconds = (int(part) if part else 0 for part in match.groups())
    return float(hours * 3600 + minutes * 60 + seconds)


def classify_youtube_format(duration: str | None, width: int | None, height: int | None) -> str:
    seconds = duration_seconds(duration)
    if seconds is not None and seconds > SHORTS_MAX_SECONDS:
        return "video"
    if width and height and height >= width and (seconds is None or seconds <= SHORTS_MAX_SECONDS):
        return "short"
    if width and height and width > height:
        return "video"
    if seconds is not None and seconds <= 60:
        return "short"
    return "video"


def _oembed_shorts_size(video_id: str) -> tuple[int | None, int | None]:
    try:
        response = httpx.get(
            "https://www.youtube.com/oembed",
            params={"url": f"https://www.youtube.com/shorts/{video_id}", "format": "json"},
            timeout=10.0,
        )
        if response.status_code != 200:
            return None, None
        payload = response.json()
        width = payload.get("width")
        height = payload.get("height")
        return (int(width) if width else None, int(height) if height else None)
    except (httpx.HTTPError, TypeError, ValueError):
        return None, None


def _int(value) -> int | None:
    if value is None or value == "":
        return None
    return int(value)


def list_channel_videos(db: Session, channel: Channel) -> dict:
    token = _token(db, channel)
    headers = {"Authorization": f"Bearer {token}"}
    channel_response = httpx.get(
        "https://www.googleapis.com/youtube/v3/channels",
        params={"part": "contentDetails,statistics", "id": channel.external_channel_id},
        headers=headers,
        timeout=20.0,
    )
    channel_response.raise_for_status()
    items = channel_response.json().get("items") or []
    if not items:
        return {"channel": {}, "videos": []}
    statistics = items[0].get("statistics") or {}
    uploads = ((items[0].get("contentDetails") or {}).get("relatedPlaylists") or {}).get("uploads")
    video_ids: list[str] = []
    page_token = None
    while uploads and len(video_ids) < MAX_VIDEOS:
        params = {"part": "contentDetails", "playlistId": uploads, "maxResults": 50}
        if page_token:
            params["pageToken"] = page_token
        playlist_response = httpx.get(
            "https://www.googleapis.com/youtube/v3/playlistItems",
            params=params,
            headers=headers,
            timeout=20.0,
        )
        playlist_response.raise_for_status()
        payload = playlist_response.json()
        for item in payload.get("items") or []:
            video_id = (item.get("contentDetails") or {}).get("videoId")
            if video_id:
                video_ids.append(video_id)
            if len(video_ids) >= MAX_VIDEOS:
                break
        page_token = payload.get("nextPageToken")
        if not page_token:
            break

    videos = []
    for index in range(0, len(video_ids), 50):
        batch = video_ids[index : index + 50]
        videos_response = httpx.get(
            "https://www.googleapis.com/youtube/v3/videos",
            params={"part": "snippet,statistics,contentDetails", "id": ",".join(batch)},
            headers=headers,
            timeout=20.0,
        )
        videos_response.raise_for_status()
        for item in videos_response.json().get("items") or []:
            snippet = item.get("snippet") or {}
            stats = item.get("statistics") or {}
            duration = (item.get("contentDetails") or {}).get("duration")
            width, height = _oembed_shorts_size(item["id"])
            videos.append(
                {
                    "external_content_id": item["id"],
                    "title": snippet.get("title") or item["id"],
                    "published_at": snippet.get("publishedAt"),
                    "views": _int(stats.get("viewCount")),
                    "likes": _int(stats.get("likeCount")),
                    "comments": _int(stats.get("commentCount")),
                    "duration": duration,
                    "width": width,
                    "height": height,
                    "content_format": classify_youtube_format(duration, width, height),
                    "raw": item,
                }
            )
    return {
        "channel": {
            "subscriber_count": _int(statistics.get("subscriberCount")),
            "view_count": _int(statistics.get("viewCount")),
            "video_count": _int(statistics.get("videoCount")),
        },
        "videos": videos,
    }
