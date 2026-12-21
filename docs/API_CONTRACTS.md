# API Contracts

**Base URL:** `/api/v1`  
**Date:** 2026-12-19  
**Auth:** Single-operator local session. Unauthenticated requests are rejected except health.

All responses that describe agent work include `capability_status`. Placeholder endpoints return `501` with `not_implemented` rather than a fake success body.

## Health

`GET /health`

```json
{ "status": "ok", "postgres": "ok", "redis": "ok" }
```

## Projects and input

`POST /projects`

```json
{ "title": "Engineering explainer", "operator_notes": "Keep technical terms" }
```

`POST /projects/{project_id}/assets`

Multipart upload for files, or JSON for text and URL:

```json
{ "input_type": "url", "source_url": "https://example.com/article" }
```

```json
{ "input_type": "text", "text_content": "Make a video explaining heat pumps" }
```

Response includes `source_asset_id`, detected or declared `input_type`, and storage metadata.

`GET /projects/{project_id}`  
`GET /projects`

## Workflow

`POST /projects/{project_id}/workflow-runs`

Starts a run in `ingested` and queues understanding.

`GET /workflow-runs/{run_id}`

```json
{
  "id": "uuid",
  "project_id": "uuid",
  "state": "awaiting_review",
  "current_step": "human_review",
  "steps": []
}
```

`POST /workflow-runs/{run_id}/resume`

Used after restart or after a failed step is repaired.

## Understanding, research, story

`GET /projects/{project_id}/understanding`  
`GET /projects/{project_id}/claims`  
`GET /projects/{project_id}/story-brief`  
`GET /projects/{project_id}/script`  
`GET /projects/{project_id}/storyboard`

If the producing agent is still a placeholder, these return the stored record when present, otherwise:

```json
{
  "capability_status": "placeholder",
  "status": "not_implemented"
}
```

## Production and QA

`GET /projects/{project_id}/renders`  
`GET /renders/{render_id}`  
`GET /renders/{render_id}/qa-report`  
`GET /renders/{render_id}/assets`

Media preview uses a short-lived signed URL:

`GET /renders/{render_id}/preview-url`

## Human review

`GET /review-queue`

Returns notifications whose status is `awaiting_review`. Notification status values are `awaiting_review`, `approved`, `rejected`, `changes_requested`, and `regenerate_requested`.

`GET /renders/{render_id}/review-package`

```json
{
  "render": {},
  "script": {},
  "captions": {},
  "qa_report": {},
  "audio_assets": [],
  "licence_records": [],
  "creative_decisions": [],
  "platform_previews": {
    "youtube": {},
    "instagram": {}
  }
}
```

`POST /renders/{render_id}/review-decisions`

```json
{
  "action": "approve",
  "feedback": "Ship this version",
  "requested_changes": null
}
```

Allowed `action` values: `approve`, `reject`, `edit`, `regenerate`, `request_changes`.

`approve` is rejected unless the latest QA report for that render passed.

## Publishing

`GET /platform-connections`

```json
{
  "youtube": { "status": "not_connected" },
  "instagram": { "status": "not_connected" }
}
```

`POST /platform-connections/{platform}/oauth/start`  
`GET /platform-connections/{platform}/oauth/callback`

`POST /renders/{render_id}/publish`

Creates YouTube and Instagram jobs together. Requires approval.

```json
{
  "jobs": [
    { "platform": "youtube", "status": "queued" },
    { "platform": "instagram", "status": "not_connected" }
  ]
}
```

If no YouTube channel is connected, the YouTube job is `not_connected`. After a real upload, the job is `published` only when YouTube confirms processing. Otherwise it stays `processing` or `failed`. Instagram remains `not_connected` until Meta OAuth exists.

`GET /publish-jobs`  
`GET /publish-jobs/{job_id}`

## Analytics and intelligence

`GET /analytics/overview`  
`GET /analytics/videos/{publish_job_id}`  
`GET /intelligence/memory`

Disconnected accounts return empty series and `not_connected`. They do not return sample metrics.

## Agent activity and settings

`GET /workflow-runs/{run_id}/events`  
`GET /settings`  
`PUT /settings`

Settings include LLM provider selection, storage paths, and default aspect ratios. Secrets are write-only.

## Error shape

```json
{
  "error": {
    "code": "approval_required",
    "message": "Publishing requires an approved review decision."
  }
}
```

Common codes: `validation_error`, `not_found`, `approval_required`, `qa_required`, `understanding_required`, `licence_required`, `not_connected`, `not_implemented`, `conflict`.
