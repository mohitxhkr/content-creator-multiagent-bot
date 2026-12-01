---
name: yt-animate
description: >-
  Produce a complete 2D animated horror/survival Long (16:9) or Short (9:16)
  video with voiceover, procedural horror SFX, subtitles, and 1280x720 thumbnail.
---

# yt-animate

Runs the full 2D production pipeline (`src/yt_studio/`):
- `story_engine.py`: original Hindi/Hinglish survival/horror script + 21-formula hook score.
- `visual_generator.py`: hybrid Gemini Image API + built-in local 2D comic/stick-figure renderer.
- `audio_engine.py` + `sfx_synth.py`: beat-synced TTS (`hi-IN-MadhurNeural` / ElevenLabs) + `.srt` + ambient drone & SFX.
- `video_composer.py` + `thumbnail_gen.py`: Ken Burns, shake, captions, `1920x1080` / `1080x1920` MP4 + `1280x720` thumbnail.

```bash
python -m src.yt_studio.team_runner --format short --publish dry-run
python -m src.yt_studio.team_runner --format both --scout --publish scheduled
```
