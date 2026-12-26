# Horror Studio AI — Autonomous Multi-Agent 3D & 2D Social Video Studio

An end-to-end creator studio that samples public YouTube topic signals, scripts original Hindi/Hinglish 2D suspense stories, synthesizes narration and horror audio, renders 24fps comic videos, creates video-referenced thumbnails, checks configured policy risks, publishes across YouTube and Meta, and monitors channel analytics and comments. Trend and packaging scores are heuristics; they cannot predict or guarantee views.

> Visually and narratively paced after the 2D reels in `RefrenceReels/` while enforcing 100% original scripts, twists, and characters on every episode.

---

## Table of Contents

1. [System Architecture](#-system-architecture)
2. [End-to-End Multi-Agent Workflow](#-end-to-end-multi-agent-workflow)
3. [Detailed Breakdown of All 9 Agents](#-detailed-breakdown-of-all-9-agents)
4. [High-CTR Thumbnail Composition Pipeline](#-high-ctr-thumbnail-composition-pipeline)
5. [YPP Monetization & Safety Guardrails (Green-$)](#-ypp-monetization--safety-guardrails-green-)
6. [Beginner Quick Start Guide](#-beginner-quick-start-guide)
7. [Weekly Content Calendar & Automation](#-weekly-content-calendar--automation)
8. [Free Cloud Deployment Notes](#-free-cloud-deployment-notes)
9. [Repository Structure & CLI Reference](#-repository-structure--cli-reference)
10. [Verification & Tests](#-verification--tests)

---

## System Architecture

```mermaid
flowchart TD
    subgraph INTEL["1. Daily Intelligence & Planning Layer"]
        CFG["config/channel_config.json & config/voice.md"]
        SCOUT["src/yt_studio/viral_scout.py + yt-dlp + swipe.py"]
        PLAYBOOK["output/viral_research/viral_playbook.json"]
        INSIGHTS["output/analytics/channel_insights.json"]
        PLANNER["src/yt_studio/weekly_planner.py"]
        CAL["output/analytics/weekly_calendar.md & .json"]

        CFG --> SCOUT
        SCOUT --> PLAYBOOK
        PLAYBOOK --> PLANNER
        INSIGHTS --> PLANNER
        PLANNER --> CAL
    end

    subgraph CREATE["2. Story, Packaging & Production Layer"]
        STORY["src/yt_studio/story_engine.py + hooks.json + hookscore.py"]
        TITLE["src/yt_tools/title.py"]
        ART["image-generator / visual_generator.py"]
        AUDIO["audio_engine.py + Sarvam Bulbul v4 Flash + sfx_synth.py"]
        DEADAIR["src/yt_tools/deadair.py"]
        COMP["video_composer.py + FFmpeg 24fps"]
        THUMB["src/yt_studio/thumbnail_gen.py"]

        PLAYBOOK --> STORY
        INSIGHTS --> STORY
        STORY --> TITLE
        STORY --> ART
        STORY --> AUDIO
        AUDIO --> DEADAIR
        ART --> COMP
        AUDIO --> COMP
        COMP --> THUMB
        ART --> THUMB
    end

    subgraph PUBLISH["3. Multi-Platform Monetization Gate & Staggered Scheduling"]
        CHAPTERS["src/yt_tools/chapters.py"]
        SEO["YouTube SEO + Meta IG/FB Native Captions"]
        GUARD["src/yt_studio/monetization_guard.py"]
        BESTTIME["src/yt_studio/best_time.py: YT / IG / FB IST Slots"]
        YTAPI["src/yt_studio/youtube_api.py"]
        METAAPI["src/yt_studio/meta_api.py: <=89s Reel + FB Schedule + IG Queue"]

        DEADAIR --> CHAPTERS
        TITLE --> SEO
        CHAPTERS --> SEO
        SEO --> GUARD
        COMP --> GUARD
        GUARD -->|"all_platforms_ready & GREEN"| BESTTIME
        BESTTIME --> YTAPI
        BESTTIME --> METAAPI
        THUMB --> YTAPI
        COMP --> METAAPI
    end

    subgraph MONITOR["4. Continuous YT + IG + FB Feedback Loop"]
        MON["src/yt_studio/channel_monitor.py"]
        RET["src/yt_tools/retention.py"]

        YTAPI -->|"YT Stats + Comment Threads"| MON
        METAAPI -->|"Flush Due IG Queue + Meta Comments"| MON
        MON -->|"Platform-Native <30w Auto-Reply"| YTAPI
        MON -->|"IG & FB Safe Auto-Reply"| METAAPI
        MON -->|"Winning Pattern + Viewer Questions"| INSIGHTS
        RET --> INSIGHTS
    end
```

---

## End-to-End Multi-Agent Workflow

```mermaid
sequenceDiagram
    autonumber
    participant Orch as "yt-orchestrator"
    participant Scout as "yt-viral-scout"
    participant Writer as "yt-scriptwriter"
    participant Pack as "yt-packager"
    participant Art as "image-generator + yt-animator"
    participant Edit as "yt-editor-shorts"
    participant Pub as "yt-publisher + monetization_guard"
    participant Analyst as "yt-analyst"

    Orch->>Scout: "Scan trending niches via yt-dlp + swipe.py"
    Scout-->>Orch: "Within-channel outliers (when sample size allows), observed title signals & viral_playbook.json"
    Orch->>Writer: "Draft original Hinglish story using playbook + channel_insights"
    Writer-->>Orch: "Top 2 hooks via hookscore.py + beat JSON sheet"
    Orch->>Pack: "Generate 10 title & thumbnail text candidates"
    Pack-->>Orch: "Zero-duplication winner via title.py"
    Orch->>Art: "Synthesize Sarvam Bulbul v4 voiceover, horror SFX & Image-1 frames"
    Art-->>Orch: "master_audio.wav, transcript.srt, 24fps MP4"
    Orch->>Edit: "Run deadair.py EDL + slice 9:16 Shorts from Longs"
    Edit-->>Pack: "Supply episode key frames + video MP4"
    Pack-->>Pub: "1280x720 video-referenced thumbnail.png"
    Pub->>Pub: "Run monetization_guard, chapters.py, SEO & best_time IST slot"
    Pub-->>Analyst: "Scheduled private + publishAt upload on YouTube"
    Analyst-->>Orch: "Monitor views, auto-reply comments <30w & feed winning pattern back"
```

---

## Detailed Breakdown of All 9 Agents

Eight specialized studio agents are defined under [`.agents/plugins/youtube-studio/agents/`](.agents/plugins/youtube-studio/agents) and paired with Antigravity's built-in visual generator (`image-generator`).

| Agent | Role | Core Skills & Modules | Key Deterministic Check / Output |
| :--- | :--- | :--- | :--- |
| **`yt-orchestrator`** | End-to-end Showrunner & Coordinator | `/yt-plan`, `/yt-orchestrate`, [team_runner.py](src/yt_studio/team_runner.py), [daily_youtube_pipeline.py](workflows/daily_youtube_pipeline.py) | Runs the dated Shorts calendar and checks each upload before publishing. |
| **`yt-viral-scout`** | Niche Outlier & Trend Researcher | `/yt-viral`, [viral_scout.py](src/yt_studio/viral_scout.py), [swipe.py](src/yt_tools/swipe.py) | Uses public `yt-dlp` listings and within-channel comparisons when at least 4 videos are available; records title signals, not causal explanations for views. |
| **`yt-scriptwriter`** | Original Story & Hook Author | `/yt-script`, [story_engine.py](src/yt_studio/story_engine.py), [hookscore.py](src/yt_tools/hookscore.py), [hooks.json](src/yt_tools/hooks.json) | Writes second-person (`"tum"`) Hindi/Hinglish stories using 21 hook patterns; scores candidate hooks and keeps the top two. |
| **`yt-packager`** | Click-Surface Strategist (Title + Thumb) | `/yt-package`, [title.py](src/yt_tools/title.py), [thumbnail_gen.py](src/yt_studio/thumbnail_gen.py) | Scores title+thumbnail pairings (`<= 60` chars, no repeated meaningful words, `<= 3` thumbnail words) and renders video-specific `1280x720` artwork. The score is a heuristic, not a CTR estimate. |
| **`image-generator`** | Bespoke 2D Comic Keyframe Artist | Native Antigravity image generator | Produces consistent `9:16` / `16:9` thick-ink cartoon comic scenes locked strictly to the Part 1 hero (`orange knit beanie`, `olive hoodie`, moody cyan/crimson lighting). |
| **`yt-animator`** | Audio, SFX & 24fps Compositor | `/yt-animate`, [visual_generator.py](src/yt_studio/visual_generator.py), [audio_engine.py](src/yt_studio/audio_engine.py), [sfx_synth.py](src/yt_studio/sfx_synth.py), [video_composer.py](src/yt_studio/video_composer.py) | Synthesizes Sarvam AI Bulbul v4 Flash (`shubh_hi_stories_dramatic`) speech, a loudness-normalized horror bed and foley, then renders 24fps MP4s with camera motion and captions. |
| **`yt-editor-shorts`** | Dead-Air Auditor & Shorts Extractor | `/yt-edit`, `/yt-shorts`, [deadair.py](src/yt_tools/deadair.py) | Detects pauses > `0.45s` in `.srt` transcripts and extracts 20–55s standalone vertical `9:16` Shorts from Long-form episodes (`extract_short_from_long`). |
| **`yt-publisher`** | Monetization Gate, SEO & Scheduler | `/yt-chapters`, `/yt-seo`, [monetization_guard.py](src/yt_studio/monetization_guard.py), [chapters.py](src/yt_tools/chapters.py), [best_time.py](src/yt_studio/best_time.py), [youtube_api.py](src/yt_studio/youtube_api.py) | Validates `00:00` chapters, builds search-snippet descriptions & `<= 15` niche tags, checks YPP Green-`$` compliance, computes optimal IST slot, and uploads `private + publishAt` + custom thumbnail. |
| **`yt-analyst`** | Growth, Retention & Comment Manager | `/yt-retention`, `/yt-comment`, `/yt-audit`, [channel_monitor.py](src/yt_studio/channel_monitor.py), [retention.py](src/yt_tools/retention.py) | Analyzes views/engagement (`channel_insights.json`), pinpoints Hook Leak/Cliffs/Slide, triages comments (`Questions / Corrections / Praise / Bait`), posts `< 30`-word Hinglish replies, and checks requests for a finale against the original YouTube upload. |

---

## High-CTR Thumbnail Composition Pipeline

Every thumbnail is generated **strictly from its respective video's own frames** (never reusing frames from another episode):

```mermaid
flowchart LR
    FRAMES["Episode video_frames or FFmpeg MP4 Keyframe Sample"] --> PICK["_pick_hero_and_climax_frames"]
    PICK --> THREAT["Left Panel: Threat / Mystery Scene (No Closeup Overlap)"]
    PICK --> REACT["Right Panel: Hero Peak Fear / Uncropped Eyes Closeup"]
    THREAT --> SPLIT["_compose_split_high_ctr: Crimson vs Cyan + Jagged Torn Seam"]
    REACT --> SPLIT
    SPLIT -->|"Optional Multimodal"| GEMINI["_try_gemini_frame with Reference Images"]
    GEMINI --> GRADE["_enhance_horror_contrast: Contrast + Mobile Feed Scrim"]
    SPLIT --> GRADE
    GRADE --> SAFE["_detect_subject_region: Find Beanie & Face Mass"]
    SAFE --> TEXT["_stamp_thumb_text: Place 3-Word Headline Opposite Face + Series Pill"]
    TEXT --> OUT["1280x720 thumbnail.png"]
```

---

## YPP Monetization & Safety Guardrails (Green-$)

Implemented in [src/yt_studio/monetization_guard.py](src/yt_studio/monetization_guard.py) (`audit_monetization_compliance`) and integrated directly into [team_runner.py](src/yt_studio/team_runner.py):

1. **Advertiser-Friendly Ad Suitability (`GREEN` vs `YELLOW_RISK`)**
   - Scans the **title, thumbnail text, description, and first 30 seconds** (`early_30s_ad_flags`) for graphic violence/death terms (`maut`, `khoon`, `murder`, `kill`, `dead`, `corpse`, `morgue`, gore).
   - Publishing via `publish_episode_dir` blocks non-`dry-run` uploads whenever `YELLOW_RISK` is detected.
2. **Inauthentic Content Policy Protection (`LOW` Risk)**
   - Enforces distinct per-beat artwork (`visual_uniqueness_ratio`) and flags repetitive AI-slop horror cliché stacking (`shutter + guard + zombie + Rule #1`).
   - Rotates archetypes across Indian folklore (*Chakwa*, abandoned landmarks), urban lift/building paradoxes, CCTV timestamp glitches, and listener-dilemma twists.
3. **Synthetic Content & Made-for-Kids Safety**
   - Stylized 2D comic cartoon art keeps `synthetic_disclosure_required: false`.
   - Every upload description appends `[Original 2D Animated Mystery & Horror Fiction — Made for Entertainment Only]`, and upload status enforces `selfDeclaredMadeForKids: false`.
4. **Safe Publishing Default**
   - Uploads default to **`scheduled`** (`privacyStatus="private"` paired with an optimal UTC `publishAt` computed by [best_time.py](src/yt_studio/best_time.py)), giving you time to inspect the episode before release unless explicitly overridden to `public` or `dry-run`.

---

## Beginner Quick Start Guide

### 1. Prerequisites & Installation
- Python `3.11+` and **FFmpeg** (or `imageio-ffmpeg`)
- Install core studio packages:

```bash
pip install -r requirements.txt
```

### 2. Environment & YouTube API Credentials
Copy `.env.example` to `.env` and configure what you want enabled:

| Variable / File | Purpose | Fallback if Omitted |
| :--- | :--- | :--- |
| `SARVAM_API_KEY` | Enables Sarvam AI **Bulbul v4 Flash** Hindi storytelling narration (`shubh_hi_stories_dramatic`) | Falls back cleanly to `edge-tts` (`hi-IN-MadhurNeural`) |
| `GEMINI_API_KEY` | Enables dynamic Gemini scriptwriting, AI comic frame generation, and smart comment drafting | Falls back to curated Green-`$` story blueprints & procedural renderer |
| `credentials/client_secret.json` | Enables YouTube Data API v3 OAuth (`youtube.upload`, `youtube.force-ssl`, `youtube.readonly`) | Saves `publish_manifest.json` cleanly in `dry-run` mode |
| `META_ACCESS_TOKEN`, `META_IG_USER_ID`, `META_FB_PAGE_ID` | Enables simultaneous Instagram Reels queue publishing + native Facebook Page Reels scheduling & comments | Saves `ig_publish_manifest.json` & `fb_publish_manifest.json` locally |

> Note: Ensure **Intermediate Features (phone verification)** are enabled in YouTube Studio so `thumbnails().set(...)` attaches custom `1280x720` thumbnails via API cleanly. Keep your Google Cloud OAuth Consent Screen status in **Production** mode so your refresh token does not expire after 7 days.

### 3. Everyday Beginner Commands

Run everything locally inside `d:\Project\Content-Creator-Agents` using `.venv\Scripts\python.exe` (Windows) or `.venv/bin/python` (Linux/macOS):

```bash
# 1. Research what horror/mystery formats are viral today (writes output/viral_research/viral_playbook.json)
python -m src.yt_studio.viral_scout

# 2. Generate today's Short locally for preview (dry-run — does NOT upload to YouTube)
python -m src.yt_studio.team_runner --format short --scout --publish dry-run

# 3. Generate a specific serialized episode & schedule simultaneously on YouTube, Instagram & Facebook
python -m src.yt_studio.team_runner --format short --series midnight-chakwa-bypass --part 1 --frames-dir output/chakwa_part1_frames --platforms all --publish scheduled

# 4. Distribute an already-rendered episode folder to specific platforms in their peak IST slots
python -m src.yt_studio.team_runner --publish-dir output/shorts/<episode_folder> --platforms youtube,instagram,facebook --publish scheduled

# 5. Rebuild a 7-day Shorts + Longs calendar (writes output/analytics/weekly_calendar.md)
python -m src.yt_studio.weekly_planner

# 6. Check channel winners, auto-reply (<30w) to safe comments, and refresh calendar
python -m src.yt_studio.channel_monitor --auto-reply --max-replies 5
```

Or simply open this workspace in **Antigravity** and ask in plain English (e.g., *"Make a new Green-$ Short from today's viral trends and show me the preview before scheduling"*).

---

## Weekly Content Calendar & Automation

The [Cloudflare worker](scripts/cloudflare_cron_worker.js) dispatches the [daily workflow](.github/workflows/daily_horror_pipeline.yml) on `main` at **19:50 IST** when deployed with its cron trigger. It produces one Short. With the [configured slots](config/channel_config.json) and a 20-minute scheduling buffer, a render completed between 19:50 and 20:39 IST targets **22:00 IST on YouTube** and **21:00 IST on Facebook**. Instagram publishes immediately after rendering. Later completions use the next available slots.

The calendar and the daily Short use the same [dated scripts](config/survival_week.json). A script for the current IST date takes priority. Run `python -m src.yt_studio.weekly_planner` to refresh the local [calendar](output/analytics/weekly_calendar.md). The Friday and Sunday long videos are optional ideas.

Starting December 14, 2026, Tuesday, Thursday and Saturday can carry a planned trilogy. Zombie Mela runs on December 15, 17 and 19. The runner advances only after a confirmed YouTube upload. Missed chapters carry over to the next series slot. On later open slots the runner ranks original pitches using hook and title checks, recent uploads, channel performance and available topic signals. New trilogies compete with standalones on series days. The remaining days favor standalones. If proposals are unavailable the existing topic planner takes over.

An unplanned Part 2 can be selected if the original has **at least 1,000 YouTube views** and a viewer explicitly asks for it on that same upload. The daily monitor checks up to 100 recent top-level comments per video on the latest 12 uploads. It matches the saved YouTube ID, excludes comments by the channel and ignores previous runs' evidence. Without a saved ID or fresh evidence the cloud job skips that request. An unplanned Part 2 closes the story.

Pushes to `main` and pull requests run [offline verification](.github/workflows/verify_pipeline.yml) without publishing. A manual `dry-run` uses generation services but skips comment replies, uploads and saving production history. A scheduled dispatch that uploads to even one platform records the IST date. If a platform fails, review its manifest before retrying only that destination.

Two optional Antigravity background cron automations can also be enabled in your dashboard:
1. **`Daily Viral YouTube Studio`** (`CRON_TZ=Asia/Kolkata 0 16 * * *`) — runs daily viral research, updates the multi-platform calendar, produces today's clean Green-`$` & Meta-Original Short (plus Fri/Sun Long), builds a `<= 89s` Reels cut, and schedules YouTube Shorts, Instagram Reels, and Facebook Reels at each platform's own optimal IST slot (`--platforms all --publish scheduled`).
2. **`Continuous Channel Monitor & Auto-Reply`** (`CRON_TZ=Asia/Kolkata */30 * * * *`) — flushes due queued Instagram Reels right on peak IST schedule, monitors YouTube + Meta Reels views/engagement (`channel_insights.json`), posts `< 30`-word platform-native Hinglish replies to unanswered Questions/Praise/Corrections while skipping Bait, and updates the weekly calendar.

> Reminder: Local PC automations execute only while your computer is powered on and Antigravity is running; already-uploaded videos set to `scheduled` publish automatically on YouTube's servers even when your PC is off.

---

## Free Cloud Deployment Notes

If you want 24/7 hands-free execution while your laptop is powered off:
- **GitHub Actions (Private Repo)**: GitHub Free provides 2,000 free Linux minutes/month. Install `requirements.txt` lines 1–12 (`edge-tts` through `tzdata`, omitting local GPU libraries `diffusers`/`transformers`/`accelerate`) plus `ffmpeg`, store API keys & OAuth JSON as encrypted Repository Secrets, and schedule workflows for daily production and comment monitoring.
- **Oracle Cloud Always Free VM (`VM.Standard.A1.Flex`)**: Launch an Always Free Ubuntu instance, configure `ffmpeg` + `.venv`, and schedule `viral_scout`, `weekly_planner`, `team_runner`, and `channel_monitor` via `crontab`.

---

## Repository Structure & CLI Reference

```text
Content-Creator-Agents/
├── AGENTS.md                         # Studio operating & compliance rules
├── config/
│   ├── channel_config.json           # Channel identity, TTS/visual backends, IST windows
│   ├── voice.md                      # Hinglish second-person storytelling voice & Green-$ rules
│   └── hero_ref.png                  # Locked hero character visual reference
├── credentials/                      # Gitignored YouTube OAuth client_secret.json & youtube_token.json
├── RefrenceReels/                    # Structural, audio & atmospheric reference reels (never copy scripts)
├── src/
│   ├── yt_studio/
│   │   ├── viral_scout.py            # Live yt-dlp search + swipe.py + viral_playbook.json builder
│   │   ├── story_engine.py           # Serialized story generation using 21 hooks + channel insights
│   │   ├── audio_engine.py           # Sarvam Bulbul v4 Flash + Edge-TTS + -14.2 LUFS horror bed + SRT
│   │   ├── sfx_synth.py              # Procedural horror & RefrenceReels-style foley synthesizer
│   │   ├── visual_generator.py       # Locked Part 1 Image-1 comic renderer + vector HUD scenes
│   │   ├── video_composer.py         # 24fps OpenCV/FFmpeg motion compositor + Short slicer
│   │   ├── thumbnail_gen.py          # Respective-video High-CTR split thumbnail generator & rebuilder
│   │   ├── monetization_guard.py     # YouTube YPP Green-$ & Meta Reels Originality/Watermark auditor
│   │   ├── best_time.py              # Staggered YT/IG/FB IST slot selector + >=2.0x momentum detector
│   │   ├── meta_api.py               # Instagram Reels queue/resumable API + Facebook Reels scheduling & replies
│   │   ├── youtube_api.py            # OAuth2 upload, thumbnails.set, channel stats, comment replies
│   │   ├── channel_monitor.py        # Multi-platform winner learner, IG queue flush & auto-reply daemon
│   │   ├── weekly_planner.py         # 7-day multi-platform Short/Reels + Long content calendar generator
│   │   └── team_runner.py            # End-to-end YT + IG + FB studio runner & --publish-dir distributor
│   └── yt_tools/
│       ├── hooks.json                # 21 proven YouTube hook formulas
│       ├── hookscore.py              # Deterministic hook scorer (Specificity, Address, Stakes, Curiosity, Brevity)
│       ├── title.py                  # Title + thumbnail duplication & mobile truncation linter
│       ├── deadair.py                # Transcript dead-air & retake EDL detector
│       ├── chapters.py               # YouTube chapter validator (00:00 start, >=3 chapters, >=10s each)
│       ├── retention.py              # YouTube Studio retention CSV analyzer (Hook Leak, Cliffs, Slide)
│       └── swipe.py                  # Own-channel median outlier scorer (>=4 videos/channel)
├── workflows/
│   └── daily_youtube_pipeline.py     # Multi-agent orchestration workflow script
├── tests/
│   └── test_studio_tools.py          # 15 automated unit tests covering scoring, TTS, thumbnails, Meta/YPP & planner
└── output/
    ├── analytics/                    # channel_insights.json, replied_comments.json, weekly_calendar.md
    ├── viral_research/               # collected_raw.json, viral_report.json, viral_playbook.json
    ├── series/                       # Published story history and original YouTube IDs
    ├── shorts/                       # Generated 9:16 Short deliverables + reports + thumbnails
    └── episodes/                     # Generated 16:9 Long deliverables + repurposed Shorts
```

### Individual Linting & Diagnostic Tools (`src/yt_tools/`)

```bash
python src/yt_tools/hookscore.py --hook "Tumhare bike par sirf 1 seat hai, par raat 1:18 par peeche dusri aawaz kyun?"
python src/yt_tools/title.py --title "1:18 AM Chakwa Bypass: Ek Hi Tapri 3 Baar Kyun Aayi?" --thumb "MAT MUDNA"
python src/yt_tools/deadair.py output/shorts/<episode>/transcript.srt
python src/yt_tools/chapters.py output/episodes/<episode>/transcript.srt --target 5
python src/yt_tools/retention.py retention.csv --transcript output/episodes/<episode>/transcript.srt
python src/yt_tools/swipe.py output/viral_research/collected_raw.json --min 1.5
```

---

## Verification & Tests

Run the full automated unit test suite to verify the studio pipeline:

```bash
python -m unittest discover -s tests -v
```
