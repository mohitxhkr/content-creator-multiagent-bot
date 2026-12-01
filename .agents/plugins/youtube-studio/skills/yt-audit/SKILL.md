---
name: yt-audit
description: >-
  Audit a YouTube channel end to end across titles, feed-size thumbnails, first
  15s hooks, upload rhythm, and retention, ending in ONE actionable fix.
---

# yt-audit

Inspect in strict order:
1. Last 10 titles as a set via `src/yt_tools/title.py`.
2. Thumbnails shrunk to mobile feed size.
3. First 15 seconds of the last 3 uploads via `src/yt_tools/hookscore.py`.
4. Upload rhythm consistency (`config/channel_config.json`).
5. Retention shape via `/yt-retention` (`retention.py`).

Return **ONE single biggest fix**, 3 specific things already working, and what NOT to touch yet.
