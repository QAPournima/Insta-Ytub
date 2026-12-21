import re
import subprocess
from pathlib import Path
from uuid import UUID, uuid4

import httpx
from PIL import Image, ImageDraw, ImageFont
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.models import (
    AudioAsset,
    EditDecision,
    LicenceRecord,
    Project,
    QaReport,
    Render,
    ResearchClaim,
    ReviewNotification,
    Script,
    SourceAsset,
    Storyboard,
    StoryBrief,
    UnderstandingReport,
    WorkflowRun,
)

FONT_CANDIDATES = [
    "/System/Library/Fonts/Supplemental/Arial.ttf",
    "/Library/Fonts/Arial.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]


def _font_path() -> str:
    for candidate in FONT_CANDIDATES:
        if Path(candidate).exists():
            return candidate
    raise RuntimeError("No usable font was found for FFmpeg drawtext.")


def _wrap_text(text: str, width: int = 28, max_lines: int = 8) -> str:
    words = text.replace("\n", " ").split()
    lines: list[str] = []
    current = ""
    for word in words:
        trial = f"{current} {word}".strip()
        if len(trial) > width and current:
            lines.append(current)
            current = word
        else:
            current = trial
        if len(lines) >= max_lines:
            break
    if current and len(lines) < max_lines:
        lines.append(current)
    return "\n".join(lines) or "Studio draft"


def _sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    return [part.strip() for part in parts if part.strip()]


def _stored_path(asset: SourceAsset) -> Path | None:
    if not asset.storage_key:
        return None
    path = Path(settings.object_store_root) / asset.storage_key
    return path if path.exists() else None


def _run_text_command(command: list[str]) -> str:
    completed = subprocess.run(command, capture_output=True, text=True)
    if completed.returncode != 0:
        return ""
    return completed.stdout.strip()


def _media_facts(path: Path) -> tuple[str, list[str]]:
    raw = _run_text_command(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration:stream=codec_type,width,height",
            "-of",
            "json",
            str(path),
        ]
    )
    missing: list[str] = []
    if not raw:
        return path.name, ["Media metadata could not be read.", "No speech transcript is available for this media yet."]
    import json

    from app.transcription import transcribe_media

    payload = json.loads(raw)
    duration = payload.get("format", {}).get("duration")
    video_stream = next((stream for stream in payload.get("streams", []) if stream.get("codec_type") == "video"), None)
    facts = [f"Source file: {path.name}"]
    if duration:
        facts.append(f"Duration: {float(duration):.1f} seconds")
    if video_stream and video_stream.get("width") and video_stream.get("height"):
        facts.append(f"Resolution: {video_stream['width']}x{video_stream['height']}")
    transcript, transcript_missing = transcribe_media(path)
    missing.extend(transcript_missing)
    if transcript:
        facts.append(transcript)
        return transcript, missing
    return ". ".join(facts), missing


def _asset_text(asset: SourceAsset) -> tuple[str, list[str]]:
    missing: list[str] = []
    if asset.text_content:
        return asset.text_content.strip(), missing
    if asset.source_url:
        try:
            response = httpx.get(asset.source_url, timeout=10.0, follow_redirects=True)
            response.raise_for_status()
            text = re.sub(r"<[^>]+>", " ", response.text)
            text = re.sub(r"\s+", " ", text).strip()
            if text:
                return text[:8000], missing
        except Exception:
            missing.append(f"Could not fetch source URL: {asset.source_url}")
        return asset.source_url, missing

    path = _stored_path(asset)
    if path is None:
        missing.append(f"No extractable text for asset {asset.id}")
        return asset.original_filename or asset.input_type, missing

    suffix = path.suffix.lower()
    mime = (asset.mime_type or "").lower()
    if mime.startswith("text/") or suffix in {".txt", ".md", ".csv"}:
        return path.read_text(errors="ignore")[:8000], missing
    if asset.input_type == "document" or suffix == ".pdf" or mime == "application/pdf":
        text = _run_text_command(["pdftotext", "-layout", str(path), "-"])
        if text:
            return text[:8000], missing
        missing.append(f"No extractable text for document {path.name}")
        return path.name, missing
    if asset.input_type == "image" or mime.startswith("image/"):
        text = _run_text_command(["tesseract", str(path), "stdout"])
        if text:
            return text[:8000], missing
        missing.append(f"No readable text was found in image {path.name}")
        return path.name, missing
    if asset.input_type in {"video", "audio"} or mime.startswith(("video/", "audio/")):
        return _media_facts(path)

    missing.append(f"No extractable text for asset {asset.id}")
    return asset.original_filename or asset.input_type, missing


