---
name: yt-retention
description: >-
  Analyze a YouTube Studio audience-retention CSV export to diagnose Hook Leak,
  Cliffs, and Slide, outputting the single highest-impact fix.
---

# yt-retention

```bash
python src/yt_tools/retention.py retention.csv --duration 600
python src/yt_tools/retention.py retention.csv --transcript transcript.srt
```

Reports:
- **HOOK LEAK**: loss in first 30s (`<25%` healthy).
- **CLIFFS**: steep single-moment drops tied to exact spoken lines via `--transcript`.
- **SLIDE**: steady mid-video bleed (pacing/edit issue).

Hand back the **single biggest leak and ONE concrete change** for the next animation/script.
