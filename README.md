# Horror Studio AI — Autonomous Multi-Agent 3D & 2D Video Studio

An end-to-end automated creator studio that scouts public YouTube topic signals, scripts original Hindi/Hinglish suspense, mystery & thriller horror stories, synthesizes multi-character voiceovers and horror SFX, renders **3D Three.js** animated Shorts (with automatic 2D fallback), layers **Whisper + HyperFrames + Remotion + FFmpeg** horror FX and kinetic captions, checks policy/monetization risks, publishes across YouTube, Instagram & Facebook Reels, and monitors analytics & comments.

> **Privacy:** No channel name, handle, or credentials are stored in this README. Configure your own channel identity in `config/channel_config.json`, `config/voice.md`, `.env`, and GitHub Repository Secrets.

---

## System Architecture

```mermaid
flowchart TD
    subgraph INTEL["1. Topic Scouting & Editorial Layer"]
        CFG["config/channel_config.json & config/voice.md"]
        SCOUT["viral_scout.py + yt-dlp + swipe.py"]
        EDIT["editorial.py (gemini-3.8-flash)"]
        STORY["story_engine.py + hookscore.py + title.py"]
        CFG --> SCOUT --> EDIT --> STORY
    end

    subgraph AUDIO["2. Voiceover, Lip-Sync & Horror SFX Layer"]
        SARVAM["Sarvam AI (3-key failover)"]
        GEMINI["Gemini 3.8 Flash TTS -> Flash-Lite TTS (v1beta)"]
        EDGE["Edge-TTS deep Hindi fallback"]
        SFX["audio_engine.py + sfx_synth.py + FFmpeg"]
        STORY --> SARVAM --> GEMINI --> EDGE --> SFX
    end

    subgraph RENDER["3. 3D Animation & Horror FX Render Layer"]
        THREE["three_d_director.py + Three.js 3D Kit (Playwright Chromium)"]
        WHISPER["Whisper word-level timestamp alignment"]
        HF["hyperframes_renderer.py (GSAP overlays)"]
        REM["remotion_renderer.py (mist, embers, vignette, VHS HUD, kinetic captions)"]
        FFMPEG["FFmpeg H.264 + AAC master encode"]
        THREE --> WHISPER --> HF --> REM --> FFMPEG
        SFX --> THREE
        SFX --> WHISPER
    end

    subgraph PUB["4. SEO, Safety Gate & Multi-Platform Publishing"]
        GUARD["monetization_guard.py"]
        BEST["best_time.py (optimal IST slots)"]
        YT["youtube_api.py (3D Horror SEO + Thumbnail)"]
        META["meta_api.py (IG & FB Reels)"]
        MON["channel_monitor.py + retention.py"]
        FFMPEG --> GUARD --> BEST --> YT
        BEST --> META
        YT --> MON
        META --> MON
    end
```

---

## Key Features

- **3D-Native Animated Shorts (`YT_3D_RENDER=1`):**
  - Renders lip-synced 3D Indian characters (`three_d_kit/tools/cast.py` generates a fresh cast per video), grounded `y=0` / `y=0.35` staging, smooth eased camera/head curves (zero twitchy shaking), sets (`kamra`, `chaukhat`, `rasoi`, `gali`, `peepal`, `haveli`), and props (`aaina` mirror, `diya`, `lantern`, `charpai`, `sandook`, `chulha`).
  - Eliminates daily AI-image `429` quota failures during automated runs.
  - Falls back safely to `SceneAnimationRenderer` 2D horror scenes (never blank frames) if 3D rendering is unavailable.
- **Multi-Provider Hindi Horror Voiceover:**
  1. **Sarvam AI** (`bulbul:v4-flash` / `shubh_hi_stories_dramatic`) with automatic failover across `SARVAM_API_KEY` → `SARVAM_API_KEY_2` → `SARVAM_API_KEY_3` → `SARVAM_BACKUP_API_KEY`.
  2. **Gemini 3.8 Flash TTS (`v1beta`)** with `speechMetadata` style control and automatic failover from `gemini-3.8-flash-tts` → `gemini-3.8-flash-lite-tts` (supports distinct voices per character such as `Orus`, `Leda`, `Kore`, `Puck`, `Fenrir`, `Aoede`).
  3. **Edge-TTS** (`hi-IN-MadhurNeural` pitched `-8Hz`) as final emergency fallback.
- **Whisper + HyperFrames + Remotion + FFmpeg FX Stack:**
  - Exact word-level timestamp alignment via Whisper.
  - Drifting bottom mist, floating dust/crimson embers, breathing dark horror vignette, subtle candlelight flicker, VHS scanlines, blinking `REC` HUD, crimson shock flashes, and yellow → crimson-red active-word kinetic captions.
