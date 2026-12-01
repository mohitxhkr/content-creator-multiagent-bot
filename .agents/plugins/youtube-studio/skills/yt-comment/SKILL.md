---
name: yt-comment
description: >-
  Triage YouTube comments into four piles (Questions, Corrections, Praise, Bait),
  draft <30-word replies in config/voice.md voice, and pick ONE comment to pin.
---

# yt-comment

Read `config/voice.md` first. Use `src/yt_studio/youtube_api.py` (`triage_comments`) when processing live API threads or pasted comments.

## Four piles

1. **Questions** — answer directly in sentence 1; flag recurring questions for Part 2 / next episode.
2. **Corrections** — acknowledge plainly and thank them.
3. **Praise** — short specific reply (never copy-paste "thanks!").
4. **Bait** — do not reply; move on.

## Rules

- Replies under 30 words.
- Pick **ONE comment to pin** (the question or Option A/B debate most viewers care about).
