from pathlib import Path

_MODEL = None


def _has_audio(path: Path) -> bool:
    import json
    import subprocess

    completed = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "a",
            "-show_entries",
            "stream=codec_type",
            "-of",
            "json",
            str(path),
        ],
        capture_output=True,
        text=True,
    )
    if completed.returncode != 0:
        return False
    payload = json.loads(completed.stdout or "{}")
    return bool(payload.get("streams"))


def transcribe_media(path: Path) -> tuple[str, list[str]]:
    if not _has_audio(path):
        return "", ["No speech transcript is available because the media has no audio track."]
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        return "", ["No speech transcript is available because local transcription is not installed."]

    global _MODEL
    if _MODEL is None:
        _MODEL = WhisperModel("tiny", device="cpu", compute_type="int8")
    segments, _info = _MODEL.transcribe(str(path), vad_filter=True)
    text = " ".join(segment.text.strip() for segment in segments if segment.text.strip()).strip()
    if not text:
        return "", ["No speech transcript is available because no speech was detected."]
    return text, []
