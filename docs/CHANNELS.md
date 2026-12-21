# Multi-Channel Management and Channel Intelligence

**Date:** 2026-12-19  
**Status:** Core requirement

## Principle

One shared production engine. Independent channel identity, audience understanding, content history, publishing settings, analytics, and learning.

Do not produce the same type of content for every account. Do not retrain a model per channel. Learn through a persistent ChannelProfile.

## Connected Channels

The Connected Channels page lists every attached YouTube channel and Instagram Business/Creator account with platform, niche, connection status, and permission health.

Supported actions: connect, discover selectable channels from an OAuth login, reconnect, disconnect, inspect permissions.

One Google account may manage several YouTube channels. Each selected channel is stored independently.

## ChannelProfile fields

- Niche and topics
- Content categories
- Audience characteristics where available
- Tone and communication style
- Formats and typical duration
- Opening hooks and storytelling patterns
- Titles, descriptions, captions
- Keywords and hashtags
- Historical performance
- Retention and engagement patterns
- Publishing frequency and timing

## Matching and generation

Upload once. Analyse the source. Recommend channels. Allow manual selection and exclusion. Generate a separate version per selected channel when the channel profiles call for different hooks, tone, duration, or packaging.

## Review and publishing

Each generated video shows its destination channel. Approval is per video and destination, and may be applied to multiple videos. Publishing jobs are independent per channel and idempotent.

## Workspace

The first user owns the workspace. Invite teammate is part of workspace settings so the product can move from individual use to team use without changing the channel model.
