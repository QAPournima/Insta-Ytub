# Implementation Milestones

**Date:** 2026-12-19  
**Build choice:** Scaffold all 14 dashboard modules and agent contracts first, then replace placeholders with working agents.  
**Honesty rule:** Every milestone labels working, planned, and placeholder behaviour. No simulated publishing.

## M0 — Planning

**Status:** Written, awaiting operator review  
**Outcome:** PRD, architecture, agent definitions, schema, API contracts, milestones, external API requirements, infrastructure requirements.

## M1 — Scaffold and durable core

**Outcome:** The studio runs locally. All dashboard modules exist. The API, database, orchestrator states, upload path, and review gate are real.

Working:

- Docker Compose for web, api, worker, postgres, redis, object storage
- Project creation and multi-type asset intake
- Workflow run persistence and restart recovery
- Review queue shell that cannot publish without approval
- Agent Activity showing real step records
- Platform Settings showing `not_connected`

Placeholder, labeled in UI and API:

- Understanding, research, storytelling, production, editing, audio, QA, publishing, analytics, intelligence

Tests:

- Intake, workflow persistence, approval gate, honest publish status

## M2 — Input understanding

**Outcome:** Text, URL, document, audio, image, and video inputs produce a real understanding report with source traceability.

Working:

- Type detection
- Text extraction and transcription
- Scene and fact extraction
- Missing-context flags

## M3 — Research and storytelling

**Outcome:** The system produces sourced claims, a story brief that answers the eight storytelling questions, and a script plus storyboard. Structure is chosen by format, not a single template.

## M4 — Production, editing, and audio

**Outcome:** The system can create or edit a video with FFmpeg, preserve meaning from the understanding report, add captions, and attach audio only with licence records.

First supported paths:

- Idea or script → narrated video
- Uploaded video → understood shorter or cleaned edit

## M5 — QA and human review

**Outcome:** QA runs the required checks, failed checks loop to revision, and a passed video creates a review notification with preview, script, captions, QA report, and asset licences. Approve, reject, edit, regenerate, and change requests are stored.

This completes the pre-publish half of the core loop.

## M6 — Real YouTube and Instagram publishing

**Outcome:** After approval, both jobs dispatch together. Each platform is tracked independently. Status becomes `published` only after official API confirmation. Retries are idempotent. Failures notify the dashboard.

No mock publisher is allowed in this milestone.

## M7 — Monitoring dashboard

**Outcome:** Official metric snapshots appear in Overview, Publishing Monitor, and Analytics. Disconnected accounts stay empty.

## M8 — Content intelligence

**Outcome:** Content Intelligence Memory stores creative decisions, performance, audience response, and lessons. Later story briefs can read those lessons as experiments, with correlation and causation kept separate.

## Priority mapping

| Priority | Module | Milestone |
|---|---|---|
| P0 | Input understanding | M2 |
| P0 | Storytelling engine | M3 |
| P0 | Video production and editing | M4 |
| P0 | Human review | M5 |
| P1 | YouTube + Instagram | M6 |
| P1 | Monitoring dashboard | M7 |
| P2 | Viral intelligence | M8 |
| P2 | Autonomous optimisation | After M8, using stored lessons |

## Core end-to-end milestone

The first complete product loop is M2 through M6:

Upload an idea or video → understand → create and edit → QA → human review → approval → publish to both platforms.
