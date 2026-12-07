"""Sustainable 7-day Shorts + 2x Long-form YouTube Content Calendar builder driven by viral & channel insights."""
import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from .config import ROOT_DIR, ensure_dirs, load_config

_ROTATING_ARCHETYPES: list[dict[str, str]] = [
    {
        "pillar": "Real-Life Past Witness Incident (True Horror Research)",
        "genre": "true_incident_horror",
        "hook_formula": "The Year Anchor",
        "title_angle": "1967 Closed Railway Station Mystery: Why Trains Never Stopped After Dark",
        "thumb_concept": "Foggy abandoned Indian rail platform left vs wide-eyed witness ('SACCHI GHATNA')",
    },
    {
        "pillar": "Haunted Forest Night Ranger Rules (Job + Rules Horror)",
        "genre": "haunted_job_rules",
        "hook_formula": "Direct Challenge",
        "title_angle": "35,000/Night Pine Forest Ranger Job — Never Break Rule 3",
        "thumb_concept": "CCTV cabin window figure outside left vs frightened eyes right ('RULE #3 TOOTA')",
    },
    {
        "pillar": "Real-Life Mountain & Coast Folklore Account (Past Experience)",
        "genre": "true_incident_horror",
        "hook_formula": "The Warning",
        "title_angle": "Dow Hill Kurseong Footsteps: Why Guards Never Look Back in Winter Fog",
        "thumb_concept": "Snowy mist pine corridor left vs trembling flashlight holder ('PEECHHE KAUN?')",
    },
    {
        "pillar": "Zombie Apocalypse Outbreak Day-1 (Mall / Apartment Lockdown)",
        "genre": "zombie_survival",
        "hook_formula": "The Clock",
        "title_angle": "Zombie Outbreak Day 1: 11:42 PM Jab Pure Mall Ke Gates Lock Hue",
        "thumb_concept": "Infected crowd pressing mall glass left vs trapped boy with crowbar right ('SIRF 1 RAASTA')",
    },
    {
        "pillar": "Village Folklore Prohibition (Belief + Domestic + Rule Inspiration)",
        "genre": "village_folklore_prohibition",
        "hook_formula": "Contrarian Flip",
        "title_angle": "Chauraha Kala Jadu: Nani Ne Amavasya Par Bahar Kadam Rakhne Se Kyun Roka?",
        "thumb_concept": "Glowing sindoor-diya circle on dirt road left vs frightened elder face ('KADAM MAT RAKHNA')",
    },
    {
        "pillar": "Haunted Coastal Lighthouse Shift (Job + Rules Horror)",
        "genre": "haunted_job_rules",
        "hook_formula": "If Then",
        "title_angle": "Got Night Caretaker Job at Haunted Sea Lighthouse — Break Rule 2 & You Stay Forever",
        "thumb_concept": "Spiral lighthouse stairs wet footprints left vs pale face in red beacon ('STEP #2')",
    },
    {
        "pillar": "True Midnight Highway & Abandoned Village Experience (Research)",
        "genre": "true_incident_horror",
        "hook_formula": "Question Open",
        "title_angle": "Kuldhara Sunset Gate & NH-33 True Night Drive Account — Never Roll Window Down",
        "thumb_concept": "Empty sandstone village archway left vs terrified driver staring mirror ('SHEESHA MAT KHOLNA')",
    },
]


