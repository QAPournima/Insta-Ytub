# System Architecture

**Product:** Autonomous AI Video Studio  
**Date:** 2026-12-19  
**Operator model:** Workspace-first. One operator can start alone and invite teammates later. Channel is the central object.

## 1. Goals

Keep agents independent. Use a central orchestrator. Process media asynchronously. Persist workflow state so jobs recover after restart. Isolate video generation, editing, publishing, and analytics so a failed FFmpeg job cannot take down the API.

Do not start with a complicated multi-agent framework. Start with a reliable orchestrator and modular agents.

## 2. Runtime services

| Service | Responsibility |
|---|---|
| `web` | React + TypeScript dashboard, including Connected Channels and workspace invite |
| `api` | FastAPI: workspace auth, channel connections, uploads, workflow control, review actions, dashboard reads |
| `orchestrator` | Owns workflow state transitions. Agents do not call each other |
| `worker` | Celery workers for transcription, research, generation, FFmpeg, QA, publishing, analytics |
| `postgres` | Durable workflow, metadata, reviews, publish jobs, snapshots, intelligence memory |
| `redis` | Celery broker and short-lived job locks |
| `object storage` | Source files, renders, thumbnails, audio, documents |
| `ffmpeg` | Installed in the worker image for probe, transcode, assemble, subtitle burn-in |

Local development uses Docker Compose. Object storage starts as a local volume with an S3-compatible interface so it can move to MinIO or cloud storage later without changing agent contracts.

## 3. Control flow

```text
Dashboard / API
    -> Orchestrator writes workflow_runs + workflow_steps
    -> Celery task for the current agent
    -> Agent reads inputs from Postgres + object storage
    -> Agent writes outputs and step result
    -> Orchestrator advances, retries, or stops for human review
```

Agents never publish, never skip QA, and never mark a platform published. Only the publishing worker, after a confirmed platform response, can set `published`.

## 4. Workflow states

```text
ingested
  -> understanding
  -> researching
  -> storytelling
  -> scripting
  -> producing
  -> editing
  -> audio
  -> qa
       qa failed -> revising -> editing -> audio -> qa
       qa passed -> awaiting_review
            rejected -> storytelling
            approved -> platform_optimisation
                     -> publishing
                     -> published | publish_failed
```

Each transition is written before the next task is queued. On restart, the orchestrator resumes any run whose current step is `queued`, `running`, or `retrying`.

## 5. Understand-before-edit rule

`editing` cannot start unless `understanding_reports` contains a completed report for the project. Clip selection must reference understanding and story beats. Duration-only cutting is not a valid edit plan.

## 6. Service boundaries

| Boundary | Owns | Must not own |
|---|---|---|
| API | HTTP, validation, auth to local secrets, enqueue | FFmpeg, platform uploads |
| Orchestrator | State machine, retries, human gate | Media bytes, OAuth token refresh internals |
| Understanding / research / story agents | Text, claims, briefs, scripts | Publishing |
| Production / editing / audio workers | Media processing | Review decisions |
| QA worker | Check results and revision requests | Human approval |
| Publishing adapters | YouTube and Instagram I/O | Analytics interpretation |
| Analytics worker | Official metric snapshots | Creative decisions |
| Intelligence worker | Pattern comparison and memory writes | Publishing |

## 7. Human approval gate

A review notification is created only after QA status is `passed`. Publish jobs can be created only when:

- the render version is the approved version
- `review_decisions.action = approve`
- no existing publish job for that version and platform is already `published` or in flight

## 8. Publishing model

Approval dispatches two jobs: `youtube` and `instagram`. The dashboard shows separate statuses:

`queued | uploading | processing | published | failed | not_connected | not_implemented`

The UI must not claim simultaneous completion. One platform can be `published` while the other is still `processing`.

## 9. Honesty model

Every agent result includes `capability_status`:

- `working` — the agent performed the real operation
- `planned` — the step exists in the workflow but is not built yet
- `placeholder` — the UI and contract exist; the agent returns `not_implemented`

Placeholder agents must not write fake transcripts, fake QA passes, fake publish confirmations, or fake analytics.

## 10. Security

- Platform tokens and LLM keys live in environment variables or a local secrets file excluded from git
- Tokens are encrypted at rest in Postgres
- The dashboard is single-operator; v1 uses a local operator session, not public signup
- Uploaded files are stored outside the web root
- Logs must not print access tokens or raw credentials

## 11. Failure isolation

- API process stays up if a worker crashes
- A failed media job marks that step `failed` and records the error
- Retry policy is per step, with a maximum attempt count
- Poison jobs move to `failed` and appear in Agent Activity
- Publishing retries use the same idempotency key

## 12. Channel-centered data model

Core entities: User, Workspace, WorkspaceMembership, SocialPlatformAccount, Channel, ChannelProfile, ChannelContent, ChannelAnalytics, SourceVideo, GeneratedVideo, ChannelContentAssignment, ReviewApproval, PublishingJob.

A SocialPlatformAccount stores encrypted OAuth tokens for a Google or Meta login. A Channel is one YouTube channel or one Instagram professional account discovered from that login. ChannelProfile stores that channel's intelligence. One source video can produce multiple generated videos, and each generated video is assigned to destination channels explicitly.

## 13. First implementation shape

Build the frontend first, then the backend. The frontend includes every dashboard module, Connected Channels, channel-specific review, and Invite teammate. Until the backend exists, the UI shows honest empty and not-connected states. It does not invent connected accounts, publishes, or analytics.
