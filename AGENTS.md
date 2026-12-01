# Content-Creator-Agents — Multi-Agent 2D Animated YouTube Studio

This workspace implements an end-to-end automated multi-agent YouTube channel studio modeled on `Jakeschincariol/youtube-agent-skill` and visually/narratively inspired by the 2D suspense/horror/survival reels in `RefrenceReels/`.

## Operating Rules for All Agents

1. **Always read `config/voice.md` and `config/channel_config.json`** before writing any script, title, thumbnail brief, description, or comment reply.
2. **Never copy-paste `RefrenceReels/`**: treat those three videos purely as style, pacing, framing, and narrative-structure inspiration. Every generated story, character setup, twist, and visual beat must be original.
3. **Always run the deterministic Python lint/score tools before finalizing deliverables**:
   - `python src/yt_tools/hookscore.py` on hooks (write 5, keep top 2)
   - `python src/yt_tools/title.py` on title + thumbnail pairings (write 10, keep top 3; never repeat title words on thumbnail; max 3 thumbnail words)
   - `python src/yt_tools/deadair.py` on `.srt` transcripts to produce tight EDLs
   - `python src/yt_tools/chapters.py` on Long-form `.srt` transcripts (`00:00` start, `>=3` chapters, `>=10s` each)
   - `python src/yt_tools/retention.py` on Studio retention CSV exports
   - `python src/yt_tools/swipe.py` on collected competitor/niche videos (`>=4` per channel)
4. **Never invent numbers or stats** in analytics, viral research, or claims. If live YouTube API or `yt-dlp` data is unavailable, state clearly what is cached vs live.
5. **Safe publishing default**: Default upload mode is `scheduled` (`privacyStatus="private"` + ISO `publishAt` computed by `src/yt_studio/best_time.py`), unless explicitly overridden to `public` or `dry-run`.
6. **Code quality & workspace paths**: Keep production assets under `output/episodes/` and `output/shorts/`, credentials under `credentials/` (gitignored), and tests under `tests/`.
