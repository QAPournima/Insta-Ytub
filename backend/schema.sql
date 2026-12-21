DO $$ BEGIN CREATE TYPE input_type AS ENUM ('video', 'audio', 'image', 'document', 'url', 'text', 'script', 'mixed'); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN CREATE TYPE workflow_state AS ENUM ('ingested', 'understanding', 'researching', 'storytelling', 'scripting', 'producing', 'editing', 'audio', 'qa', 'revising', 'awaiting_review', 'approved', 'platform_optimisation', 'publishing', 'published', 'publish_failed', 'failed', 'cancelled'); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN CREATE TYPE step_status AS ENUM ('queued', 'running', 'succeeded', 'failed', 'retrying', 'not_implemented', 'skipped'); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN CREATE TYPE capability_status AS ENUM ('working', 'planned', 'placeholder'); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN CREATE TYPE review_action AS ENUM ('approve', 'reject', 'edit', 'regenerate', 'request_changes'); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN CREATE TYPE publish_platform AS ENUM ('youtube', 'instagram'); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN CREATE TYPE publish_status AS ENUM ('queued', 'uploading', 'processing', 'published', 'failed', 'not_connected', 'not_implemented'); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN CREATE TYPE claim_status AS ENUM ('sourced', 'unverified', 'contradicted'); EXCEPTION WHEN duplicate_object THEN NULL; END $$;

