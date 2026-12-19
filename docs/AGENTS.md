# Agent Responsibility Definitions

**Date:** 2026-12-19  
**Rule:** Agents are independent. The orchestrator is the only component that sequences them.

Each agent receives a `WorkflowContext`, writes a typed result, and returns. It does not invoke another agent.

## Shared contract

```text
AgentInput:
  project_id
  workflow_run_id
  step_id
  source_asset_ids[]
  prior_outputs{}

AgentResult:
  status: succeeded | failed | not_implemented
  capability_status: working | planned | placeholder
  output_ref
  error?
  evidence[]
```

`not_implemented` is a valid honest result. It is not a success.

## 1. Input Understanding Agent

**Purpose:** Identify input type and understand content before any edit or generation.

**Responsibilities**

- Detect video, audio, image, document, URL, text, script, or mixed input
- Transcribe video and audio
- Extract text from documents
- Analyse images
- Understand video scenes
- Identify subject and intended audience
- Extract key facts
- Identify missing context
- Request research when required
- Keep traceability to the original source

**Must not:** invent facts, start editing, or drop source references.

**Output:** `understanding_reports`

## 2. Research and Fact Verification Agent

**Purpose:** Fill missing context and separate sourced claims from unverified ones.

**Responsibilities**

- Research the topic from allowed sources
- Attach citations to claims
- Mark unsupported claims as unverified
- Record missing context that still blocks a responsible video

**Must not:** present unsupported claims as verified.

**Output:** `research_claims`, updated missing-context list

## 3. Storytelling and Content Strategy Agent

**Purpose:** Turn understood, researched material into a story plan.

**Must answer**

1. Main subject
2. Intended audience
3. Most interesting angle
4. Why someone would watch
5. Story structure
6. Facts that must stay accurate
7. Audience takeaway
8. Best visual presentation

**Responsibilities**

- Choose a format: educational, documentary, explainer, entertainment, personal story, news and commentary, tutorial, review, promotional, interview, or product demonstration
- Select structure dynamically
- Recommend duration and aspect ratios
- Use Content Intelligence Memory as advice, not as a copy template

**Must not:** force every video through Hook → Context → Story → Value → Payoff → CTA when another structure fits better.

**Output:** `story_briefs`

## 4. Script and Storyboard Generator

**Purpose:** Convert the story brief into a shootable or editable plan.

**Responsibilities**

- Write the script
- Create scene-by-scene storyboard
- Draft hooks, captions, title, and description options
- Map each scene to source material or required generated assets

**Output:** `scripts`, `storyboards`

## 5. Video Production Agent

**Purpose:** Create the first complete render.

**Responsibilities**

- Generate or source visuals
- Create voiceover when the audio plan requires it
- Assemble scenes
- Produce required aspect ratios
- Generate thumbnail candidates

**Must not:** publish, or claim a render exists if assembly failed.

**Output:** `renders` with status `draft`

## 6. Editing and Enhancement Agent

**Purpose:** Improve the render while preserving meaning.

**Responsibilities**

- Remove unnecessary pauses and dead space
- Detect valuable scenes and scene boundaries
- Select clips from understanding and story beats
- Reframe, including 16:9 to 9:16
- Track faces and subjects
- Add transitions only where appropriate
- Colour-correct
- Generate animated subtitles
- Add relevant B-roll
- Maintain continuity
- Avoid unnecessary effects

**Must not:** cut only because a clip is short; must not change technical meaning.

**Output:** new `renders` version plus `edit_decisions`

## 7. Audio, Voice and Music Agent

**Purpose:** Decide and apply the audio plan.

**Responsibilities**

- Choose among AI voiceover, original recorded voice, background music, sound effects, ambient audio, or no additional audio
- Recommend music by mood
- Match music to transitions
- Balance music and speech
- Check audio quality
- Store attribution and licence metadata

**Must not:** attach a track without a commercial-use licence record.

**Output:** `audio_assets`, `licence_records`, updated render

## 8. Quality Assurance Agent

**Purpose:** Validate the video before human review.

**Checks**

| Check | Validates |
|---|---|
| Content accuracy | Claims match research and source |
| Story | Logical flow and complete narrative |
| Topic relevance / consistency | Video stays on the original topic |
| Audio | No clipping, distortion, or unsuitable music |
| Visuals | No broken frames or unwanted overlays |
| Captions | Spelling, timing, readability |
| Editing | No awkward cuts or unnecessary gaps |
| Platform format | Dimensions, resolution, encoding |
| Copyright | Asset permissions and licensing |

**On failure:** write a targeted revision request and return the run to `revising`. Recheck after revision.

**Must not:** send a failed video to human review.

**Output:** `qa_reports`

## 9. Human Review

**Purpose:** Mandatory human checkpoint. This is an operator action, not an autonomous agent.

**Dashboard must show**

- Review notification
- Video playback with timeline
- Script and captions
- Audio controls
- Side-by-side YouTube and Instagram previews
- QA report
- Music and asset licence information
- AI explanation of creative decisions

**Actions:** Approve, Reject, Edit, Regenerate, Request specific changes.

**Output:** `review_decisions`

## 10. Platform Optimisation

**Purpose:** After approval, adapt titles, descriptions, tags, captions, thumbnails, and format packaging for YouTube and Instagram without changing the approved meaning.

**Must not:** alter the approved cut in a way that requires a new review, unless the operator requested edits.

**Output:** `platform_packages`

## 11. Social Media Publishing Agent

**Purpose:** Dispatch independent YouTube and Instagram jobs after approval.

**YouTube:** OAuth, upload, Shorts, title, description, tags, thumbnail, schedule, status.  
**Instagram:** professional account auth, Reels, captions, status, supported insights.

**Responsibilities**

- Start both jobs together
- Track each platform separately
- Retry with idempotency
- Refresh tokens
- Wait for platform processing
- Notify on failure
- Prevent duplicate publishes

**Must not:** mark `published` until the platform confirms success. Must not simulate success.

**Output:** `publish_jobs`

## 12. Monitoring and Analytics Agent

**Purpose:** Collect official metrics and store snapshots.

**Responsibilities**

- Pull supported metrics from YouTube and Instagram APIs
- Record snapshots over time
- Expose totals and per-video analytics to the dashboard

**Must not:** invent metrics for disconnected accounts.

**Output:** `metric_snapshots`

## 13. Viral Intelligence Agent

**Purpose:** Learn from performance without promising virality.

**Analyses**

- Hook effectiveness and early drop-off
- Retention and completion
- Story structure and pacing
- Subject relevance
- Duration versus completion
- Music and voiceover
- Comments and reactions
- Shares and saves
- Publishing patterns

**Responsibilities**

- Compare high- and low-performing videos
- Store lessons in Content Intelligence Memory
- Recommend experiments for later content
- Distinguish correlation from causation
- Avoid repetitive copies of a successful video

**Must not:** define success as views alone, or claim a tactic caused a result without comparative evidence.

**Output:** `content_intelligence_memory`

## 14. Orchestrator

**Purpose:** Sequence the workflow, persist state, enforce gates, and recover after restart.

**Must enforce**

- Understand before edit
- QA before review
- Approval before publish
- Honest capability status
- Per-platform publish tracking
