"""Sustainable 7-day Shorts + 2x Long-form YouTube Content Calendar builder driven by viral & channel insights."""
import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from . import editorial
from .best_time import next_best_social_slots
from .config import ensure_dirs, load_config
from .story_engine import eligible_sequel


def scheduled_story(day: str | None = None) -> dict[str, Any] | None:
    """Use the same dated editorial brief for the calendar and cloud render."""
    if day is None:
        day = datetime.now(ZoneInfo("Asia/Kolkata")).date().isoformat()
    path = Path(__file__).resolve().parents[2] / "config" / "survival_week.json"
    story = json.loads(path.read_text(encoding="utf-8")).get(day)
    if not story:
        return None
    for number, beat in enumerate(story["beats"], 1):
        reveal = number == story["reveal"]
        beat.setdefault("scene", story["scene"])
        if not beat.get("directed"):
            beat["prompt"] = f'{story["topic"]}, India at midnight. {beat["prompt"]}'
        beat.setdefault("camera", "shake" if reveal else ("zoom_in", "pan_left", "zoom_out", "pan_right")[number % 4])
        beat["tone"] = "panic" if reveal else ("whisper" if number in (1, story["reveal"] - 1) else "dread")
        beat["sfx"] = "slam" if reveal else {1: "sting", 5: "tick", 8: "heartbeat", story["reveal"] - 1: "riser"}.get(number)
        beat["pause_after"] = 0.28 if number == story["reveal"] - 1 else 0.06
    return story

