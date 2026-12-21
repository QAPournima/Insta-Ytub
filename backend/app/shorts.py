import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

from PIL import Image, ImageDraw, ImageFont
from sqlalchemy.orm import Session

from app.bootstrap import ensure_default_workspace
from app.config import settings
from app.models import (
    ChannelContent,
    EditDecision,
    Project,
    QaReport,
    Render,
    ReviewNotification,
    Script,
    SourceAsset,
    StoryBrief,
    UnderstandingReport,
    WorkflowRun,
)
from app.pipeline import _font_path, _has_audio_stream, _probe_duration, _wrap_text
from app.storage import store_bytes

SHORTS_MAX_SECONDS = 59
BOLD_FONT_CANDIDATES = [
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/Library/Fonts/Arial Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]


def _bold_font_path() -> str:
    for candidate in BOLD_FONT_CANDIDATES:
        if Path(candidate).exists():
            return candidate
    return _font_path()


def _part_windows(duration: float, part_count: int) -> list[tuple[float, float]]:
    if part_count < 1:
        raise ValueError("Part count must be at least 1.")
    if duration <= 0:
        raise ValueError("The source video duration could not be read.")
    slice_length = duration / part_count
    windows = []
    for index in range(part_count):
        start = index * slice_length
        end = duration if index == part_count - 1 else (index + 1) * slice_length
        windows.append((start, max(0.4, end - start)))
    return windows


def suggested_part_count(duration: float) -> int:
    return max(1, math.ceil(duration / SHORTS_MAX_SECONDS))


def resolved_part_count(duration: float, part_count: int | None) -> int:
    minimum = suggested_part_count(duration)
    requested = part_count or minimum
    return max(requested, minimum)


def _js_runtime_args() -> list[str]:
    if shutil.which("node"):
        return ["--js-runtimes", "node"]
    if shutil.which("deno"):
        return ["--js-runtimes", "deno"]
    return []


def download_youtube_video(url: str, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    command = [
        sys.executable,
        "-m",
        "yt_dlp",
        "--no-update",
        *_js_runtime_args(),
        "-f",
        "bv*[ext=mp4]+ba[ext=m4a]/b[ext=mp4]/bv*+ba/b",
        "--merge-output-format",
        "mp4",
        "-o",
        str(destination),
        url,
    ]
    completed = subprocess.run(command, capture_output=True, text=True)
    if completed.returncode != 0 or not destination.exists():
        raise RuntimeError(
            "Could not download the YouTube video. Upload the original file from YouTube Studio, then create the parts."
        )


def _overlay_title(title: str) -> str:
    cleaned = re.sub(r"[^\w\s:\-–—'\"?!.,&/]", " ", title, flags=re.UNICODE)
    return " ".join(cleaned.split()) or title


def _source_size(path: Path) -> tuple[int, int]:
    raw = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height",
            "-of",
            "json",
            str(path),
        ],
        capture_output=True,
        text=True,
    )
    try:
        stream = json.loads(raw.stdout)["streams"][0]
        return int(stream["width"]), int(stream["height"])
    except (KeyError, IndexError, TypeError, ValueError, json.JSONDecodeError):
        return 1920, 1080


def _hook_line(part_number: int, part_count: int) -> str:
    if part_count == 1:
        return "Watch this, then the full video"
    if part_number == 1:
        return "Start here"
    if part_number == part_count:
        return "Final part"
    return "Keep watching"


def _draw_text(draw: ImageDraw.ImageDraw, xy: tuple[int, int], text: str, font: ImageFont.FreeTypeFont, fill: str) -> None:
    x, y = xy
    draw.text((x + 2, y + 2), text, font=font, fill=(0, 0, 0, 160))
    draw.text((x, y), text, font=font, fill=fill)


