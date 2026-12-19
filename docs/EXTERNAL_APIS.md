# External API Requirements

**Date:** 2026-12-19  
**Rule:** Use official APIs. Do not scrape private platform surfaces. Do not simulate a successful publish or live metric.

## 1. LLM providers

The backend uses a provider interface so the operator can configure the model vendor.

Required capabilities:

- Text understanding and structured JSON output
- Optional vision for images and video frames
- Configurable model name, base URL, and API key

Initial supported providers:

- OpenAI-compatible chat and vision APIs
- A second provider can be added behind the same interface

Keys are stored as secrets and never returned by `GET /settings`.

## 2. Transcription

Required for video and audio understanding.

Acceptable implementations:

- Local Whisper or faster-whisper in the worker
- A hosted transcription API behind the same interface

The understanding report must store transcript text and timestamps.

## 3. Research

Required when source material is incomplete.

Acceptable sources:

- Operator-provided URLs and documents
- A configurable web search API

Every researched claim stores a source URL or asset reference. If research cannot verify a claim, the claim stays `unverified`.

## 4. Speech, image, and footage generation

Needed for idea-to-video production.

| Capability | Requirement |
|---|---|
| Voiceover | TTS provider with commercial-use terms recorded |
| Images | Image generation or operator-supplied images |
| Footage | Operator uploads first; stock or generated footage only with licence records |

Generated or sourced assets without licence metadata cannot enter a render.

## 5. YouTube

Official APIs only.

| Need | API |
|---|---|
| OAuth | Google OAuth 2.0 |
| Upload, metadata, thumbnails, processing status | YouTube Data API v3 |
| Views, watch time, retention, subscribers | YouTube Analytics API |

Required scopes will be limited to upload, manage the operator's videos, and read analytics.

Publishing requirements:

- Resumable upload
- Title, description, tags, thumbnail
- Shorts support through duration and aspect ratio, plus platform processing status
- Scheduled publishing where the API supports it
- Poll or fetch processing status until the video is actually available

A local job is `published` only after YouTube returns a video id and a processed or published state that the adapter treats as confirmed.

## 6. Instagram

Official Meta APIs only. The account must be a professional Instagram account connected through the supported Graph API flow.

| Need | API |
|---|---|
| Auth | Meta OAuth for Instagram professional accounts |
| Reels publish | Instagram Content Publishing API |
| Status | Container and media status endpoints |
| Insights | Instagram Insights, only metrics the API actually returns |

Image and carousel publishing are deferred.

A local job is `published` only after Instagram confirms the media is published and returns a media id.

## 7. Music and stock libraries

Any music or stock integration must provide:

- Commercial-use permission
- Platform-use permission for YouTube and Instagram
- Attribution requirements
- A durable licence record

If those fields cannot be stored, the asset cannot be used. The system will not download music from arbitrary websites.

## 8. What will not be integrated in v1

- Unofficial YouTube or Instagram upload methods
- Fake analytics generators
- Music sources without licence metadata
- Multi-account agency tooling

## 9. Credential checklist before M6 and M7

- Google Cloud project with YouTube Data API and YouTube Analytics API enabled
- OAuth client for the local redirect URL
- Meta app with Instagram professional publishing and insights permissions
- LLM API key
- Optional TTS, image, and search keys

Until those credentials exist, Platform Settings shows `not_connected` and publish jobs stay `not_connected` or `not_implemented`.