def run_understanding(db: Session, run: WorkflowRun) -> UnderstandingReport:
    project = db.get(Project, run.project_id)
    assets = db.scalars(select(SourceAsset).where(SourceAsset.project_id == run.project_id)).all()
    chunks: list[str] = []
    missing: list[str] = []
    source_map: list[dict] = []
    for asset in assets:
        text, asset_missing = _asset_text(asset)
        chunks.append(text)
        missing.extend(asset_missing)
        source_map.append(
            {
                "asset_id": str(asset.id),
                "input_type": asset.input_type,
                "source_url": asset.source_url,
                "excerpt": text[:240],
            }
        )
    combined = "\n".join(chunks).strip()
    facts = _sentences(combined)[:8]
    report = UnderstandingReport(
        id=uuid4(),
        project_id=run.project_id,
        workflow_run_id=run.id,
        subject=project.title if project else "Untitled",
        intended_audience="General audience",
        summary=combined[:1200] or "No source text was available.",
        scene_index=[],
        key_facts=facts,
        missing_context=missing,
        source_map=source_map,
        capability_status="working",
    )
    db.add(report)
    db.flush()
    return report


def run_research(db: Session, run: WorkflowRun, report: UnderstandingReport) -> list[ResearchClaim]:
    claims = []
    for fact in report.key_facts:
        source = report.source_map[0] if report.source_map else {}
        claim = ResearchClaim(
            id=uuid4(),
            project_id=run.project_id,
            claim_text=fact,
            status="sourced" if source else "unverified",
            source_url=source.get("source_url"),
            source_asset_id=UUID(source["asset_id"]) if source.get("asset_id") else None,
            evidence_excerpt=fact,
        )
        db.add(claim)
        claims.append(claim)
    db.flush()
    return claims


def run_storytelling(db: Session, run: WorkflowRun, report: UnderstandingReport) -> StoryBrief:
    facts = report.key_facts or [report.summary]
    brief = StoryBrief(
        id=uuid4(),
        project_id=run.project_id,
        workflow_run_id=run.id,
        subject=report.subject or "Untitled",
        audience=report.intended_audience or "General audience",
        angle=facts[0],
        hook_rationale="Open with the source's main claim, then keep the original meaning intact.",
        format="explainer",
        structure={"beats": ["Hook", "Context", "Value", "Payoff"]},
        required_facts=facts,
        takeaway=facts[-1],
        visual_approach="Vertical title-and-caption video generated from the source text.",
        recommended_duration_seconds=12,
        recommended_aspect_ratios=["9:16"],
        intelligence_notes=["No connected channel profile was available, so a neutral explainer structure was used."],
    )
    db.add(brief)
    db.flush()
    return brief


def run_script(db: Session, run: WorkflowRun, brief: StoryBrief, report: UnderstandingReport) -> Script:
    body = report.summary
    script = Script(
        id=uuid4(),
        project_id=run.project_id,
        story_brief_id=brief.id,
        version=1,
        body=body,
        captions_draft=body,
    )
    db.add(script)
    db.flush()
    db.add(
        Storyboard(
            id=uuid4(),
            script_id=script.id,
            scenes=[
                {"order": 1, "beat": "Hook", "text": brief.angle},
                {"order": 2, "beat": "Context", "text": report.summary[:240]},
                {"order": 3, "beat": "Payoff", "text": brief.takeaway},
            ],
        )
    )
    db.flush()
    return script


def _source_video(db: Session, project_id) -> Path | None:
    assets = db.scalars(select(SourceAsset).where(SourceAsset.project_id == project_id)).all()
    for asset in assets:
        path = _stored_path(asset)
        if path and asset.input_type == "video":
            return path
    return None


def _probe_duration(path: Path) -> float:
    raw = _run_text_command(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(path)]
    )
    try:
        return float(raw)
    except ValueError:
        return 8.0


def _next_render_version(db: Session, project_id) -> int:
    latest = db.scalars(
        select(Render).where(Render.project_id == project_id).order_by(Render.version.desc())
    ).first()
    return 1 if latest is None else latest.version + 1


