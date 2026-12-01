---
name: yt-package
description: >-
  Write and lint YouTube title and thumbnail as one unit using title.py
  (truncation, duplication, vagueness) and render the 1280x720 2D horror thumbnail.
---

# yt-package

Title and thumbnail are ONE click surface.

```bash
python src/yt_tools/title.py --title "..." --thumb "WARD -2"
python src/yt_tools/title.py titles.txt
```

## Rules enforced

- **60 characters** desktop cut, **40 characters** mobile feed cut.
- **Zero word duplication** between title and thumbnail text.
- **Three words maximum** on the thumbnail (`<=3` punchy ALL-CAPS words).
- Concrete numbers/times/names beat vague adjectives; max 2 all-caps words in title.

## Output & Render

Generate 10 title+thumb candidates, score with `src/yt_tools/title.py`, keep top 3, and render the winning `1280x720` thumbnail with `src/yt_studio/thumbnail_gen.py`.