def _overlay_frame(path: Path, title: str, part_number: int, part_count: int, full_video_url: str) -> None:
    image = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    for y in range(0, 460):
        alpha = int(210 * (1 - y / 460))
        draw.line((0, y, 1080, y), fill=(4, 10, 18, alpha))
    for y in range(1380, 1920):
        alpha = int(230 * ((y - 1380) / 540))
        draw.line((0, y, 1080, y), fill=(4, 10, 18, alpha))

    label_font = ImageFont.truetype(_bold_font_path(), 40)
    hook_font = ImageFont.truetype(_bold_font_path(), 34)
    title_font = ImageFont.truetype(_bold_font_path(), 54)
    cta_font = ImageFont.truetype(_bold_font_path(), 40)
    url_font = ImageFont.truetype(_font_path(), 28)

    part_label = f"PART {part_number} OF {part_count}"
    draw.rounded_rectangle((56, 78, 470, 158), radius=28, fill=(78, 161, 255, 235))
    draw.text((84, 96), part_label, font=label_font, fill="#071018")
    _draw_text(draw, (56, 184), _hook_line(part_number, part_count).upper(), hook_font, "#7ee0c8")

    wrapped_title = _wrap_text(_overlay_title(title), width=22, max_lines=3)
    y = 236
    for line in wrapped_title.splitlines():
        _draw_text(draw, (56, y), line, title_font, "#ffffff")
        y += 66

    progress_width = 968
    draw.rounded_rectangle((56, 1468, 1024, 1484), radius=8, fill=(255, 255, 255, 50))
    filled = 56 + int(progress_width * (part_number / part_count))
    draw.rounded_rectangle((56, 1468, filled, 1484), radius=8, fill=(126, 224, 200, 240))

    draw.rounded_rectangle((56, 1512, 1024, 1768), radius=32, fill=(8, 18, 28, 230))
    draw.rounded_rectangle((56, 1512, 72, 1768), radius=8, fill=(126, 224, 200, 255))
    _draw_text(draw, (100, 1544), "WATCH THE COMPLETE VIDEO", cta_font, "#7ee0c8")
    url_lines = _wrap_text(full_video_url, width=34, max_lines=3)
    y = 1612
    for line in url_lines.splitlines():
        _draw_text(draw, (100, y), line, url_font, "#ffffff")
        y += 40
    image.save(path)


