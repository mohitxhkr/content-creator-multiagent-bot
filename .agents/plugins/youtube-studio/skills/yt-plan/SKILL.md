---
name: yt-plan
description: >-
  Plan a sustainable YouTube upload week sized to capacity — anchor Long videos,
  follow-up/Part-2 viral spin-offs, and daily Shorts with best IST publish slots.
---

# yt-plan

Read `config/channel_config.json` (`schedule` section) and `config/voice.md`.
Use `src/yt_studio/best_time.py` (`next_best_publish_at`) to assign exact IST/UTC slots:

- **Long Anchors**: 2x/week on peak evenings (`18:30 / 20:00 / 21:00 IST`, Fri/Sat/Sun/Wed).
- **Daily Shorts**: 1x/day (`12:30 / 18:00 / 20:30 / 22:00 IST`) alternating original 9:16 stories and repurposed clips from Long anchors (`/yt-shorts`).
- **Viral Momentum Slot**: If `evaluate_viral_momentum` flags a `>=2.0x` median hit, prioritize Part 2 + spin-off Shorts immediately.
