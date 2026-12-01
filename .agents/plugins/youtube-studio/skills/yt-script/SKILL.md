---
name: yt-script
description: >-
  Write an original YouTube script from one idea — five hooks off 21 formulas,
  scored with hookscore.py, then the full spoken script with retention beats
  and 2D animation cues marked.
---

# yt-script

One idea into a script somebody finishes.

```bash
python src/yt_tools/hookscore.py hooks.txt
python src/yt_tools/hookscore.py --hook "Raat ke 2:14 baje hospital ki saari lights band ho gayi..."
```

## Before you write

1. Read `config/voice.md` (Hindi/Hinglish second-person `"tum"` horror/survival voice).
2. Never copy-paste `RefrenceReels/` — take structural and pacing inspiration only.
3. Never invent stats or fake sources.

## The shape

1. **Hook.** Write FIVE against [src/yt_tools/hooks.json](../../../../src/yt_tools/hooks.json), score them with `hookscore.py`, keep the top two.
2. **The turn** (0:15-0:45 in Long, 0:06-0:12 in Shorts). No channel intro or subscribe pitch.
3. **The body.** One idea per beat with `[ON SCREEN: ...]` 2D visual + `[SFX: ...]` + `[HUD: ...]` cues.
4. **The payoff & close.** Deliver a chilling realization twist or interactive `Option A vs Option B` cliffhanger.
