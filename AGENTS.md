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
7. **Trending Topic Scouting & Original Adaptation Rule (for finding new topics)**:
   - Before choosing any new unscheduled story topic, scan recently uploaded, high-performing YouTube horror Shorts/videos via `src/yt_studio/viral_scout.py` (`--scout` / `scan_viral_niches`), ranking outliers against each channel's own median (`swipe.py`).
   - Pick the **same core topic/theme or a closely similar premise** as a recently viral YouTube horror video getting strong views, and feed its `viral_examples_analyzed` / `recent_trending_topics` into `editorial.choose_brief` and `story_engine`.
   - **Never copy** the exact plot, title, characters, or scenes from a trending competitor video or `RefrenceReels/`.
   - Always rebuild the adapted topic from scratch using the 3-part formula (**Pre-Existing Belief + Domestic Reference + Prohibition**), a crisp Roman Hinglish **0–3s shock hook** (scored with `hookscore.py` across 21 formulas), **cause-and-effect beats for high audience retention**, and a **looping 1-word debate ending** for comments.
8. **Viral Horror Series & Compulsive Binge-Cliffhanger Rule (for 3-part series)**:
   - Scout which multi-part horror series formats (`Part 1`/`Part 2`/`Day 1`/episodic mysteries) get top YouTube views via `src/yt_studio/viral_scout.py` (`recent_series_trends` / `viral_series_analyzed`), using them strictly for premise inspiration (never copying plots, titles, or characters).
   - Design every 3-part series (`Part 1 -> Part 2 -> Part 3`) as a high-stakes thriller where Part 1 ends at an unbearable breathless reveal/betrayal forcing viewers into Part 2, Part 2 opens directly from that cliffhanger and drops a darker second twist forcing viewers into Part 3, and Part 3 pays off every planted physical clue.
9. **Strict Character Movement & Story-Visual Sync Rule (every 3D video & Short)**:
   - Every beat's 3D set (`kamra`, `chaukhat`, `gali`, `peepal`, `haveli`, `rasoi`), physical prop (`aaina`, `lantern`, `diya`, `sandook`, `matka`, `chappal`), speaking character (`speaker`), facial expression (`expr` -> `exprTo`), and body pose/movement (`reach`, `mouth`, `scared`, `hold`, `pointUp`, `chest`, `stop`) MUST sync directly to the exact Hindi/Hinglish narration of that beat.
   - Never leave characters in a static default pose when the narration describes an action (opening a door, turning back, holding a phone/lantern/chai, whispering, pointing up, or reacting in fear).
10. **Strict Multi-Character Voice & Emotion Rule (every audio generation)**:
    - Always use **multi-character Gemini 3.8 TTS** (`YT_MULTI_CHAR_VOICE=1`) with distinct voices per speaker (`narr`/`Orus`, `beta`/`Puck`, `maa` & `beti`/`Kore`, `dadi`/`Leda`, `chacha`/`Fenrir`, `bhoot_aurat`/`Aoede`), **zero** fallback to `edge-tts` or single-voice TTS.
    - Always inject beat-level **emotion direction** (`tone`: `whisper`, `dread`, `panic`, `shout`, `normal`, plus `jumpscare` shock cue) into every speaker's Gemini TTS `style` metadata so every voice acts out the scene's fear, urgency, or whisper.
11. **Own-Channel Winner Memory & Non-Repeat Rule (every next story)**:
    - Model new daily stories on the **proven winning formula** from our top YouTube upload (`1:18 AM Chakwa Bypass: Ek Hi Tapri 3 Baar Kyun Aayi?`, `1,260` views, **`6.03x` channel median**) + top live `yt-dlp` niche outliers: **exact clock/number + open question (`?`) + Indian highway/landmark loop + domestic object + multi-character cast**.
    - **Never repeat** an already-published story (`load_series_state` / `published_horror_topics.json`). End every new opener with the exact sequel-detector CTA **`"Part 2 chahiye? Comment mein Part 2 chahiye likho."`** (`MIN_VIEWS = 1000` unlocks Part 2; otherwise pick a fresh trending 3D story daily).
12. **Daily Viral Channel Learning Rule (`config/viral_story_patterns.json`)**:
    - Every daily run loads learned storytelling laws from real top Hindi horror outliers (**Khooni Monday**, **Scary Pumpkin**, **Skull Towns**, **Horror Tales** + our own top upload) — cursed everyday object, sealed mystery rules, domestic-request folklore, exact clock/distance loops, silence-before-scare, mature multi-character cast, and logical twist endings.
    - Study **structure & retention mechanics only** — NEVER copy titles, plots, characters, or scenes from any competitor channel.
