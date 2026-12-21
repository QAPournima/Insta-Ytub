from pathlib import Path

VIDEO_EXT = {".mp4", ".mov", ".mkv", ".webm", ".m4v"}
AUDIO_EXT = {".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg"}
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
DOCUMENT_EXT = {".pdf", ".txt", ".md", ".docx", ".rtf"}
SCRIPT_EXT = {".fountain", ".fdx"}


def detect_input_type(filename: str | None, mime_type: str | None, declared: str | None) -> str:
    if declared in {"video", "audio", "image", "document", "url", "text", "script", "mixed"}:
        return declared
    suffix = Path(filename or "").suffix.lower()
    mime = (mime_type or "").lower()
    if suffix in VIDEO_EXT or mime.startswith("video/"):
        return "video"
    if suffix in AUDIO_EXT or mime.startswith("audio/"):
        return "audio"
    if suffix in IMAGE_EXT or mime.startswith("image/"):
        return "image"
    if suffix in SCRIPT_EXT:
        return "script"
    if suffix in DOCUMENT_EXT or mime in {"application/pdf", "text/plain"}:
        return "document"
    return "document"
