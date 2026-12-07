"""Viral animated story niche scout using yt-dlp (public listings) + swipe.py outlier math."""
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import ROOT_DIR, load_config

YT_TOOLS_DIR = ROOT_DIR / "src" / "yt_tools"
if str(YT_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(YT_TOOLS_DIR))

from hookscore import classify as classify_hook, score as score_hook  # noqa: E402
from swipe import rank_outliers  # noqa: E402
from title import check as lint_title  # noqa: E402

with open(YT_TOOLS_DIR / "hooks.json", encoding="utf-8") as _hf:
    _HOOK_FORMULAS: list[dict[str, Any]] = json.load(_hf).get("hooks", [])


def _extract_viral_breakdown(row: dict[str, Any]) -> dict[str, Any]:
    """Dissect title, 21-formula hook, thumbnail angle, story structure, and WHY it went viral."""
    title = str(row.get("title", "")).strip()
    subgenre = infer_subgenre(title)
    title_eval = lint_title(title)
    _parts, hook_verdict, formula_name, _hits = score_hook(title)
    hook_formula = formula_name if formula_name and formula_name != "Unclassified" else "The Mystery / Unexplained Event"

    low = title.lower()
    why_drivers: list[str] = []
    if any(k in low for k in ("chakwa", "kuan", "chudail", "dadi", "nani", "kala jadu", "pahaad", "gaon", "peepal", "bhoot")):
        why_drivers.append("Formula hit: Pre-Existing Village Belief + Domestic Elder Warning + Broken Prohibition")
    if any(k in low for k in ("job", "guard", "mall", "hospital", "lighthouse", "forest", "rule", "niyam", "never break")):
        why_drivers.append("Formula hit: High-tension Night Shift Job Rules where breaking 1 rule triggers terror")
    if any(ch.isdigit() for ch in title):
        why_drivers.append("Concrete time/rule number anchor breaks generic vagueness in feed")
    if "?" in title or any(k in low for k in ("kyun", "kaise", "kaun", "why", "secret", "asli", "kya")):
        why_drivers.append("Open curiosity loop compels viewer to stay past the 0:15 retention cliff")
    if any(k in low for k in ("e3", "part", "ep", "true", "outbreak", "day 1", "16+")):
        why_drivers.append("Serialized episode badge triggers binge-watching and Part-2 demand")
    if not why_drivers:
        why_drivers.append("High-contrast mystery premise with clear visual threat in feed")

    if subgenre == "village_folklore_prohibition":
        thumb_blueprint = "Split eerie peepal tree / stone kuan on left vs trembling Dadi or shocked cartoon face ('PAAS MAT JAANA')"
        structure = "0-5s Pre-Existing Belief Hook -> Dadi/Elder Domestic Prohibition -> Midnight Rule Break -> Terrifying Folklore Twists"
        adaptation_angle = "Original Indian village mystery (kuan, peepal, kala jadu chowk, pahad) built strictly on Belief + Domestic Reference + Prohibition"
    elif subgenre == "haunted_job_rules":
        thumb_blueprint = "Glowing handwritten night-duty RULE note on left vs wide terrified cartoon eyes ('RULE #3 TOOTA')"
        structure = "Urgent Night Job Joining -> 3 Strict Rules Given -> Strange Event Tests Rule #2 -> Rule-Break Reveal Twist"
        adaptation_angle = "Original night-shift survival job in haunted forest checkpost, coastal lighthouse, locked midnight mall, or isolated hospital wing"
    elif subgenre == "true_incident_horror":
        thumb_blueprint = "Realistic foggy location landmark left (closed rail station / misty hill trail) vs horrified witness face ('SACCHI GHATNA')"
        structure = "Year/Location Real Anchor -> Local Warning Ignored -> Witness Encounter -> Unexplained Survival Climax"
        adaptation_angle = "Original story inspired by real past witness horror accounts and documented Indian haunted mysteries (Green-$ safe)"
    elif subgenre == "wilderness_survival":
        thumb_blueprint = "Split foggy coastline/lighthouse storm light vs close-up wide-eyed caretaker + warning plaque"
        structure = "0-5s Physical Constraint Hook -> Storm/Lockdown Isolation -> Unexplained Physical Clue -> Earned Escape Twist"
        adaptation_angle = "Isolated stormy lighthouse or snowbound forest watchtower where physical evidence proves another person is inside"
    elif subgenre == "night_commute_horror":
        thumb_blueprint = "Dark highway/cabin interior window reflection vs startled traveler + dashboard warning light"
        structure = "Late-Night Breakdown -> Fuel/Signal Constraint -> Unmarked Checkpost/Passenger Clue -> Logical Escape Move"
        adaptation_angle = "Desolate midnight highway breakdown or locked last-train car with realistic human betrayal stakes"
    elif subgenre == "rules_horror":
        thumb_blueprint = "Glowing station rule/safety board on left vs trembling eyes on right + 'MAT KHOLNA'"
        structure = "Cold Open Emergency Rule -> Real Physical Reason Behind Rule #1 -> Forced Dilemma -> Smart Twist"
        adaptation_angle = "Dam/substation or hostel night-duty protocol where each rule hides a practical survival hazard"
    elif subgenre == "locked_building_entity":
        thumb_blueprint = "Red emergency lock indicator on cold storage/basement door vs flashlight beam"
        structure = "Shift Lock-In -> Oxygen/Temperature Countdown -> Footprints/Camera Clue -> Earned Survival Escape"
        adaptation_angle = "Trapped overnight inside a locked warehouse, cellar, or multi-floor building during an emergency shutdown"
    else:
        thumb_blueprint = "Apartment peephole/barricaded door vs hallway silhouette + stark cyan-vs-crimson divider"
        structure = "Rapid Outbreak Containment -> Resource Rationing (Water/Battery) -> Neighbor Peephole Deception -> Escalation Climax"
        adaptation_angle = "Grounded Day-1 quarantine apartment or roof rescue survival where trust & acoustic discipline decide survival"

    return {
        "channel": row.get("channel", ""),
        "title": title,
        "views": int(row.get("views", 0)),
        "url": row.get("url", ""),
        "subgenre": subgenre,
        "title_score": title_eval.get("score", 0),
        "title_chars": title_eval.get("chars", len(title)),
        "inferred_hook_formula": hook_formula,
        "hook_verdict": hook_verdict,
        "thumbnail_blueprint": thumb_blueprint,
        "story_structure": structure,
        "why_viral": why_drivers,
        "original_adaptation_angle": adaptation_angle,
    }


