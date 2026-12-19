# Database Schema

**Engine:** PostgreSQL  
**Date:** 2026-12-19  
**Notes:** Media bytes live in object storage. Postgres stores metadata, workflow, decisions, and snapshots.

## Enums

```sql
CREATE TYPE input_type AS ENUM (
  'video', 'audio', 'image', 'document', 'url', 'text', 'script', 'mixed'
);

CREATE TYPE workflow_state AS ENUM (
  'ingested', 'understanding', 'researching', 'storytelling', 'scripting',
  'producing', 'editing', 'audio', 'qa', 'revising', 'awaiting_review',
  'approved', 'platform_optimisation', 'publishing', 'published',
  'publish_failed', 'failed', 'cancelled'
);

CREATE TYPE step_status AS ENUM (
  'queued', 'running', 'succeeded', 'failed', 'retrying', 'not_implemented', 'skipped'
);

CREATE TYPE capability_status AS ENUM ('working', 'planned', 'placeholder');

CREATE TYPE review_action AS ENUM (
  'approve', 'reject', 'edit', 'regenerate', 'request_changes'
);

CREATE TYPE publish_platform AS ENUM ('youtube', 'instagram');

CREATE TYPE publish_status AS ENUM (
  'queued', 'uploading', 'processing', 'published', 'failed',
  'not_connected', 'not_implemented'
);

CREATE TYPE claim_status AS ENUM ('sourced', 'unverified', 'contradicted');
```

## Core tables

