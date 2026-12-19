# Infrastructure Requirements

**Date:** 2026-12-19  
**Target for v1:** Local single-operator environment, with a path to a small hosted deployment later.

## 1. Local stack

Docker Compose services:

| Service | Image / runtime | Purpose |
|---|---|---|
| `web` | Node 22 | React dashboard |
| `api` | Python 3.12 | FastAPI |
| `worker` | Python 3.12 + FFmpeg | Celery media and agent jobs |
| `beat` | Python 3.12 | Scheduled analytics snapshots and token refresh |
| `postgres` | PostgreSQL 16 | System of record |
| `redis` | Redis 7 | Broker and locks |
| `objectstore` | Local volume, S3-compatible later | Media and documents |

FFmpeg and ffprobe are required in the worker image.

## 2. Process isolation

- API handles HTTP only
- Workers run agent and media tasks
- Publishing adapters run in workers, not in the API request thread
- A crashed FFmpeg process fails one task and leaves API, dashboard, and Postgres running

## 3. Storage

Object storage layout:

```text
projects/{project_id}/sources/{asset_id}/original
projects/{project_id}/renders/{render_id}/video.mp4
projects/{project_id}/renders/{render_id}/thumbnail.jpg
projects/{project_id}/audio/{asset_id}
projects/{project_id}/docs/{asset_id}
```

Postgres stores keys, checksums, and metadata. Uploads are not served from a public directory.

## 4. Configuration and secrets

Required environment variables:

```text
DATABASE_URL
REDIS_URL
OBJECT_STORE_ROOT
OPERATOR_SESSION_SECRET
TOKEN_ENCRYPTION_KEY
LLM_PROVIDER
LLM_API_KEY
YOUTUBE_CLIENT_ID
YOUTUBE_CLIENT_SECRET
INSTAGRAM_APP_ID
INSTAGRAM_APP_SECRET
```

`.env` is gitignored. Example files may list names only, never real secrets.

## 5. Persistence and recovery

- Workflow state is committed before the next Celery task is queued
- Workers acknowledge tasks after the step result is stored
- On startup, the orchestrator requeues runs left in `queued`, `running`, or `retrying`
- Publish retries reuse `idempotency_key`

## 6. Observability

- Structured logs with `project_id`, `workflow_run_id`, `step_id`, `agent_name`
- Agent Activity reads `agent_events` and `workflow_steps`
- Health endpoint checks API, Postgres, and Redis
- Failed jobs keep the error message without secrets

## 7. Security

- Single-operator session for the dashboard
- Encrypted platform tokens at rest
- Signed preview URLs with short expiry
- Upload size and MIME checks
- No credential values in frontend bundles

## 8. Hardware guidance

Minimum local development:

- 4 CPU cores
- 16 GB RAM
- 40 GB free disk for source video and renders

Long-form video editing will be CPU-heavy. Worker concurrency for FFmpeg tasks should default to 1 until the machine is measured.

## 9. Later hosted deployment

When the studio moves off the laptop:

- Managed Postgres
- Managed Redis
- S3-compatible object storage
- Separate API and worker containers
- HTTPS reverse proxy
- Secret manager instead of a local `.env`

The agent contracts and schema do not change for that move.

## 10. What infrastructure will not do

- It will not mark jobs successful because a container is healthy
- It will not include sample published videos or sample analytics as if they were live
- It will not expose Postgres, Redis, or object storage to the public internet in the local compose file
