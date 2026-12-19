# Product Requirements Document

**Product:** Autonomous AI Video Studio  
**Repository:** [QAPournima/Insta-Ytub](https://github.com/QAPournima/Insta-Ytub)  
**Audience for v1:** One operator, using their own YouTube and Instagram accounts  
**Status:** Written from the approved design. Awaiting operator review. Implementation has not started.  
**Date:** 2026-12-19

## 1. Problem

Creators and operators can collect ideas, recordings, documents, and long videos, but turning that material into an accurate, well-told, platform-ready video still takes research, storytelling, editing, audio, review, publishing, and later performance analysis. Existing tools often convert text into a generic video, cut clips by length rather than meaning, or treat publishing and analytics as separate products.

This product is a general-purpose studio. It is not limited to one industry, niche, or content category.

## 2. Product vision

From any idea or source material to a professionally produced, reviewed, and published video.

The operator can provide:

- Video uploads
- Text or simple ideas
- Images
- Audio recordings
- PDFs and documents
- URLs and articles
- Existing scripts
- Multiple files together

The system understands the input, researches the subject where needed, develops an accurate story, produces or edits a video, runs quality checks, waits for human approval, publishes to YouTube and Instagram, then monitors performance and uses those results to improve later work.

## 3. Users and scope

v1 serves a single operator. There is one workspace, one set of platform credentials, and one content library.

Out of scope for v1:

- Multi-tenant customer accounts
- Team roles and shared workspaces
- Billing
- Instagram image and carousel publishing
- Guaranteed virality or automated posting without approval

## 4. Design principles

1. Understand the content before editing it. A 15-minute engineering video must be understood as a complete discussion. The system identifies the strongest story, preserves technical meaning, and may create a shorter version. It does not cut clips only because they are short.
2. Do not invent facts. Unsupported claims stay marked as unverified.
3. Do not force every video into the same story template.
4. Do not sacrifice factual accuracy for engagement.
5. Never use unlicensed music or assume a track is safe because it is online.
6. Publishing always requires human approval.
7. YouTube and Instagram jobs start together and finish independently.
8. A post is published only after that platform confirms success.
9. Do not promise viral outcomes. Views alone are not success. Correlation is not causation.
10. Working, planned, and placeholder functionality must be labeled honestly.

## 5. End-to-end workflow

1. Operator submits input.
2. Input Understanding identifies type and extracts content, with source traceability.
3. Research and Fact Verification fills missing context and checks claims.
4. Storytelling and Content Strategy chooses audience, angle, format, duration, and structure.
5. Script and Storyboard produces the narrative plan.
6. Video Production assembles the video.
7. Editing and Enhancement improves pacing, framing, captions, and continuity.
8. Audio, Voice and Music chooses and balances audio, using licensed assets only.
9. Quality Assurance validates the result. Failure returns the job to targeted revision and recheck.
10. On QA pass, the dashboard creates a human review notification.
11. Rejection stores feedback and returns the job to storytelling.
12. Approval unlocks platform optimisation, then independent YouTube and Instagram publish jobs.
13. Publishing Monitor tracks each platform until confirmation or failure.
14. Analytics records metric snapshots.
15. Viral Intelligence stores lessons in Content Intelligence Memory and feeds later storytelling.

## 6. Functional requirements

### 6.1 Input understanding

The system must identify input type and understand content. It transcribes video and audio, extracts document text, analyses images, understands video scenes, identifies subject and audience, extracts key facts, identifies missing context, researches when required, and keeps every derived statement traceable to a source.

### 6.2 Research and storytelling

The system must research the topic, identify angles, understand the audience, create a narrative, generate hooks, recommend format and duration, and support educational, documentary, explainer, entertainment, personal story, news and commentary, tutorial, review, promotional, interview, and product demonstration formats.

Before generating a video, storytelling must answer:

1. What is the main subject?
2. Who is the intended audience?
3. What is the most interesting angle?
4. What makes someone want to watch?
5. What is the story structure?
6. What information must be factually accurate?
7. What should the audience remember?
8. What is the best way to present the story visually?

A default engaging structure is available: Hook, Context, Story, Value, Payoff, Call to action. The agent selects structure dynamically. Educational, documentary, review, comedy, and personal stories must not all use the same template.

### 6.3 Video creation

The production pipeline must generate scripts, storyboards, supporting images, footage, voiceover, subtitles, assembled scenes, aspect ratios, and thumbnails. It must support YouTube Shorts, Instagram Reels, and long-form video. Production method is chosen from the input and content requirements.

### 6.4 Editing

Editing must remove unnecessary pauses, identify important scenes, detect scene boundaries, select clips, reframe, track faces and subjects, add transitions only where appropriate, colour-correct, improve audio, generate animated subtitles, add relevant B-roll, maintain continuity, and avoid unnecessary effects. Original meaning and important information must be preserved.

### 6.5 Audio and music

The system decides whether the video needs voiceover, original recorded voice, background music, sound effects, ambient audio, or no additional audio. It recommends music by mood, matches music to transitions, balances music and speech, checks audio quality, respects commercial licensing, and stores attribution and licence metadata.

### 6.6 Quality assurance

Before human review, QA validates factual accuracy, story completeness, topic relevance, audio quality, visual quality, subtitle accuracy, editing continuity, aspect ratio, resolution, encoding, copyright and asset permissions, and platform compatibility. Failed checks trigger targeted revision and revalidation.

### 6.7 Human review

When a video passes QA, the dashboard shows a review notification, video preview with timeline, script and captions, audio controls, YouTube and Instagram previews, AI quality report, selected music and asset information, and an explanation of creative decisions.

Available actions: Approve, Reject, Edit, Regenerate, Request specific changes. Decisions and feedback are stored. Only an approved version can enter the publishing queue.

### 6.8 Publishing

YouTube adapter: OAuth, uploads, Shorts, titles, descriptions, tags, thumbnails, scheduled publishing, status.

Instagram adapter: professional account authentication, Reels publishing, captions, status, supported insights. Image and carousel publishing are future capabilities.

After approval, both platform jobs are dispatched together and tracked independently. Required behaviour: retries, idempotency, token refresh, upload processing, failure notifications, and duplicate prevention.

### 6.9 Analytics

The dashboard shows total published videos, views, likes, comments, shares, saves where available, average watch duration, audience retention, completion rates where available, subscriber and follower growth, platform comparisons, and individual video analytics. Metrics come from official APIs and are stored as snapshots over time.

Additional tracked measures: likes-to-views ratio, traffic sources, audience demographics where available, performance by content type, and performance by hook and story structure.

### 6.10 Viral intelligence

The learning engine analyses hooks, retention, story structure, pacing, duration, topic, audience reactions, shares, saves, engagement, and publishing patterns. It stores creative decisions, performance, audience response, and lessons in Content Intelligence Memory. Later cycles use those lessons to improve ideas, scripts, hooks, storytelling, duration, and editing. The engine tests similar techniques without copying a successful video, and it does not treat correlation as causation.

## 7. Dashboard modules

1. Overview
2. Content Input Studio
3. Research and Ideas
4. Story and Script Studio
5. Video Production
6. Editing Workspace
7. Human Review Queue
8. Publishing Calendar
9. Publishing Monitor
10. Video Library
11. Analytics
12. Content Intelligence
13. Agent Activity
14. Platform Settings

## 8. First end-to-end milestone

Upload an idea or video → AI understands it → creates and edits a video → runs QA → displays a human review notification → approval → publishes to both platforms.

That is the core product. Analytics and learning build on it.

## 9. Non-functional requirements

- React and TypeScript frontend
- Python and FastAPI backend
- PostgreSQL, Redis, Celery, FFmpeg, object storage
- Configurable LLM providers
- Modular agents with a central orchestrator
- Asynchronous media processing
- Persistent workflow states that recover after restart
- Secure credential storage
- Tests for critical workflows
- No fake integrations or simulated successful publishing

## 10. Success criteria for v1

The operator can submit an idea or video, receive an understood and sourced brief, review a produced video with a QA report, approve or reject it, and see honest per-platform publishing status. Disconnected or unfinished integrations never appear as successful publishes or live metrics.
