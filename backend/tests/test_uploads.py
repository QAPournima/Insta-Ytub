from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def _pdf_bytes(text: str) -> bytes:
    stream = f"BT /F1 12 Tf 20 100 Td ({text}) Tj ET".encode()
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 200] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    parts = [b"%PDF-1.1\n"]
    offsets = [0]
    for index, obj in enumerate(objects, start=1):
        offsets.append(sum(len(part) for part in parts))
        parts.append(f"{index} 0 obj\n".encode() + obj + b"\nendobj\n")
    xref_at = sum(len(part) for part in parts)
    xref = [b"xref\n0 6\n0000000000 65535 f \n"]
    for offset in offsets[1:]:
        xref.append(f"{offset:010d} 00000 n \n".encode())
    trailer = f"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n{xref_at}\n%%EOF\n".encode()
    return b"".join(parts + xref + [trailer])


def _image_bytes(text: str) -> bytes:
    image = Image.new("RGB", (800, 200), "white")
    draw = ImageDraw.Draw(image)
    font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 36)
    draw.text((20, 70), text, fill="black", font=font)
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def _video_bytes(tmp_path: Path) -> bytes:
    destination = tmp_path / "source.mp4"
    command = [
        "ffmpeg",
        "-y",
        "-f",
        "lavfi",
        "-i",
        "color=c=blue:s=640x360:d=2",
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


def test_duplicate_pipeline_delivery_does_not_fail_a_finished_run(auth_client):
    project = auth_client.post("/api/v1/projects", json={"title": "Idempotent run"}).json()
    auth_client.post(
        f"/api/v1/projects/{project['id']}/assets",
        json={"input_type": "text", "text_content": "A second delivery must not rewrite the first result."},
    )
    run = auth_client.post(f"/api/v1/projects/{project['id']}/workflow-runs").json()
    from uuid import UUID

    from app.db import SessionLocal
    from app.orchestrator import execute_pipeline

    db = SessionLocal()
    try:
        step_id = UUID(run["steps"][0]["id"])
        execute_pipeline(db, step_id)
    finally:
        db.close()
    fetched = auth_client.get(f"/api/v1/workflow-runs/{run['id']}").json()
    assert fetched["state"] == "awaiting_review"
    assert fetched["steps"][0]["status"] == "succeeded"


def test_uploaded_text_file_is_understood_without_channels(auth_client):
    assert auth_client.get("/api/v1/channels").json()["channels"] == []
    project = auth_client.post("/api/v1/projects", json={"title": "Uploaded notes"}).json()
    upload = auth_client.post(
        f"/api/v1/projects/{project['id']}/assets",
        files={"file": ("notes.txt", b"Heat pumps move heat instead of burning fuel.", "text/plain")},
    )
    assert upload.status_code == 200
    assert upload.json()["input_type"] == "document"
    run = auth_client.post(f"/api/v1/projects/{project['id']}/workflow-runs").json()
    report = auth_client.get(f"/api/v1/projects/{project['id']}/understanding").json()
    assert report["status"] == "succeeded"
    assert "Heat pumps move heat" in report["summary"]
    fetched = auth_client.get(f"/api/v1/workflow-runs/{run['id']}").json()
    assert fetched["state"] == "awaiting_review"


def test_uploaded_pdf_text_is_extracted(auth_client):
    project = auth_client.post("/api/v1/projects", json={"title": "PDF source"}).json()
    upload = auth_client.post(
        f"/api/v1/projects/{project['id']}/assets",
        files={"file": ("brief.pdf", _pdf_bytes("Channel intelligence stays isolated."), "application/pdf")},
    )
    assert upload.status_code == 200
    auth_client.post(f"/api/v1/projects/{project['id']}/workflow-runs")
    report = auth_client.get(f"/api/v1/projects/{project['id']}/understanding").json()
    assert "Channel intelligence stays isolated." in report["summary"]
    assert report["source_map"][0]["input_type"] == "document"


def test_uploaded_image_text_is_extracted(auth_client):
    project = auth_client.post("/api/v1/projects", json={"title": "Image source"}).json()
    upload = auth_client.post(
        f"/api/v1/projects/{project['id']}/assets",
        files={"file": ("slide.png", _image_bytes("Keep each account separate"), "image/png")},
    )
    assert upload.status_code == 200
    assert upload.json()["input_type"] == "image"
    auth_client.post(f"/api/v1/projects/{project['id']}/workflow-runs")
    report = auth_client.get(f"/api/v1/projects/{project['id']}/understanding").json()
    assert "Keep each account separate" in report["summary"]


def test_uploaded_video_records_media_facts_without_inventing_speech(auth_client, tmp_path):
    project = auth_client.post("/api/v1/projects", json={"title": "Video source"}).json()
    upload = auth_client.post(
        f"/api/v1/projects/{project['id']}/assets",
        files={"file": ("clip.mp4", _video_bytes(tmp_path), "video/mp4")},
    )
    assert upload.status_code == 200
    assert upload.json()["input_type"] == "video"
    auth_client.post(f"/api/v1/projects/{project['id']}/workflow-runs")
    report = auth_client.get(f"/api/v1/projects/{project['id']}/understanding").json()
    assert report["status"] == "succeeded"
    joined = " ".join(report["key_facts"] + report["missing_context"] + [report["summary"]])
    assert "640x360" in joined or "640×360" in joined
    assert any("transcript" in item.lower() or "speech" in item.lower() for item in report["missing_context"])
    assert "said" not in report["summary"].lower()