CREATE TABLE IF NOT EXISTS users (
  id UUID PRIMARY KEY,
  email TEXT NOT NULL UNIQUE,
  display_name TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS workspaces (
  id UUID PRIMARY KEY,
  name TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS workspace_memberships (
  id UUID PRIMARY KEY,
  workspace_id UUID NOT NULL REFERENCES workspaces(id),
  user_id UUID NOT NULL REFERENCES users(id),
  role TEXT NOT NULL CHECK (role IN ('owner', 'member')),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (workspace_id, user_id)
);

CREATE TABLE IF NOT EXISTS workspace_invites (
  id UUID PRIMARY KEY,
  workspace_id UUID NOT NULL REFERENCES workspaces(id),
  email TEXT NOT NULL,
  status TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS social_platform_accounts (
  id UUID PRIMARY KEY,
  workspace_id UUID NOT NULL REFERENCES workspaces(id),
  platform publish_platform NOT NULL,
  account_label TEXT,
  encrypted_token_blob BYTEA,
  expires_at TIMESTAMPTZ,
  status TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS channels (
  id UUID PRIMARY KEY,
  workspace_id UUID NOT NULL REFERENCES workspaces(id),
  social_platform_account_id UUID REFERENCES social_platform_accounts(id),
  platform publish_platform NOT NULL,
  external_channel_id TEXT NOT NULL,
  title TEXT NOT NULL,
  niche TEXT,
  connection_status TEXT NOT NULL,
  permission_status TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (workspace_id, platform, external_channel_id)
);

CREATE TABLE IF NOT EXISTS channel_profiles (
  id UUID PRIMARY KEY,
  channel_id UUID NOT NULL UNIQUE REFERENCES channels(id),
  niche TEXT,
  topics JSONB NOT NULL DEFAULT '[]'::jsonb,
  audience JSONB NOT NULL DEFAULT '{}'::jsonb,
  tone TEXT,
  formats JSONB NOT NULL DEFAULT '[]'::jsonb,
  hooks JSONB NOT NULL DEFAULT '[]'::jsonb,
  keywords JSONB NOT NULL DEFAULT '[]'::jsonb,
  performance JSONB NOT NULL DEFAULT '{}'::jsonb,
  publishing_patterns JSONB NOT NULL DEFAULT '{}'::jsonb,
  capability_status capability_status NOT NULL DEFAULT 'planned',
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS projects (
  id UUID PRIMARY KEY,
  workspace_id UUID REFERENCES workspaces(id),
  title TEXT NOT NULL,
  operator_notes TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS source_assets (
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

CREATE TABLE IF NOT EXISTS workflow_runs (
  id UUID PRIMARY KEY,
  project_id UUID NOT NULL REFERENCES projects(id),
  state workflow_state NOT NULL,
  current_step TEXT,
  approved_render_id UUID,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS workflow_steps (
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

CREATE TABLE IF NOT EXISTS understanding_reports (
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

CREATE TABLE IF NOT EXISTS research_claims (
  id UUID PRIMARY KEY,
  project_id UUID NOT NULL REFERENCES projects(id),
  claim_text TEXT NOT NULL,
  status claim_status NOT NULL,
  source_url TEXT,
  source_asset_id UUID REFERENCES source_assets(id),
  evidence_excerpt TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS story_briefs (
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

CREATE TABLE IF NOT EXISTS scripts (
  id UUID PRIMARY KEY,
  project_id UUID NOT NULL REFERENCES projects(id),
  story_brief_id UUID NOT NULL REFERENCES story_briefs(id),
  version INT NOT NULL,
  body TEXT NOT NULL,
  captions_draft TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (project_id, version)
);

CREATE TABLE IF NOT EXISTS storyboards (
  id UUID PRIMARY KEY,
  script_id UUID NOT NULL REFERENCES scripts(id),
  scenes JSONB NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS renders (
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

DO $$ BEGIN
  ALTER TABLE workflow_runs
    ADD CONSTRAINT fk_workflow_runs_approved_render
    FOREIGN KEY (approved_render_id) REFERENCES renders(id);
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

CREATE TABLE IF NOT EXISTS edit_decisions (
  id UUID PRIMARY KEY,
  render_id UUID NOT NULL REFERENCES renders(id),
  understanding_report_id UUID NOT NULL REFERENCES understanding_reports(id),
  decisions JSONB NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS licence_records (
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

CREATE TABLE IF NOT EXISTS audio_assets (
  id UUID PRIMARY KEY,
  project_id UUID NOT NULL REFERENCES projects(id),
  render_id UUID REFERENCES renders(id),
  kind TEXT NOT NULL,
  storage_key TEXT,
  licence_record_id UUID REFERENCES licence_records(id),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  CHECK (kind <> 'music' OR licence_record_id IS NOT NULL)
);

CREATE TABLE IF NOT EXISTS qa_reports (
  id UUID PRIMARY KEY,
  render_id UUID NOT NULL REFERENCES renders(id),
  passed BOOLEAN NOT NULL,
  checks JSONB NOT NULL,
  revision_request JSONB,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS review_notifications (
  id UUID PRIMARY KEY,
  project_id UUID NOT NULL REFERENCES projects(id),
  render_id UUID NOT NULL REFERENCES renders(id),
  qa_report_id UUID NOT NULL REFERENCES qa_reports(id),
  status TEXT NOT NULL CHECK (status IN ('awaiting_review', 'approved', 'rejected', 'changes_requested', 'regenerate_requested')),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS review_decisions (
  id UUID PRIMARY KEY,
  render_id UUID NOT NULL REFERENCES renders(id),
  action review_action NOT NULL,
  feedback TEXT,
  requested_changes JSONB,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS platform_packages (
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

CREATE TABLE IF NOT EXISTS platform_credentials (
  id UUID PRIMARY KEY,
  platform publish_platform NOT NULL UNIQUE,
  encrypted_token_blob BYTEA NOT NULL,
  expires_at TIMESTAMPTZ,
  account_label TEXT,
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS publish_jobs (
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
  UNIQUE (render_id, platform),
  CHECK (status <> 'published' OR platform_media_id IS NOT NULL)
);

CREATE TABLE IF NOT EXISTS metric_snapshots (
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

CREATE TABLE IF NOT EXISTS generated_videos (
  id UUID PRIMARY KEY,
  project_id UUID NOT NULL REFERENCES projects(id),
  render_id UUID REFERENCES renders(id),
  channel_id UUID REFERENCES channels(id),
  title TEXT,
  status TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS channel_content (
  id UUID PRIMARY KEY,
  channel_id UUID NOT NULL REFERENCES channels(id),
  external_content_id TEXT,
  title TEXT,
  published_at TIMESTAMPTZ,
  metadata JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_channel_content_external
  ON channel_content(channel_id, external_content_id);

CREATE TABLE IF NOT EXISTS channel_video_snapshots (
  id UUID PRIMARY KEY,
  channel_content_id UUID NOT NULL REFERENCES channel_content(id),
  captured_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  views BIGINT,
  likes BIGINT,
  comments BIGINT,
  raw_payload JSONB NOT NULL
);

CREATE TABLE IF NOT EXISTS channel_content_assignments (
  id UUID PRIMARY KEY,
  generated_video_id UUID NOT NULL REFERENCES generated_videos(id),
  channel_id UUID NOT NULL REFERENCES channels(id),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (generated_video_id, channel_id)
);

CREATE TABLE IF NOT EXISTS review_approvals (
  id UUID PRIMARY KEY,
  generated_video_id UUID NOT NULL REFERENCES generated_videos(id),
  channel_id UUID NOT NULL REFERENCES channels(id),
  action review_action NOT NULL,
  feedback TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS publishing_jobs (
  id UUID PRIMARY KEY,
  generated_video_id UUID NOT NULL REFERENCES generated_videos(id),
  channel_id UUID NOT NULL REFERENCES channels(id),
  approval_id UUID REFERENCES review_approvals(id),
  idempotency_key TEXT NOT NULL UNIQUE,
  status publish_status NOT NULL,
  published_url TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS content_intelligence_memory (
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

CREATE TABLE IF NOT EXISTS agent_events (
  id UUID PRIMARY KEY,
  workflow_run_id UUID REFERENCES workflow_runs(id),
  agent_name TEXT NOT NULL,
  event_type TEXT NOT NULL,
  payload JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS app_settings (
  id INT PRIMARY KEY DEFAULT 1 CHECK (id = 1),
  llm_provider TEXT NOT NULL DEFAULT 'openai',
  default_aspect_ratios TEXT[] NOT NULL DEFAULT ARRAY['9:16', '16:9'],
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

INSERT INTO app_settings (id) VALUES (1) ON CONFLICT (id) DO NOTHING;

CREATE TABLE IF NOT EXISTS llm_gateway_config (
  id INT PRIMARY KEY DEFAULT 1 CHECK (id = 1),
  provider TEXT NOT NULL DEFAULT 'openai',
  base_url TEXT NOT NULL DEFAULT 'https://api.openai.com/v1',
  model TEXT NOT NULL DEFAULT 'gpt-4o-mini',
  encrypted_api_key BYTEA,
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

INSERT INTO llm_gateway_config (id) VALUES (1) ON CONFLICT (id) DO NOTHING;

CREATE TABLE IF NOT EXISTS oauth_app_credentials (
  platform publish_platform PRIMARY KEY,
  client_id TEXT NOT NULL,
  encrypted_client_secret BYTEA NOT NULL,
  redirect_uri TEXT NOT NULL,
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS oauth_states (
  state TEXT PRIMARY KEY,
  workspace_id UUID NOT NULL REFERENCES workspaces(id),
  platform publish_platform NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

ALTER TABLE publish_jobs ADD COLUMN IF NOT EXISTS channel_id UUID REFERENCES channels(id);
ALTER TABLE renders ADD COLUMN IF NOT EXISTS channel_id UUID REFERENCES channels(id);
ALTER TABLE renders ADD COLUMN IF NOT EXISTS deleted_at TIMESTAMPTZ;
ALTER TABLE renders ADD COLUMN IF NOT EXISTS purge_after TIMESTAMPTZ;

CREATE TABLE IF NOT EXISTS channel_selections (
  id UUID PRIMARY KEY,
  project_id UUID NOT NULL REFERENCES projects(id),
  channel_id UUID NOT NULL REFERENCES channels(id),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (project_id, channel_id)
);

CREATE INDEX IF NOT EXISTS idx_source_assets_project ON source_assets(project_id);
CREATE INDEX IF NOT EXISTS idx_workflow_runs_project_state ON workflow_runs(project_id, state);
CREATE INDEX IF NOT EXISTS idx_workflow_steps_run_status ON workflow_steps(workflow_run_id, status);
CREATE INDEX IF NOT EXISTS idx_publish_jobs_status ON publish_jobs(status);
CREATE INDEX IF NOT EXISTS idx_metric_snapshots_job_time ON metric_snapshots(publish_job_id, captured_at DESC);
CREATE INDEX IF NOT EXISTS idx_channel_video_snapshots_content_time ON channel_video_snapshots(channel_content_id, captured_at DESC);
CREATE INDEX IF NOT EXISTS idx_review_notifications_status ON review_notifications(status);

CREATE OR REPLACE FUNCTION prevent_unapproved_publish() RETURNS trigger AS $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM review_decisions
    WHERE render_id = NEW.render_id AND action = 'approve'
  ) THEN
    RAISE EXCEPTION 'approval_required';
  END IF;
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_prevent_unapproved_publish ON publish_jobs;
CREATE TRIGGER trg_prevent_unapproved_publish
BEFORE INSERT ON publish_jobs
FOR EACH ROW EXECUTE FUNCTION prevent_unapproved_publish();