_REAL_LIFE_WITNESS_CASES: list[dict[str, str]] = [
    {
        "genre": "true_incident_horror",
        "topic": "1967 Begunkodor Closed Railway Station Witness Account — Station Master Ki Aakhri Diary Aur Raat 11:30 Baje Platform Par Safed Parchhaai (Real Past Mystery + Belief + Prohibition)",
    },
    {
        "genre": "true_incident_horror",
        "topic": "Kurseong Dow Hill Forest School Winter Guard Account — Barf Mein Chalne Ki Awaaz Aur Corridor Peeche Mudne Ki Manaahi (Real Past Witness + Domestic + Prohibition)",
    },
    {
        "genre": "true_incident_horror",
        "topic": "Dumas Beach Black Sand 01:00 AM True Tourist Account — Samundar Kinare Kaam Kaan Mein Naam Pukarne Wali Awaaz (Real Past Experience + Belief + Prohibition)",
    },
    {
        "genre": "true_incident_horror",
        "topic": "Jaisalmer Kuldhara Sunset Gate Lockdown Experience — Suraj Dhalne Ke Baad Gadi Kharab Hone Par Darwaza Na Kholne Ki Shart (Real Past Incident + Belief + Prohibition)",
    },
    {
        "genre": "true_incident_horror",
        "topic": "2018 NH-33 Night Driver Dashcam True Account — Petrol Pump Ke Paas Safed Saree Lift Maangne Wali Aurat Ka Sach (Real Past Witness + Domestic + Prohibition)",
    },
    {
        "genre": "true_incident_horror",
        "topic": "Mussoorie Lambi Dehar Mines Night Trek Experience — Purani Khadaan Ke Bahar Khansi Ki Awaaz Aur Wapas Mudne Ka Niyam (Real Past Mystery + Belief + Prohibition)",
    },
]


