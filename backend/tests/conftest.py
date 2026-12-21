import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

os.environ["DATABASE_URL"] = "postgresql+psycopg://studio:studio@localhost:5433/studio_test"
os.environ["REDIS_URL"] = "redis://localhost:6380/0"
os.environ.setdefault("OBJECT_STORE_ROOT", str(Path(__file__).resolve().parent / "tmp-store"))
os.environ.setdefault("OPERATOR_PASSWORD", "change-me")
os.environ.setdefault("CELERY_TASK_ALWAYS_EAGER", "1")
os.environ.setdefault("CORS_ORIGINS", "http://127.0.0.1:5173,http://localhost:5173")
os.environ["LLM_API_KEY"] = ""
os.environ["YOUTUBE_CLIENT_ID"] = ""
os.environ["YOUTUBE_CLIENT_SECRET"] = ""
os.environ["INSTAGRAM_APP_ID"] = ""
os.environ["INSTAGRAM_APP_SECRET"] = ""


@pytest.fixture()
def client():
    from app.db import apply_schema, engine
    from app.main import app
    from sqlalchemy import text

    with engine.begin() as connection:
        connection.execute(text("DROP SCHEMA public CASCADE"))
        connection.execute(text("CREATE SCHEMA public"))
    apply_schema()
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def auth_client(client):
    response = client.post("/api/v1/session", json={"password": "change-me"})
    assert response.status_code == 200
    return client