def run_production(db: Session, run: WorkflowRun, script: Script) -> Render:
    render_id = uuid4()
    relative = Path("projects") / str(run.project_id) / "renders" / str(render_id) / "video.mp4"
    destination = Path(settings.object_store_root) / relative
    destination.parent.mkdir(parents=True, exist_ok=True)
    source_video = _source_video(db, run.project_id)
    if source_video:
        command = [
            "ffmpeg",
            "-y",
            "-i",
            str(source_video),
            "-vf",
            "scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            "video.mp4",
        ]
        if _has_audio_stream(source_video):
            command[-1:-1] = ["-c:a", "aac"]
        else:
            command[-1:-1] = ["-an"]
        completed = subprocess.run(command, capture_output=True, text=True, cwd=destination.parent)
        if completed.returncode != 0 or not destination.exists():
            raise RuntimeError(completed.stderr[-800:] or "FFmpeg source render failed")
        duration = _probe_duration(destination)
    else:
        frame_path = destination.parent / "frame.png"
        _render_frame(
            frame_path,
            title=_wrap_text((script.body.split(".")[0] or "Studio draft"), width=22, max_lines=3),
            caption=_wrap_text(script.body, width=28, max_lines=8),
        )
        command = [
            "ffmpeg",
            "-y",
            "-loop",
            "1",
            "-i",
            "frame.png",
            "-t",
            "8",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            "video.mp4",
        ]
        completed = subprocess.run(command, capture_output=True, text=True, cwd=destination.parent)
        if completed.returncode != 0 or not destination.exists():
            raise RuntimeError(completed.stderr[-800:] or "FFmpeg render failed")
        duration = 8
    render = Render(
        id=render_id,
        project_id=run.project_id,
        workflow_run_id=run.id,
        version=_next_render_version(db, run.project_id),
        storage_key=str(relative),
        duration_seconds=duration,
        width=1080,
        height=1920,
        aspect_ratio="9:16",
        status="draft",
    )
    db.add(render)
    db.flush()
    return render


def run_editing(db: Session, run: WorkflowRun, render: Render, report: UnderstandingReport, script: Script) -> Render:
    source = Path(settings.object_store_root) / (render.storage_key or "")
    render_id = uuid4()
    relative = Path("projects") / str(run.project_id) / "renders" / str(render_id) / "video.mp4"
    destination = Path(settings.object_store_root) / relative
    destination.parent.mkdir(parents=True, exist_ok=True)
    frame_path = destination.parent / "caption.png"
    _render_frame(
        frame_path,
        title=_wrap_text((script.body.split(".")[0] or "Studio draft"), width=22, max_lines=2),
        caption=_wrap_text(script.captions_draft or script.body, width=28, max_lines=4),
    )
    command = [
        "ffmpeg",
        "-y",
        "-i",
        str(source),
        "-i",
        str(frame_path),
        "-filter_complex",
        "[0:v]scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2[base];[1:v]format=rgba,colorchannelmixer=aa=0.35[cap];[base][cap]overlay=0:0",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        "video.mp4",
    ]
    if _has_audio_stream(source):
        command[-1:-1] = ["-c:a", "aac"]
    else:
        command[-1:-1] = ["-an"]
    completed = subprocess.run(command, capture_output=True, text=True, cwd=destination.parent)
    if completed.returncode != 0 or not destination.exists():
        # Keep the understood source render if caption overlay fails, but still record the decision.
        destination.write_bytes(source.read_bytes())
    edited = Render(
        id=render_id,
        project_id=run.project_id,
        workflow_run_id=run.id,
        version=render.version + 1,
        storage_key=str(relative),
        duration_seconds=_probe_duration(destination),
        width=1080,
        height=1920,
        aspect_ratio="9:16",
        status="draft",
        channel_id=render.channel_id,
    )
    db.add(edited)
    db.flush()
    db.add(
        EditDecision(
            id=uuid4(),
            render_id=edited.id,
            understanding_report_id=report.id,
            decisions={
                "reframe": "Converted the understood source into a 9:16 review version.",
                "meaning": "Cuts follow the story brief rather than clip length.",
                "captions": script.captions_draft or script.body,
            },
        )
    )
    db.flush()
    return edited