def _load_json_safe(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def build_weekly_calendar(
    days: int = 7,
    start_utc: datetime | None = None,
) -> dict[str, Any]:
    """Generate a 7-day daily Shorts + 2x Long weekly calendar scheduled at peak IST publish windows."""
    cfg = load_config()
    dirs = ensure_dirs(cfg)
    sched = cfg.get("schedule", {})
    windows = sched.get("best_publish_windows_ist", {})
    tz_name = cfg.get("channel", {}).get("timezone", "Asia/Kolkata")
    tz = ZoneInfo(tz_name)

    short_slot_hhmm = (windows.get("shorts") or ["20:30"])[2] if len(windows.get("shorts") or []) >= 3 else (windows.get("shorts") or ["20:30"])[0]
    long_slot_hhmm = (windows.get("long_form") or ["20:00"])[1] if len(windows.get("long_form") or []) >= 2 else (windows.get("long_form") or ["20:00"])[0]
    best_long_days = set(windows.get("best_days_long", ["Friday", "Sunday"]))
    # Prefer Friday + Sunday (or first two configured best days) for the 2x/week Long anchor limit
    long_anchor_days = {"Friday", "Sunday"} if {"Friday", "Sunday"}.issubset(best_long_days) else set(list(best_long_days)[:2] or ["Friday", "Sunday"])

    playbook = _load_json_safe(dirs["viral_cache"] / "viral_playbook.json")
    insights = _load_json_safe(dirs["analytics_dir"] / "channel_insights.json")

    winning_pattern = insights.get("winning_pattern") or {}
    winning_sg = winning_pattern.get("winning_subgenre") or (
        (playbook.get("hot_subgenres") or [["wilderness_survival"]])[0][0]
    )
    top_questions = insights.get("top_viewer_questions") or []
    viral_examples = playbook.get("viral_examples_analyzed") or []

    now_utc = start_utc or datetime.now(timezone.utc)
    now_local = now_utc.astimezone(tz)

    sh_h, sh_m = map(int, short_slot_hhmm.split(":"))
    lg_h, lg_m = map(int, long_slot_hhmm.split(":"))

    entries: list[dict[str, Any]] = []
    for day_offset in range(days):
        day_local = now_local + timedelta(days=day_offset)
        day_name = day_local.strftime("%A")
        date_str = day_local.strftime("%Y-%m-%d")
        arch = _ROTATING_ARCHETYPES[day_offset % len(_ROTATING_ARCHETYPES)]

        # Prioritize Part-2 viewer demand / channel winning subgenre on Day 0 & Day 3
        pillar = arch["pillar"]
        title_angle = arch["title_angle"]
        subgenre = arch["genre"]
        if day_offset == 0 and top_questions:
            pillar = f"Viewer Demand Sequel ({winning_sg})"
            title_angle = f"Sequel Answering Top Comment: {top_questions[0][:42]}"
            subgenre = winning_sg
        elif day_offset == 1 and viral_examples:
            ex = viral_examples[0]
            pillar = f"Viral Outlier Spin ({ex.get('subgenre', winning_sg)})"
            title_angle = f"Original Spin on '{ex.get('original_adaptation_angle', title_angle)[:58]}'"
            subgenre = ex.get("subgenre", winning_sg)

        short_dt_local = day_local.replace(hour=sh_h, minute=sh_m, second=0, microsecond=0)
        if short_dt_local <= now_local + timedelta(minutes=20):
            short_dt_local = day_local.replace(hour=22, minute=0, second=0, microsecond=0)
        social_cfg = cfg.get("social", {})
        ig_hhmm = (social_cfg.get("instagram", {}).get("best_publish_windows_ist") or ["19:30"])[1 if len(social_cfg.get("instagram", {}).get("best_publish_windows_ist") or []) >= 2 else 0]
        fb_hhmm = (social_cfg.get("facebook", {}).get("best_publish_windows_ist") or ["18:30"])[1 if len(social_cfg.get("facebook", {}).get("best_publish_windows_ist") or []) >= 2 else 0]
        entries.append({
            "day": day_name,
            "date": date_str,
            "format": "short",
            "publish_at_local": short_dt_local.isoformat(),
            "publish_at_utc": short_dt_local.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "instagram_slot_ist": ig_hhmm,
            "facebook_slot_ist": fb_hhmm,
            "subgenre": subgenre,
            "story_pillar": pillar,
            "hook_formula": arch["hook_formula"],
            "title_angle": title_angle,
            "thumbnail_concept": arch["thumb_concept"],
            "monetization_policy": "GREEN-$ + Meta Originality (No watermarks, <=89s Reels, 100% original 2D comic frames)",
        })

        if day_name in long_anchor_days:
            long_dt_local = day_local.replace(hour=lg_h, minute=lg_m, second=0, microsecond=0)
            if long_dt_local <= now_local + timedelta(minutes=20):
                long_dt_local = (day_local + timedelta(days=7)).replace(hour=lg_h, minute=lg_m, second=0, microsecond=0)
            entries.append({
                "day": day_name,
                "date": long_dt_local.strftime("%Y-%m-%d"),
                "format": "long",
                "publish_at_local": long_dt_local.isoformat(),
                "publish_at_utc": long_dt_local.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "subgenre": winning_sg,
                "story_pillar": f"Weekly Anchor 3-Chapter Anthology ({winning_sg})",
                "hook_formula": "In Media Res + The Reveal",
                "title_angle": "Full 3-Chapter Mystery: Abandoned Landmark Archive (Includes 2 Clip-Ready Shorts)",
                "thumbnail_concept": "Cinematic widescreen split: crimson threat clue left vs hero shock right + glowing badge",
                "monetization_policy": "GREEN-$ (3+ chapters >=10s, clear fictional animation disclaimer, custom 1280x720 thumbnail)",
            })

    entries.sort(key=lambda e: e["publish_at_utc"])
    calendar = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "timezone": tz_name,
        "weekly_targets": {
            "shorts_per_week": sum(1 for e in entries if e["format"] == "short"),
            "long_per_week": sum(1 for e in entries if e["format"] == "long"),
            "shorts_peak_ist": short_slot_hhmm,
            "long_peak_ist": long_slot_hhmm,
        },
        "channel_winner_directive": winning_pattern.get("future_story_directive", ""),
        "schedule": entries,
    }

    json_path = dirs["analytics_dir"] / "weekly_calendar.json"
    md_path = dirs["analytics_dir"] / "weekly_calendar.md"
    json_path.write_text(json.dumps(calendar, indent=2, ensure_ascii=False), encoding="utf-8")

    channel_name = cfg.get("channel", {}).get("name", "LateNight Scares")
    md_lines = [
        f"# {channel_name} Weekly Viral Content Calendar ({tz_name})",
        "",
        f"- **Shorts & Reels Target**: {calendar['weekly_targets']['shorts_per_week']}/week (YT `{short_slot_hhmm}` | IG `{social_cfg.get('instagram', {}).get('best_publish_windows_ist', ['19:30'])[1] if len(social_cfg.get('instagram', {}).get('best_publish_windows_ist', [])) >= 2 else '19:30'}` | FB `{social_cfg.get('facebook', {}).get('best_publish_windows_ist', ['18:30'])[1] if len(social_cfg.get('facebook', {}).get('best_publish_windows_ist', [])) >= 2 else '18:30'}` IST)",
        f"- **Long Anchors Target**: {calendar['weekly_targets']['long_per_week']}/week (Peak IST: `{long_slot_hhmm}` on {', '.join(sorted(long_anchor_days))})",
        f"- **Active Channel Feedback**: {calendar['channel_winner_directive'] or 'Rotating viral folklore + urban anomaly pillars'}",
        "",
        "| Date | Day | Format | YT / IG / FB Slots | Story Pillar | Hook Formula | Title Angle |",
        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    for e in entries:
        ist_hhmm = e["publish_at_local"].split("T")[1][:5]
        slot_str = (
            f"YT `{ist_hhmm}` / IG `{e.get('instagram_slot_ist', '19:30')}` / FB `{e.get('facebook_slot_ist', '18:30')}`"
            if e["format"] == "short"
            else f"YT `{ist_hhmm} IST`"
        )
        md_lines.append(
            f"| {e['date']} | {e['day']} | **{e['format'].upper()}** | {slot_str} | {e['story_pillar']} | {e['hook_formula']} | {e['title_angle']} |"
        )
    md_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    return {"calendar": calendar, "json_path": str(json_path), "md_path": str(md_path)}


def main() -> None:
    parser = argparse.ArgumentParser(description="Build 7-day Shorts + Long YouTube Content Calendar")
    parser.add_argument("--days", type=int, default=7)
    args = parser.parse_args()
    res = build_weekly_calendar(days=args.days)
    print(json.dumps({"json_path": res["json_path"], "md_path": res["md_path"], "targets": res["calendar"]["weekly_targets"]}, indent=2))


if __name__ == "__main__":
    main()
