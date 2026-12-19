# Autonomous AI Video Studio — Design Spec

**Date:** 2026-12-19  
**Status:** Design approved in conversation. Awaiting operator review of the written docs.

## Decision summary

- Build a general-purpose AI video studio, not a niche content generator.
- v1 is for one operator and that operator's YouTube and Instagram accounts.
- Scaffold all 14 dashboard modules and agent contracts first, then replace placeholders with working agents.
- Understand content before editing.
- Human approval is mandatory before publishing.
- YouTube and Instagram jobs start together and finish independently.
- Never simulate successful publishing or live analytics.
- Use React, TypeScript, FastAPI, PostgreSQL, Redis, Celery, FFmpeg, and object storage.
- Keep agents independent behind a central orchestrator.

## Document map

| Required artifact | File |
|---|---|
| Updated PRD | `docs/PRD.md` |
| System architecture | `docs/ARCHITECTURE.md` |
| Agent responsibility definitions | `docs/AGENTS.md` |
| Database schema | `docs/DATABASE_SCHEMA.md` |
| API contracts | `docs/API_CONTRACTS.md` |
| Implementation milestones | `docs/MILESTONES.md` |
| External API requirements | `docs/EXTERNAL_APIS.md` |
| Infrastructure requirements | `docs/INFRASTRUCTURE.md` |

## Approved workflow

User input → Input Understanding → Research and Fact Verification → Storytelling and Content Strategy → Script and Storyboard → Video Production → Editing and Enhancement → Audio, Voice and Music → Quality Assurance.

If QA fails: Revise and Regenerate, then recheck.  
If QA passes: Human Review Notification.  
If rejected: Feedback and Revision, then storytelling.  
If approved: Platform Optimisation → Publish to YouTube and Instagram → Publishing Monitoring → Analytics → Viral Pattern Learning → later storytelling.

## Approved testing focus

Intake, workflow recovery, understand-before-edit, QA loop, approval gate, review actions, honest publishing, idempotency, licence guard, and empty analytics for disconnected accounts.

## Next step after document review

Write the M1 implementation plan, then scaffold the studio.