- **Trending Story Selection & 3D Horror SEO:**
  - Scouts viral public trends via `yt-dlp` and `swipe.py`, then pitches high-retention standalone stories (mirror/doppelgänger, locked-room warnings, village folklore, cursed everyday objects, Indian haunted places & haunted highways) with a 0–3s hook, cause-and-effect suspense beats, fair twist, and debate ending.
  - Automatically generates **3D Horror** YouTube descriptions, tags (`<=15`), and IG/FB hashtags when `YT_3D_RENDER=1`.
- **Deterministic Quality Tools (`src/yt_tools/`):**
  - `hookscore.py` (21 hook formulas), `title.py` (title/thumbnail lint), `deadair.py` (SRT edit decisions), `chapters.py` (YouTube chapter validation), `retention.py` (retention CSV diagnostics), `swipe.py` (within-channel outlier scoring).
- **24/7 Cloud Automation (`.github/workflows/daily_horror_pipeline.yml`):**
  - `workflow_dispatch` with `publish_mode` (`scheduled` / `dry-run`), `force_run`, and optional `topic` override.
  - Installs FFmpeg + Ubuntu Chromium shared libraries, caches Playwright Chromium & Remotion `node_modules`, runs the full unit test suite before publishing, and persists topic rotation & analytics state via `actions/cache`.

---

## Quick Start

### 1. Install Dependencies
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements-cloud.txt
python -m playwright install chromium

cd remotion
npm install --no-audit --no-fund
cd ..
```

### 2. Configure Environment (`.env`)
Copy `.env.example` to `.env` and populate your own keys (never commit `.env` or `credentials/`):
- **Voiceover:** `SARVAM_API_KEY`, `SARVAM_API_KEY_2`, `SARVAM_API_KEY_3`, `GEMINI_API_KEY`
- **Image Fallback (optional 2D mode):** `CLOUDFLARE_ACCOUNT_ID` / `CLOUDFLARE_API_TOKEN` (+ `_2`, `_3`, `_4`)
- **Publishing:** `YOUTUBE_CLIENT_SECRETS`, `YOUTUBE_TOKEN_FILE`, `META_ACCESS_TOKEN`, `META_FB_PAGE_ID`, `META_IG_USER_ID`, `CLOUDINARY_URL`

### 3. Run Pipeline & Tests
```bash
# Run unit test suite (66 tests)
python -m unittest discover -s tests -v

# Dry-run preview (no upload)
YT_3D_RENDER=1 YT_3D_WIDTH=720 YT_REMOTION_RENDER=1 YT_HYPERFRAMES_RENDER=1 \
  python -m src.yt_studio.team_runner --format short --scout --publish dry-run

# Scheduled multi-platform publish (YT/IG/FB)
YT_3D_RENDER=1 YT_3D_WIDTH=720 YT_REMOTION_RENDER=1 YT_HYPERFRAMES_RENDER=1 \
  python -m src.yt_studio.team_runner --format short --scout --publish scheduled --platforms all
```

---

## Repository Structure

```text
├── .github/workflows/daily_horror_pipeline.yml  # Automated cloud runner
├── config/                                      # Channel config, voice guide & hero ref
├── remotion/                                    # Remotion 4.x renderer package.json
├── src/
│   ├── yt_studio/
│   │   ├── audio_engine.py                      # Sarvam (3 keys) -> Gemini 3.8 TTS -> Edge-TTS
│   │   ├── best_time.py                         # Peak IST scheduling & daily lock guard
│   │   ├── cartoon_direction.py                 # 2D art direction & review loop
│   │   ├── channel_monitor.py                   # Analytics & safe comment replies
│   │   ├── editorial.py                         # Daily trending topic pitching & ranking
│   │   ├── hyperframes_renderer.py              # Whisper alignment + GSAP scene overlays
│   │   ├── meta_api.py                          # Instagram & Facebook Reels publishing
│   │   ├── monetization_guard.py                # Pre-upload policy/safety checks
│   │   ├── remotion_renderer.py                 # Horror FX overlays & kinetic captions
│   │   ├── sfx_synth.py                         # Procedural horror sound design
│   │   ├── story_engine.py                      # Script generation & haunted-place catalog
│   │   ├── team_runner.py                       # End-to-end orchestrator & SEO builder
│   │   ├── three_d_director.py                  # Auto-director converting beats -> 3D Three.js
│   │   ├── three_d_kit/                         # Three.js 3D horror engine & tools
│   │   ├── thumbnail_gen.py                     # Thumbnail renderer
│   │   ├── video_composer.py                    # 3D -> HyperFrames -> Remotion -> FFmpeg chain
│   │   ├── viral_scout.py                       # Public trend scouting via yt-dlp
│   │   ├── visual_generator.py                  # 2D fallback & cloud AI image failover
│   │   ├── visual_review.py                     # Multimodal frame review
│   │   ├── weekly_planner.py                    # Weekly calendar generator
│   │   └── youtube_api.py                       # YouTube Data API v3 uploader
│   └── yt_tools/                                # hookscore, title, deadair, chapters, retention, swipe
└── tests/                                       # 66 unit tests
```