```sql
CREATE TABLE projects (
  id UUID PRIMARY KEY,
  title TEXT NOT NULL,
  operator_notes TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE source_assets (
  id UUID PRIMARY KEY,
  project_id UUID NOT NULL REFERENCES projects(id),
  input_type input_type NOT NULL,
  original_filename TEXT,
  source_url TEXT,
  storage_key TEXT,
  mime_type TEXT,
  byte_size BIGINT,
  checksum_sha256 TEXT,
  text_content TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE workflow_runs (
  id UUID PRIMARY KEY,
  project_id UUID NOT NULL REFERENCES projects(id),
  state workflow_state NOT NULL,
  current_step TEXT,
  approved_render_id UUID,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE workflow_steps (
  id UUID PRIMARY KEY,
  workflow_run_id UUID NOT NULL REFERENCES workflow_runs(id),
  agent_name TEXT NOT NULL,
  state workflow_state NOT NULL,
  status step_status NOT NULL,
  capability_status capability_status NOT NULL,
  attempt_count INT NOT NULL DEFAULT 0,
  input_ref JSONB NOT NULL DEFAULT '{}'::jsonb,
  output_ref JSONB NOT NULL DEFAULT '{}'::jsonb,
  error_message TEXT,
  started_at TIMESTAMPTZ,
  finished_at TIMESTAMPTZ
);

CREATE TABLE understanding_reports (
  id UUID PRIMARY KEY,
  project_id UUID NOT NULL REFERENCES projects(id),
  workflow_run_id UUID NOT NULL REFERENCES workflow_runs(id),
  subject TEXT,
  intended_audience TEXT,
  summary TEXT NOT NULL,
  scene_index JSONB NOT NULL DEFAULT '[]'::jsonb,
  key_facts JSONB NOT NULL DEFAULT '[]'::jsonb,
  missing_context JSONB NOT NULL DEFAULT '[]'::jsonb,
  source_map JSONB NOT NULL DEFAULT '[]'::jsonb,
  capability_status capability_status NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE research_claims (
  id UUID PRIMARY KEY,
  project_id UUID NOT NULL REFERENCES projects(id),
  claim_text TEXT NOT NULL,
  status claim_status NOT NULL,
  source_url TEXT,
  source_asset_id UUID REFERENCES source_assets(id),
  evidence_excerpt TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE story_briefs (
  id UUID PRIMARY KEY,
  project_id UUID NOT NULL REFERENCES projects(id),
  workflow_run_id UUID NOT NULL REFERENCES workflow_runs(id),
  subject TEXT NOT NULL,
  audience TEXT NOT NULL,
  angle TEXT NOT NULL,
  hook_rationale TEXT NOT NULL,
  format TEXT NOT NULL,
  structure JSONB NOT NULL,
  required_facts JSONB NOT NULL DEFAULT '[]'::jsonb,
  takeaway TEXT NOT NULL,
  visual_approach TEXT NOT NULL,
  recommended_duration_seconds INT,
  recommended_aspect_ratios TEXT[] NOT NULL,
  intelligence_notes JSONB NOT NULL DEFAULT '[]'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE scripts (
  id UUID PRIMARY KEY,
  project_id UUID NOT NULL REFERENCES projects(id),
  story_brief_id UUID NOT NULL REFERENCES story_briefs(id),
  version INT NOT NULL,
  body TEXT NOT NULL,
  captions_draft TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (project_id, version)
);

CREATE TABLE storyboards (
  id UUID PRIMARY KEY,
  script_id UUID NOT NULL REFERENCES scripts(id),
  scenes JSONB NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE renders (
  id UUID PRIMARY KEY,
  project_id UUID NOT NULL REFERENCES projects(id),
  workflow_run_id UUID NOT NULL REFERENCES workflow_runs(id),
  version INT NOT NULL,
  storage_key TEXT,
  duration_seconds NUMERIC,
  width INT,
  height INT,
  aspect_ratio TEXT,
  status TEXT NOT NULL CHECK (status IN ('draft', 'qa_failed', 'awaiting_review', 'approved', 'rejected', 'published')),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (project_id, version)
);

CREATE TABLE edit_decisions (
  id UUID PRIMARY KEY,
  render_id UUID NOT NULL REFERENCES renders(id),
  understanding_report_id UUID NOT NULL REFERENCES understanding_reports(id),
  decisions JSONB NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE licence_records (
  id UUID PRIMARY KEY,
  asset_kind TEXT NOT NULL,
  asset_name TEXT NOT NULL,
  source TEXT NOT NULL,
  licence_name TEXT NOT NULL,
  commercial_use_allowed BOOLEAN NOT NULL,
  attribution_required BOOLEAN NOT NULL,
  attribution_text TEXT,
  evidence_url TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE audio_assets (
  id UUID PRIMARY KEY,
  project_id UUID NOT NULL REFERENCES projects(id),
  render_id UUID REFERENCES renders(id),
  kind TEXT NOT NULL,
  storage_key TEXT,
  licence_record_id UUID REFERENCES licence_records(id),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  CHECK (kind <> 'music' OR licence_record_id IS NOT NULL)
);

CREATE TABLE qa_reports (
  id UUID PRIMARY KEY,
  render_id UUID NOT NULL REFERENCES renders(id),
  passed BOOLEAN NOT NULL,
  checks JSONB NOT NULL,
  revision_request JSONB,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE review_notifications (
  id UUID PRIMARY KEY,
  project_id UUID NOT NULL REFERENCES projects(id),
  render_id UUID NOT NULL REFERENCES renders(id),
  qa_report_id UUID NOT NULL REFERENCES qa_reports(id),
  status TEXT NOT NULL CHECK (status IN ('awaiting_review', 'approved', 'rejected', 'changes_requested', 'regenerate_requested')),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE review_decisions (
  id UUID PRIMARY KEY,
  render_id UUID NOT NULL REFERENCES renders(id),
  action review_action NOT NULL,
  feedback TEXT,
  requested_changes JSONB,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE platform_packages (
  id UUID PRIMARY KEY,
  render_id UUID NOT NULL REFERENCES renders(id),
  platform publish_platform NOT NULL,
  title TEXT,
  description TEXT,
  caption TEXT,
  tags TEXT[],
  thumbnail_storage_key TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (render_id, platform)
);

CREATE TABLE platform_credentials (
  id UUID PRIMARY KEY,
  platform publish_platform NOT NULL UNIQUE,
  encrypted_token_blob BYTEA NOT NULL,
  expires_at TIMESTAMPTZ,
  account_label TEXT,
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE publish_jobs (
  id UUID PRIMARY KEY,
  render_id UUID NOT NULL REFERENCES renders(id),
  platform publish_platform NOT NULL,
  idempotency_key TEXT NOT NULL UNIQUE,
  status publish_status NOT NULL,
  platform_media_id TEXT,
  platform_url TEXT,
  error_message TEXT,
  attempt_count INT NOT NULL DEFAULT 0,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (render_id, platform)
);

CREATE TABLE metric_snapshots (
  id UUID PRIMARY KEY,
  publish_job_id UUID NOT NULL REFERENCES publish_jobs(id),
  captured_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  views BIGINT,
  likes BIGINT,
  comments BIGINT,
  shares BIGINT,
  saves BIGINT,
  average_watch_duration_seconds NUMERIC,
  completion_rate NUMERIC,
  retention_curve JSONB,
  followers_or_subscribers BIGINT,
  raw_payload JSONB NOT NULL
);

CREATE TABLE content_intelligence_memory (
  id UUID PRIMARY KEY,
  project_id UUID NOT NULL REFERENCES projects(id),
  render_id UUID NOT NULL REFERENCES renders(id),
  creative_decisions JSONB NOT NULL,
  performance_summary JSONB NOT NULL,
  audience_response JSONB NOT NULL,
  lessons JSONB NOT NULL,
  causation_notes TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE agent_events (
  id UUID PRIMARY KEY,
  workflow_run_id UUID REFERENCES workflow_runs(id),
  agent_name TEXT NOT NULL,
  event_type TEXT NOT NULL,
  payload JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

## Integrity rules

- `edit_decisions.understanding_report_id` is required. Editing cannot be recorded without understanding.
- `review_notifications` require a QA report. The application must also require `qa_reports.passed = true`.
- `publish_jobs` require an approved review decision for that render. Enforced in the API and orchestrator, and by a database trigger in implementation.
- `publish_jobs.status = 'published'` requires `platform_media_id`.
- Music rows in `audio_assets` require `licence_record_id`.
- `licence_records.commercial_use_allowed` must be true before a music asset can be used in a render.
- Metric values stay null when the platform did not return them. Null is not stored as zero unless the API returned zero.

`workflow_runs.approved_render_id` is added as a foreign key after `renders` exists:

```sql
ALTER TABLE workflow_runs
  ADD CONSTRAINT fk_workflow_runs_approved_render
  FOREIGN KEY (approved_render_id) REFERENCES renders(id);
```

## Indexes

```sql
CREATE INDEX idx_source_assets_project ON source_assets(project_id);
CREATE INDEX idx_workflow_runs_project_state ON workflow_runs(project_id, state);
CREATE INDEX idx_workflow_steps_run_status ON workflow_steps(workflow_run_id, status);
CREATE INDEX idx_publish_jobs_status ON publish_jobs(status);
CREATE INDEX idx_metric_snapshots_job_time ON metric_snapshots(publish_job_id, captured_at DESC);
CREATE INDEX idx_review_notifications_status ON review_notifications(status);
```
