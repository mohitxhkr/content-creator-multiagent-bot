---
name: yt-shorts
description: >-
  Find self-contained 20-55s Shorts inside a Long video, rewrite a loop-ready
  opening hook scored with hookscore.py, and crop 9:16 vertical MP4s.
---

# yt-shorts

Pick 20-55s spans from a Long episode's `transcript.srt` where:
1. It opens on a complete thought without prior context.
2. It contains a turn/complication/twist.
3. It ends on a punchy line.

Rewrite the opening hook for cold feed viewers, score it with `src/yt_tools/hookscore.py`, add 2s on-screen text (different from spoken words), and crop to 9:16 using `src/yt_studio/video_composer.py` (`extract_short_from_long`).
