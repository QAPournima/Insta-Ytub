from fastapi import FastAPI, Request
from fastapi.exceptions import HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from redis import Redis
from sqlalchemy import text

from app.config import settings
from app.db import SessionLocal, apply_schema, engine
from app.orchestrator import recover_unfinished_runs
from app.bootstrap import ensure_default_workspace
from app.bin import purge_expired_renders
from app.routers import analytics, channels, library, projects, publishing, review, session, settings as settings_router, shorts, workflow, workspace

app = FastAPI(title="Autonomous AI Video Studio")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in settings.cors_origins.split(",") if origin.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    if isinstance(exc.detail, dict) and "code" in exc.detail:
        return JSONResponse(status_code=exc.status_code, content={"error": exc.detail})
    return JSONResponse(status_code=exc.status_code, content={"error": {"code": "http_error", "message": str(exc.detail)}})


@app.on_event("startup")
def on_startup():
    apply_schema()
    db = SessionLocal()
    try:
        ensure_default_workspace(db)
        recover_unfinished_runs(db)
        purge_expired_renders(db)
    finally:
        db.close()


@app.get("/health")
def health():
    postgres_status = "ok"
    redis_status = "ok"
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except Exception:
        postgres_status = "error"
    try:
        Redis.from_url(settings.redis_url).ping()
    except Exception:
        redis_status = "error"
    status = "ok" if postgres_status == "ok" and redis_status == "ok" else "degraded"
    return {"status": status, "postgres": postgres_status, "redis": redis_status}


app.include_router(session.router, prefix="/api/v1")
app.include_router(workspace.router, prefix="/api/v1")
app.include_router(channels.router, prefix="/api/v1")
app.include_router(projects.router, prefix="/api/v1")
app.include_router(workflow.router, prefix="/api/v1")
app.include_router(review.router, prefix="/api/v1")
app.include_router(publishing.router, prefix="/api/v1")
app.include_router(analytics.router, prefix="/api/v1")
app.include_router(settings_router.router, prefix="/api/v1")
app.include_router(shorts.router, prefix="/api/v1")
app.include_router(library.router, prefix="/api/v1")
