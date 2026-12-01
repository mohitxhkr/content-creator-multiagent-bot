---
name: yt-orchestrate
description: >-
  Run the full multi-agent YouTube studio end to end (viral scouting, script,
  packaging, 2D animation, Shorts extraction, SEO, best-time scheduling, and momentum check).
---

# yt-orchestrate

Use `workflows/daily_youtube_pipeline.py` via `run_workflow` (for multi-agent LLM coordination) OR run the automated Python CLI:

```bash
python -m src.yt_studio.team_runner --format both --scout --publish scheduled
python -m src.yt_studio.team_runner --check-momentum
```

Read `config/channel_config.json` for schedule windows (`Asia/Kolkata`) and safe `scheduled` (`private` + `publishAt`) publishing defaults.
