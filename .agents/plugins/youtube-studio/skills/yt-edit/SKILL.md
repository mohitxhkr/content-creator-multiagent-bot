---
name: yt-edit
description: >-
  Turn a timestamped transcript (.srt, .vtt, whisper .json) into an edit
  decision list of dead air, filler cues, and retakes using deadair.py.
---

# yt-edit

```bash
python src/yt_tools/deadair.py transcript.srt
python src/yt_tools/deadair.py transcript.srt --floor 0.35 --json
```

Finds `DEAD` gaps (`> floor`), `FILLER` cues, and `REPEAT` retakes (ignoring intermediate filler cues), keeping natural breath margins on both sides.
