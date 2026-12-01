---
name: yt-viral
description: >-
  Find what animated survival & horror formats are blowing up in the niche,
  ranked by multiple over each channel's own median via swipe.py and yt-dlp.
---

# yt-viral

Raw view counts rank channel size, not ideas. Rank by **multiple over each channel's own median** (`>=4` videos per channel).

```bash
python src/yt_tools/swipe.py output/viral_research/collected_raw.json --min 2.0
python -c "from src.yt_studio.viral_scout import scan_viral_niches; import json; print(json.dumps(scan_viral_niches(), indent=2))"
```

Public listings only (`yt-dlp --flat-playlist`), never authenticated scraping. Hand back the top 5 outliers, their multiples, matched formulas from `hooks.json`, the ONE structural thing they share, and which original story we should produce next.
