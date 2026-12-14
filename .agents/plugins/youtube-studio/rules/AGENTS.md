# YouTube 2D Animation Studio Rules

- Always read `config/voice.md` and `config/channel_config.json` before drafting scripts, titles, thumbnails, descriptions, or comment replies.
- Never copy-paste scenes, characters, or scripts from `RefrenceReels/`. Use them solely for pacing, second-person immersion, visual atmosphere, and twist-ending inspiration.
- Run deterministic tools in `src/yt_tools/` (`hookscore.py`, `title.py`, `deadair.py`, `chapters.py`, `retention.py`, `swipe.py`) before finalizing outputs.
- Default upload status is `scheduled` (`private` + optimal UTC `publishAt` via `src/yt_studio/best_time.py`) unless the user explicitly selects `public` or `dry-run`.
- Never fabricate view counts, CTR, or retention numbers.
- **New Topic Scouting & Original Script Rule**: Scout recently uploaded, high-view YouTube horror Shorts/videos via `src/yt_studio/viral_scout.py`, pick the same or similar high-performing topic angle (never copy plot, titles, or characters), and rebuild it from scratch using **Pre-Existing Belief + Domestic Reference + Prohibition**, a crisp **0–3s Hinglish hook** (`hookscore.py`), tight cause-and-effect beats for audience retention, and a looping comment-debate ending.