_ROTATING_ARCHETYPES: list[dict[str, str]] = [
    {
        "pillar": "Fictional Railway Folklore Mystery",
        "genre": "true_incident_horror",
        "hook_formula": "The Year Anchor",
        "title_angle": "Closed Railway Platform Mystery: The Arrival Time That Changed Overnight",
        "thumb_concept": "Foggy abandoned rail platform left vs original animated character reacting to a clock clue",
    },
    {
        "pillar": "Haunted Forest Night Ranger Rules (Job + Rules Horror)",
        "genre": "haunted_job_rules",
        "hook_formula": "Direct Challenge",
        "title_angle": "Pine Forest Ranger Night Shift — The Warning Hidden in Rule 3",
        "thumb_concept": "CCTV cabin window figure outside left vs frightened eyes right ('RULE #3 TOOTA')",
    },
    {
        "pillar": "Fictional Mountain Folklore Mystery",
        "genre": "true_incident_horror",
        "hook_formula": "The Warning",
        "title_angle": "Dow Hill Folklore: The Footprints Crossing a Closed Corridor",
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
        "pillar": "Fictional Highway and Village Folklore Mystery",
        "genre": "true_incident_horror",
        "hook_formula": "Question Open",
        "title_angle": "Kuldhara Folklore: The Gate That Would Not Open After Sunset",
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

    short_slot_hhmm = (windows.get("shorts") or ["21:30"])[-1]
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
    viral_examples = playbook.get("viral_examples_analyzed") or []
    sequel = eligible_sequel(insights)

    now_utc = start_utc or datetime.now(timezone.utc)
    now_local = now_utc.astimezone(tz)

    lg_h, lg_m = map(int, long_slot_hhmm.split(":"))

    entries: list[dict[str, Any]] = []
    for day_offset in range(days):
        day_local = now_local + timedelta(days=day_offset)
        day_name = day_local.strftime("%A")
        date_str = day_local.strftime("%Y-%m-%d")
        arch = _ROTATING_ARCHETYPES[day_local.date().toordinal() % len(_ROTATING_ARCHETYPES)]

        planned = scheduled_story(date_str)
        requested = sequel if not planned and day_offset == 0 else None
        pillar = arch["pillar"]
        title_angle = arch["title_angle"]
        subgenre = arch["genre"]
        if planned:
            pillar = planned["topic"]
            title_angle = planned["title"]
            subgenre = planned["genre"]
        elif day_local.date() >= editorial.START and day_local.weekday() in editorial.SERIES_DAYS:
            pillar = "Continue the active series or rank new series and standalone ideas"
            title_angle, subgenre = "Chosen at generation", "automatic"
        elif requested:
            pillar = "Viewer-requested Part 2 finale"
            title_angle = requested["topic"]
            subgenre = requested["genre"]
        elif day_local.date() >= editorial.START:
            pillar = "Rank original standalone ideas"
            title_angle, subgenre = "Chosen at generation", "automatic"
        elif day_offset == 1 and viral_examples:
            ex = viral_examples[0]
            pillar = f"Viral Outlier Spin ({ex.get('subgenre', winning_sg)})"
            title_angle = f"Original Spin on '{ex.get('original_adaptation_angle', title_angle)[:58]}'"
            subgenre = ex.get("subgenre", winning_sg)

        launch = day_local.replace(hour=19, minute=50, second=0, microsecond=0)
        slots = next_best_social_slots(now_utc=max(launch, now_local).astimezone(timezone.utc), cfg=cfg)
        short_dt_local = datetime.fromisoformat(slots["youtube"]["publish_at_local"])
        ig_hhmm = ("After render" if cfg["publishing"]["instagram_immediate_on_schedule"]
                   else slots["instagram"]["publish_at_local"][11:16])
        fb_hhmm = slots["facebook"]["publish_at_local"][11:16]
        entries.append({
            "day": day_name,
            "date": date_str,
            "format": "short",
            "story_id": planned["id"] if planned else None,
            "publish_at_local": short_dt_local.isoformat(),
            "publish_at_utc": short_dt_local.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "instagram_slot_ist": ig_hhmm,
            "facebook_slot_ist": fb_hhmm,
            "subgenre": subgenre,
            "story_pillar": pillar,
            "hook_formula": planned["hooks"][0] if planned else "Chosen at generation" if day_local.date() >= editorial.START else arch["hook_formula"],
            "title_angle": title_angle,
            "thumbnail_concept": planned["thumb_prompt"] if planned else "Chosen at generation" if day_local.date() >= editorial.START else arch["thumb_concept"],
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
        "channel_winner_directive": "" if all(e.get("story_id") for e in entries if e["format"] == "short")
                                    else winning_pattern.get("future_story_directive", ""),
        "schedule": entries,
    }

    json_path = dirs["analytics_dir"] / "weekly_calendar.json"
    md_path = dirs["analytics_dir"] / "weekly_calendar.md"
    json_path.write_text(json.dumps(calendar, indent=2, ensure_ascii=False), encoding="utf-8")

    channel_name = cfg.get("channel", {}).get("name", "LateNight Scares")
    md_lines = [
        f"# {channel_name} weekly calendar ({tz_name})",
        "",
        f"- {calendar['weekly_targets']['shorts_per_week']} Shorts and Reels planned. All times are IST. Final slots depend on render completion.",
        "- Series continue in order on Tuesdays, Thursdays and Saturdays after confirmed YouTube uploads.",
        "- An unplanned Part 2 needs at least 1,000 YouTube views and a viewer asking for it on that same upload.",
        "- Long videos are suggestions only. The daily workflow produces one Short.",
        "",
        "| Date | Day | Format | YouTube / Instagram / Facebook | Story | Opening | Title |",
        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    for e in entries:
        ist_hhmm = e["publish_at_local"].split("T")[1][:5]
        slot_str = (
            f"YT `{ist_hhmm}` / IG `{e.get('instagram_slot_ist', '19:30')}` / FB `{e.get('facebook_slot_ist', '18:30')}`"
            if e["format"] == "short"
            else f"YT `{ist_hhmm} IST`"
        )
        label = "Short" if e["format"] == "short" else "Long idea"
        cells = [e["date"], e["day"], f"**{label}**", slot_str, e["story_pillar"], e["hook_formula"], e["title_angle"]]
        md_lines.append("| " + " | ".join(str(cell).replace("|", "\\|").replace("\n", " ") for cell in cells) + " |")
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