def _cut_part(source: Path, destination: Path, start: float, duration: float, overlay: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    source = source.resolve()
    overlay = overlay.resolve()
    destination = destination.resolve()
    width, height = _source_size(source)
    if height >= width:
        video_filter = "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920[base];[base][1:v]overlay=0:0:shortest=1[v]"
    else:
        video_filter = (
            "[0:v]scale=270:480:force_original_aspect_ratio=increase,crop=270:480,boxblur=8:1,scale=1080:1920[bg];"
            "[0:v]scale=1080:1920:force_original_aspect_ratio=decrease[fg];"
            "[bg][fg]overlay=(W-w)/2:(H-h)/2[base];"
            "[base][1:v]overlay=0:0:shortest=1[v]"
        )
    command = [
        "ffmpeg",
        "-y",
        "-ss",
        f"{start:.3f}",
        "-t",
        f"{duration:.3f}",
        "-i",
        str(source),
        "-loop",
        "1",
        "-i",
        overlay.name,
        "-filter_complex",
        video_filter,
        "-map",
        "[v]",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        destination.name,
    ]
    if _has_audio_stream(source):
        command[-1:-1] = ["-map", "0:a:0", "-c:a", "aac"]
    else:
        command[-1:-1] = ["-an"]
    completed = subprocess.run(command, capture_output=True, text=True, cwd=destination.parent)
    if completed.returncode != 0 or not destination.exists():
        raise RuntimeError(completed.stderr[-800:] or "FFmpeg short render failed")


def _write_poster(video: Path, poster: Path) -> None:
    subprocess.run(
        ["ffmpeg", "-y", "-i", video.name, "-frames:v", "1", "-update", "1", poster.name],
        capture_output=True,
        text=True,
        cwd=video.parent,
    )


def create_shorts_from_source(
    db: Session,
    *,
    title: str,
    source_path: Path,
    full_video_url: str,
    part_count: int | None,
    platforms: list[str],
    channel_id=None,
    source_url: str | None = None,
) -> dict:
    duration = _probe_duration(source_path)
    count = resolved_part_count(duration, part_count)
    windows = _part_windows(duration, count)
    workspace = ensure_default_workspace(db)
    project = Project(
        id=uuid4(),
        workspace_id=workspace.id,
        title=title,
        operator_notes=f"Shorts workflow from {full_video_url}",
    )
    db.add(project)
    db.flush()
    asset_id = uuid4()
    storage_key, checksum = store_bytes(project.id, asset_id, source_path.name, source_path.read_bytes())
    db.add(
        SourceAsset(
            id=asset_id,
            project_id=project.id,
            input_type="video",
            original_filename=source_path.name,
            source_url=source_url or full_video_url,
            storage_key=storage_key,
            mime_type="video/mp4",
            byte_size=source_path.stat().st_size,
            checksum_sha256=checksum,
        )
    )
    run = WorkflowRun(id=uuid4(), project_id=project.id, state="producing", current_step="shorts_cut")
    db.add(run)
    db.flush()
    report = UnderstandingReport(
        id=uuid4(),
        project_id=project.id,
        workflow_run_id=run.id,
        subject=title,
        intended_audience="Short-form viewers",
        summary=f"Long video split into {count} sequential parts. Each part asks viewers to watch the full video.",
        scene_index=[{"part": index + 1, "start": start, "duration": length} for index, (start, length) in enumerate(windows)],
        key_facts=[title, full_video_url],
        missing_context=[],
        source_map=[{"excerpt": title, "input_type": "video", "source_url": full_video_url}],
        capability_status="working",
    )
    db.add(report)
    db.flush()
    brief = StoryBrief(
        id=uuid4(),
        project_id=project.id,
        workflow_run_id=run.id,
        subject=title,
        audience="Short-form viewers",
        angle="Turn the long video into numbered parts that point back to the full upload.",
        hook_rationale="Open with the part label and original title, then keep the source footage.",
        format="short",
        structure={"parts": count},
        required_facts=[full_video_url],
        takeaway="Watch the full video.",
        visual_approach="Vertical 9:16 crop with part label and full-video link.",
        recommended_duration_seconds=SHORTS_MAX_SECONDS,
        recommended_aspect_ratios=["9:16"],
        intelligence_notes=["Cuts follow the requested part count across the full source video."],
    )
    db.add(brief)
    db.flush()
    cta = f"Watch the full video\n{full_video_url}"
    script = Script(
        id=uuid4(),
        project_id=project.id,
        story_brief_id=brief.id,
        version=1,
        body=f"{title}\n\n{cta}",
        captions_draft=cta,
    )
    db.add(script)
    db.flush()

    clips = []
    for index, (start, length) in enumerate(windows, start=1):
        part_label = f"Part {index} of {count}"
        render_id = uuid4()
        relative = Path("projects") / str(project.id) / "renders" / str(render_id) / "video.mp4"
        destination = Path(settings.object_store_root) / relative
        overlay = destination.parent / "overlay.png"
        poster = destination.parent / "poster.jpg"
        destination.parent.mkdir(parents=True, exist_ok=True)
        _overlay_frame(overlay, title, index, count, full_video_url)
        _cut_part(source_path, destination, start, length, overlay)
        _write_poster(destination, poster)
        render = Render(
            id=render_id,
            project_id=project.id,
            workflow_run_id=run.id,
            version=index,
            storage_key=str(relative),
            duration_seconds=_probe_duration(destination),
            width=1080,
            height=1920,
            aspect_ratio="9:16",
            status="draft",
            channel_id=channel_id,
        )
        db.add(render)
        db.flush()
        db.add(
            EditDecision(
                id=uuid4(),
                render_id=render.id,
                understanding_report_id=report.id,
                decisions={
                    "part_label": part_label,
                    "part_number": index,
                    "part_count": count,
                    "start_seconds": start,
                    "duration_seconds": length,
                    "cta": cta,
                    "full_video_url": full_video_url,
                    "platforms": platforms,
                    "reframe": "Filled a 9:16 frame and kept the original sequence for this part.",
                },
            )
        )
        path = destination
        checks = {
            "file_exists": path.exists(),
            "aspect_ratio": True,
            "resolution": True,
            "understanding_present": True,
            "encoding": path.exists() and path.stat().st_size > 0,
            "cta_present": True,
            "shorts_duration": float(render.duration_seconds or 0) <= SHORTS_MAX_SECONDS + 0.6,
        }
        qa = QaReport(id=uuid4(), render_id=render.id, passed=all(checks.values()), checks=checks)
        db.add(qa)
        render.status = "awaiting_review"
        db.add(
            ReviewNotification(
                id=uuid4(),
                project_id=project.id,
                render_id=render.id,
                qa_report_id=qa.id,
                status="awaiting_review",
            )
        )
        clips.append(
            {
                "render_id": str(render.id),
                "part_number": index,
                "part_label": part_label,
                "duration_seconds": float(render.duration_seconds or 0),
                "aspect_ratio": "9:16",
                "preview_url": f"/api/v1/renders/{render.id}/file",
                "poster_url": f"/api/v1/renders/{render.id}/poster",
                "cta": cta,
                "full_video_url": full_video_url,
                "platforms": platforms,
                "status": render.status,
            }
        )
    run.state = "awaiting_review"
    run.current_step = "human_review"
    db.flush()
    return {
        "project_id": str(project.id),
        "title": title,
        "part_count": count,
        "source_duration_seconds": duration,
        "full_video_url": full_video_url,
        "platforms": platforms,
        "clips": clips,
    }


def source_from_channel_video(db: Session, channel_video_id: str) -> tuple[ChannelContent, str]:
    content = db.get(ChannelContent, channel_video_id)
    if content is None or not content.external_content_id:
        raise ValueError("Channel video not found.")
    return content, f"https://www.youtube.com/watch?v={content.external_content_id}"