def _build_researched_topic_pool(dissections: list[dict[str, Any]]) -> list[dict[str, str]]:
    """Synthesize fresh original story topics from live YouTube viral outliers + real-life past witness accounts."""
    pool: list[dict[str, str]] = []
    seen: set[str] = set()
    # Interleave live trending YouTube creator angles with researched real-life witness cases
    idx_real = 0
    for d in dissections[:8]:
        title = str(d.get("title") or "").strip()
        sg = str(d.get("subgenre") or "village_folklore_prohibition")
        hf = str(d.get("inferred_hook_formula") or "The Warning")
        if title:
            synth = (
                f"Trending Research Spin ({sg}, {hf}): Original Hindi story inspired by viral interest in "
                f"'{title[:55]}' — built strictly on Pre-Existing Belief + Domestic Reference + Prohibition (never copy plot)"
            )
            key = synth.lower()
            if key not in seen:
                seen.add(key)
                pool.append({"genre": sg, "topic": synth, "source": "live_yt_research", "reference_views": str(d.get("views", 0))})
        if idx_real < len(_REAL_LIFE_WITNESS_CASES):
            rc = _REAL_LIFE_WITNESS_CASES[idx_real]
            idx_real += 1
            if rc["topic"].lower() not in seen:
                seen.add(rc["topic"].lower())
                pool.append({"genre": rc["genre"], "topic": rc["topic"], "source": "real_life_witness_research"})
    while idx_real < len(_REAL_LIFE_WITNESS_CASES):
        rc = _REAL_LIFE_WITNESS_CASES[idx_real]
        idx_real += 1
        if rc["topic"].lower() not in seen:
            seen.add(rc["topic"].lower())
            pool.append({"genre": rc["genre"], "topic": rc["topic"], "source": "real_life_witness_research"})
    return pool


def analyze_viral_playbook(rows: list[dict[str, Any]], ranked: dict[str, Any]) -> dict[str, Any]:
    """Build a structured non-copying viral playbook (titles, 21-hook map, thumbnails, structure) for story_engine."""
    top_pool = ranked.get("outliers") or sorted(rows, key=lambda r: -int(r.get("views", 0)))
    dissections = [_extract_viral_breakdown(r) for r in top_pool[:10]]
    formula_counts: dict[str, int] = {}
    subgenre_counts: dict[str, int] = {}
    for d in dissections:
        hf = d["inferred_hook_formula"]
        sg = d["subgenre"]
        formula_counts[hf] = formula_counts.get(hf, 0) + 1
        subgenre_counts[sg] = subgenre_counts.get(sg, 0) + 1

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "top_hook_formulas": sorted(formula_counts.items(), key=lambda kv: -kv[1]),
        "hot_subgenres": sorted(subgenre_counts.items(), key=lambda kv: -kv[1]),
        "available_21_formulas": [{"id": f["id"], "name": f["name"], "shape": f["shape"]} for f in _HOOK_FORMULAS],
        "viral_examples_analyzed": dissections,
        "researched_topic_pool": _build_researched_topic_pool(dissections),
    }


def _ytdlp_search(query: str, max_results: int = 12) -> list[dict[str, Any]]:
    """Fetch public YouTube search results via yt-dlp without login or cookies."""
    cmd = [
        sys.executable, "-m", "yt_dlp",
        f"ytsearch{max_results}:{query}",
        "--flat-playlist", "--dump-single-json", "--no-warnings", "--ignore-errors",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=45, check=False)
    if proc.returncode != 0 or not proc.stdout.strip():
        return []
    try:
        data = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return []
    rows = []
    for entry in data.get("entries", []) or []:
        if not entry:
            continue
        views = entry.get("view_count")
        ch = entry.get("channel") or entry.get("uploader")
        if views is None or not ch:
            continue
        rows.append({
            "channel": ch,
            "title": entry.get("title", ""),
            "views": int(views),
            "url": entry.get("url") or f"https://www.youtube.com/watch?v={entry.get('id', '')}",
            "duration": entry.get("duration"),
            "query": query,
        })
    return rows


def _ytdlp_channel_recent(channel_url: str, max_videos: int = 15) -> list[dict[str, Any]]:
    cmd = [
        sys.executable, "-m", "yt_dlp",
        channel_url,
        "--flat-playlist", "--playlist-end", str(max_videos),
        "--dump-single-json", "--no-warnings", "--ignore-errors",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=45, check=False)
    if proc.returncode != 0 or not proc.stdout.strip():
        return []
    try:
        data = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return []
    ch_name = data.get("channel") or data.get("uploader") or data.get("title") or "Unknown"
    rows = []
    for entry in data.get("entries", []) or []:
        if not entry:
            continue
        views = entry.get("view_count")
        if views is None:
            continue
        vid_id = entry.get("id", "")
        rows.append({
            "channel": ch_name,
            "title": entry.get("title", ""),
            "views": int(views),
            "url": entry.get("url") or f"https://www.youtube.com/watch?v={vid_id}",
            "duration": entry.get("duration"),
        })
    return rows


