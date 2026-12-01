---
name: yt-chapters
description: >-
  Generate YouTube chapters from a transcript validated against YouTube's rules
  (00:00 start, >=3 chapters, >=10s minimum each) using chapters.py.
---

# yt-chapters

```bash
python src/yt_tools/chapters.py transcript.srt --target 5
```

Enforces all 3 mandatory YouTube rules (`00:00` first entry, `>=3` chapters, `>=10s` each) and outputs draft topic boundaries to retitle in 3–5 words matching `config/voice.md`.
