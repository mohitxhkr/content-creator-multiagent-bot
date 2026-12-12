"""Dynamic multi-agent workflow script for Antigravity `run_workflow` tool.

Orchestrates the 8-agent YouTube 2D Animation Team using `phase`, `agent`, `parallel`, and `pipeline`.
"""

fmt = args.get("format", "both")
publish_mode = args.get("publish_mode", "scheduled")
run_scout = bool(args.get("scout", True))

phase("1. Viral Niche Discovery (/yt-viral)")
scout_summary = await agent(
    f"You are yt-viral-scout. Inspect config/channel_config.json and run "
    f"`python -c \"from src.yt_studio.viral_scout import scan_viral_niches; import json; print(json.dumps(scan_viral_niches(), indent=2))\"` "
    f"if scout={run_scout} else check output/viral_research/viral_report.json. "
    f"Return the recommended subgenre (e.g. zombie_survival, night_commute_horror, wilderness_survival) and top 2 original story premises.",
    schema={
        "type": "object",
        "properties": {
            "recommended_subgenre": {"type": "string"},
            "premises": {"type": "array", "items": {"type": "string"}},
        },
        "required": ["recommended_subgenre", "premises"],
    },
    type_name="yt-viral-scout",
    role="Viral Niche Scout",
)
log("Scout picked subgenre:", scout_summary["recommended_subgenre"])

phase("2. Script & Packaging Preparation (/yt-script + /yt-package)")
targets = ["long", "short"] if fmt == "both" else [fmt]

prep_results = await parallel(
    targets,
    lambda f: agent(
        f"You are coordinating script & package validation for format='{f}' in subgenre='{scout_summary['recommended_subgenre']}'. "
        f"Read config/voice.md. Use `src/yt_studio/story_engine.py` (`generate_story_package(fmt='{f}', genre='{scout_summary['recommended_subgenre']}')`) "
        f"and verify its top hooks with `src/yt_tools/hookscore.py` and title+thumb with `src/yt_tools/title.py`. "
        f"Return the winning title, thumbnail text, and winning hook.",
        schema={
            "type": "object",
            "properties": {
                "format": {"type": "string"},
                "title": {"type": "string"},
                "thumb": {"type": "string"},
                "hook": {"type": "string"},
            },
            "required": ["format", "title", "thumb", "hook"],
        },
        type_name="yt-scriptwriter",
        role=f"Script & Package ({f})",
    ),
)
log("Prepared packages:", prep_results)

phase("3. 2D Animation, Audio Mix, Shorts Extraction, Chapters, SEO & Best-Time Schedule")
production_reports = await pipeline(
    targets,
    lambda f: agent(
        f"Run `python -m src.yt_studio.team_runner --format {f} --genre {scout_summary['recommended_subgenre']} --publish {publish_mode}` "
        f"and return the resulting work_dir, video_path, thumbnail_path, duration_sec, and publish_at_utc from episode_report.json.",
        schema={
            "type": "object",
            "properties": {
                "work_dir": {"type": "string"},
                "video_path": {"type": "string"},
                "thumbnail_path": {"type": "string"},
                "duration_sec": {"type": "number"},
                "publish_at_utc": {"type": "string"},
            },
            "required": ["work_dir", "video_path", "thumbnail_path"],
        },
        type_name="yt-animator",
        role=f"2D Producer & Publisher ({f})",
    ),
)

phase("4. Momentum & Channel Audit Check (/yt-audit)")
audit_note = await agent(
    "Run `python -m src.yt_studio.team_runner --check-momentum` and inspect the produced episode_report.json files. "
    "Summarize the single highest-priority next action for the channel.",
    schema={"type": "string"},
    type_name="yt-analyst",
    role="Analytics & Momentum Auditor",
)
log("Final studio summary:", {"produced": production_reports, "audit_note": audit_note})
