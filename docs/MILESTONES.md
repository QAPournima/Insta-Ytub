# Implementation Milestones

**Date:** 2026-12-19  
**Build choice:** Build the frontend first, including multi-channel screens, then the backend.  
**Honesty rule:** Every milestone labels working, planned, and placeholder behaviour. No simulated publishing.

## M0 — Planning

**Status:** Written, awaiting operator review  
**Outcome:** PRD, architecture, agent definitions, schema, API contracts, milestones, external API requirements, infrastructure requirements.

## M1 — Frontend first

**Outcome:** The studio UI runs on localhost with every module, including Connected Channels, channel-specific review, and Invite teammate.

Working:

- React dashboard navigation
- Empty and not-connected states
- Channel recommendation and destination review layouts
- Workspace settings with Invite teammate

Placeholder, labeled in the UI:

- Live OAuth connections, Channel Intelligence analysis, generation, publishing, analytics

## M1b — Backend durable core

**Outcome:** FastAPI, Postgres, Redis, Celery, workspace and channel schema, upload intake, workflow persistence, and review/publish gates.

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