def infer_subgenre(title: str) -> str:
    t = title.lower()
    if any(k in t for k in ("real", "sacchi", "true", "incident", "past", "witness", "begunkodor", "kuldhara", "dumas", "dow hill", "kurseong", "bhangarh", "ghatna")):
        return "true_incident_horror"
    if any(k in t for k in ("kuan", "chudail", "dadi", "nani", "kala jadu", "pahaad", "peepal", "gaon", "chakwa", "folklore", "bhoot", "tantrik")):
        return "village_folklore_prohibition"
    if any(k in t for k in ("job", "rule", "rules", "niyam", "never break", "mall", "lighthouse", "hospital", "watchman", "guard", "ranger", "shift", "mat dekhna")):
        return "haunted_job_rules"
    if any(k in t for k in ("zombie", "infected", "outbreak", "quarantine", "apocalypse", "bunker")):
        return "zombie_survival"
    if any(k in t for k in ("bus", "train", "metro", "cab", "uber", "drive", "highway")):
        return "night_commute_horror"
    if any(k in t for k in ("cyclone", "storm", "mountain", "forest", "snow", "bike", "fuel", "survival", "island", "cabin", "bypass", "tapri", "dhaba")):
        return "wilderness_survival"
    return "locked_building_entity"


def scan_viral_niches(
    queries: list[str] | None = None,
    channel_urls: list[str] | None = None,
    min_multiple: float = 1.5,
    out_dir: Path | None = None,
) -> dict[str, Any]:
    """Discover high-performing animated survival/horror formats ranked by own-channel median multiple."""
    cfg = load_config()
    queries = queries or cfg["channel"]["niches"]
    out_dir = out_dir or (ROOT_DIR / cfg["paths"]["viral_cache"])
    out_dir.mkdir(parents=True, exist_ok=True)

    collected: list[dict[str, Any]] = []
    for q in queries:
        collected.extend(_ytdlp_search(q, max_results=12))

    # For channels found in search that have < 4 videos, optionally enrich if channel_urls provided
    for cu in (channel_urls or []):
        collected.extend(_ytdlp_channel_recent(cu, max_videos=15))

    # Deduplicate by URL
    seen_urls: set[str] = set()
    unique_rows: list[dict[str, Any]] = []
    for r in collected:
        u = r.get("url", "")
        if u and u in seen_urls:
            continue
        seen_urls.add(u)
        unique_rows.append(r)

    ranked = rank_outliers(unique_rows, min_multiple=min_multiple) if unique_rows else {
        "total_videos": 0, "channels": 0, "outliers": [], "skipped_thin_channels": [],
    }

    # Recommend top subgenre based on outliers or fallback to configured priorities
    subgenre_scores: dict[str, float] = {}
    for o in ranked.get("outliers", []):
        sg = infer_subgenre(o["title"])
        subgenre_scores[sg] = subgenre_scores.get(sg, 0.0) + float(o["multiple"])

    playbook = analyze_viral_playbook(unique_rows, ranked)
    if not subgenre_scores and playbook.get("hot_subgenres"):
        recommended_subgenre = playbook["hot_subgenres"][0][0]
    else:
        recommended_subgenre = (
            max(subgenre_scores.items(), key=lambda kv: kv[1])[0]
            if subgenre_scores
            else "wilderness_survival"
        )

    report = {
        "scanned_at": datetime.now(timezone.utc).isoformat(),
        "source": "live_ytdlp" if unique_rows else "offline_no_live_results",
        "collected_count": len(unique_rows),
        "ranked": ranked,
        "subgenre_scores": subgenre_scores,
        "recommended_subgenre": recommended_subgenre,
        "playbook_summary": {
            "top_hook_formulas": playbook.get("top_hook_formulas", [])[:5],
            "hot_subgenres": playbook.get("hot_subgenres", [])[:5],
            "top_viral_examples": [
                {"title": ex["title"], "views": ex["views"], "hook_formula": ex["inferred_hook_formula"], "why_viral": ex["why_viral"]}
                for ex in playbook.get("viral_examples_analyzed", [])[:3]
            ],
        },
        "note": (
            "Ranked by own-channel median multiple (requires >=4 videos per channel)."
            if ranked.get("outliers")
            else "No channel met >=4 videos with >=min_multiple in live search; top-viewed reverse-engineered entries saved in viral_playbook.json."
        ),
    }

    (out_dir / "collected_raw.json").write_text(json.dumps(unique_rows, indent=2, ensure_ascii=False), encoding="utf-8")
    (out_dir / "viral_playbook.json").write_text(json.dumps(playbook, indent=2, ensure_ascii=False), encoding="utf-8")
    (out_dir / "viral_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return report


def main() -> None:
    report = scan_viral_niches()
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