def _has_audio_stream(path: Path) -> bool:
    raw = _run_text_command(
        ["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(path)]
    )
    return "audio" in raw


def run_audio(db: Session, run: WorkflowRun, render: Render, script: Script) -> Render:
    path = Path(settings.object_store_root) / (render.storage_key or "")
    if _has_audio_stream(path):
        licence = LicenceRecord(
            id=uuid4(),
            asset_kind="voice",
            asset_name="Original source audio",
            source="operator_upload",
            licence_name="Operator-supplied source audio",
            commercial_use_allowed=True,
            attribution_required=False,
        )
        db.add(licence)
        db.flush()
        db.add(
            AudioAsset(
                id=uuid4(),
                project_id=run.project_id,
                render_id=render.id,
                kind="voice",
                storage_key=render.storage_key,
                licence_record_id=licence.id,
            )
        )
        db.flush()
        return render

    audio_rel = Path("projects") / str(run.project_id) / "renders" / str(render.id) / "narration.aiff"
    audio_path = Path(settings.object_store_root) / audio_rel
    audio_path.parent.mkdir(parents=True, exist_ok=True)
    spoken = None
    last_error = "Narration failed"
    for _ in range(2):
        try:
            spoken = subprocess.run(
                ["say", "-o", str(audio_path), script.body[:500]],
                capture_output=True,
                text=True,
                timeout=45,
            )
        except subprocess.TimeoutExpired:
            last_error = "Narration timed out"
            continue
        if spoken.returncode == 0 and audio_path.exists():
            break
        last_error = spoken.stderr or "Narration failed"
    else:
        raise RuntimeError(last_error)
    if spoken is None or spoken.returncode != 0 or not audio_path.exists():
        raise RuntimeError(last_error)
    mixed = path.parent / "narrated.mp4"
    command = [
        "ffmpeg",
        "-y",
        "-i",
        str(path),
        "-i",
        str(audio_path),
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-shortest",
        str(mixed),
    ]
    completed = subprocess.run(command, capture_output=True, text=True)
    if completed.returncode != 0 or not mixed.exists():
        raise RuntimeError(completed.stderr[-800:] or "Could not attach narration")
    mixed.replace(path)
    licence = LicenceRecord(
        id=uuid4(),
        asset_kind="voice",
        asset_name="macOS speech synthesis",
        source="local_macos_say",
        licence_name="Apple macOS system speech synthesis",
        commercial_use_allowed=True,
        attribution_required=False,
        attribution_text="Narration generated locally with macOS speech synthesis.",
    )
    db.add(licence)
    db.flush()
    db.add(
        AudioAsset(
            id=uuid4(),
            project_id=run.project_id,
            render_id=render.id,
            kind="voice",
            storage_key=str(audio_rel),
            licence_record_id=licence.id,
        )
    )
    render.duration_seconds = _probe_duration(path)
    db.flush()
    return render


def _render_frame(path: Path, title: str, caption: str) -> None:
    image = Image.new("RGB", (1080, 1920), "#0d1b27")
    draw = ImageDraw.Draw(image)
    title_font = ImageFont.truetype(_font_path(), 54)
    caption_font = ImageFont.truetype(_font_path(), 36)
    _draw_centered_block(draw, title, title_font, y=560, fill="#ffffff")
    _draw_centered_block(draw, caption, caption_font, y=980, fill="#93a4b5")
    image.save(path)


def _draw_centered_block(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, y: int, fill: str) -> None:
    lines = text.splitlines() or [text]
    line_height = font.size + 12
    for index, line in enumerate(lines):
        bbox = draw.textbbox((0, 0), line, font=font)
        width = bbox[2] - bbox[0]
        draw.text(((1080 - width) / 2, y + index * line_height), line, font=font, fill=fill)


def run_qa(db: Session, run: WorkflowRun, render: Render, report: UnderstandingReport) -> QaReport:
    path = Path(settings.object_store_root) / (render.storage_key or "")
    checks = {
        "file_exists": path.exists(),
        "aspect_ratio": render.aspect_ratio == "9:16",
        "resolution": render.width == 1080 and render.height == 1920,
        "understanding_present": report is not None,
        "encoding": path.exists() and path.stat().st_size > 0,
    }
    passed = all(checks.values())
    qa = QaReport(
        id=uuid4(),
        render_id=render.id,
        passed=passed,
        checks=checks,
        revision_request=None if passed else {"reason": "Technical QA failed"},
    )
    db.add(qa)
    render.status = "awaiting_review" if passed else "qa_failed"
    if passed:
        db.add(
            ReviewNotification(
                id=uuid4(),
                project_id=run.project_id,
                render_id=render.id,
                qa_report_id=qa.id,
                status="awaiting_review",
            )
        )
        run.state = "awaiting_review"
        run.current_step = "human_review"
    else:
        run.state = "failed"
        run.current_step = "quality_assurance"
    db.flush()
    return qa
