"""Viral animated story niche scout using yt-dlp (public listings) + swipe.py outlier math."""
import json
import re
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


_SERIES_TITLE_RE = re.compile(
    r"\b(?:part|pt|ep|episode|chapter|season|series|s\d+e\d+|day\s*[1-9]\d*|night\s*[1-9]\d*|e\d{2,})\b"
    r"|(?:पार्ट|भाग)\s*[१२३1-9]",
    re.I,
)


def is_series_title(title: str) -> bool:
    """Return True when a title uses serialized Part/Episode/Day/Series framing."""
    return bool(_SERIES_TITLE_RE.search(str(title or "")))


def _extract_viral_breakdown(row: dict[str, Any]) -> dict[str, Any]:
    """Describe observable title and format signals without inferring why views occurred."""
    title = str(row.get("title", "")).strip()
    subgenre = infer_subgenre(title)
    title_eval = lint_title(title)
    _parts, hook_verdict, formula_name, _hits = score_hook(title)
    hook_formula = formula_name if formula_name and formula_name != "Unclassified" else "The Mystery / Unexplained Event"

    low = title.lower()
    why_drivers: list[str] = []
    if any(k in low for k in ("chakwa", "kuan", "chudail", "dadi", "nani", "kala jadu", "pahaad", "gaon", "peepal", "bhoot")):
        why_drivers.append("Observed topic terms: Indian folklore, village, or elder-warning language")
    if any(k in low for k in ("job", "guard", "mall", "hospital", "lighthouse", "forest", "rule", "niyam", "never break")):
        why_drivers.append("Observed topic terms: night-duty setting or stated rules")
    if any(ch.isdigit() for ch in title):
        why_drivers.append("Observed title feature: includes a number or time anchor")
    if "?" in title or any(k in low for k in ("kyun", "kaise", "kaun", "why", "secret", "asli", "kya")):
        why_drivers.append("Possible title curiosity signal: question wording or an unexplained detail")
    if any(k in low for k in ("e3", "part", "ep", "true", "outbreak", "day 1", "16+")):
        why_drivers.append("Observed title feature: serialized or episode framing")
    if not why_drivers:
        why_drivers.append("No strong title pattern detected; views alone do not explain performance")

    if subgenre == "village_folklore_prohibition":
        thumb_blueprint = "Split eerie peepal tree / stone kuan on left vs trembling Dadi or shocked cartoon face ('PAAS MAT JAANA')"
        structure = "0-5s Pre-Existing Belief Hook -> Dadi/Elder Domestic Prohibition -> Midnight Rule Break -> Terrifying Folklore Twists"
        adaptation_angle = "Original Indian village mystery (kuan, peepal, kala jadu chowk, pahad) built strictly on Belief + Domestic Reference + Prohibition"
    elif subgenre == "haunted_job_rules":
        thumb_blueprint = "Glowing handwritten night-duty RULE note on left vs wide terrified cartoon eyes ('RULE #3 TOOTA')"
        structure = "Urgent Night Job Joining -> 3 Strict Rules Given -> Strange Event Tests Rule #2 -> Rule-Break Reveal Twist"
        adaptation_angle = "Original night-shift survival job in haunted forest checkpost, coastal lighthouse, locked midnight mall, or isolated hospital wing"
    elif subgenre == "true_incident_horror":
        thumb_blueprint = "Folklore landmark on left vs original animated character reacting to one impossible but physical clue; label as fiction"
        structure = "Location/Folklore Context -> Domestic Stake -> Testable Clue -> Grounded Survival Choice -> Original Fiction Twist"
        adaptation_angle = "Fictional mystery drawing on public folklore or location atmosphere; no real witness or incident claims without sourced evidence"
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
        "upload_date": str(row.get("upload_date") or ""),
        "multiple": row.get("multiple"),
        "url": row.get("url", ""),
        "subgenre": subgenre,
        "is_series": is_series_title(title),
        "title_score": title_eval.get("score", 0),
        "title_chars": title_eval.get("chars", len(title)),
        "inferred_hook_formula": hook_formula,
        "hook_verdict": hook_verdict,
        "thumbnail_blueprint": thumb_blueprint,
        "story_structure": structure,
        "observed_title_signals": why_drivers,
        "original_adaptation_angle": adaptation_angle,
    }


_FOLKLORE_FICTION_SEEDS: list[dict[str, str]] = [
    {
        "genre": "true_incident_horror",
        "topic": "Fictional railway-platform mystery inspired by Begunkodor folklore: a station clock shows an arrival before the train is due; no real witness is claimed.",
    },
    {
        "genre": "true_incident_horror",
        "topic": "Fictional night-walk mystery inspired by Dow Hill folklore: fresh footprints cross a closed school corridor; no real witness is claimed.",
    },
    {
        "genre": "true_incident_horror",
        "topic": "Fictional coastal mystery inspired by Dumas Beach folklore: a tea vendor hears a voice on a windless stretch of shore; no true incident is claimed.",
    },
    {
        "genre": "true_incident_horror",
        "topic": "Fictional desert-village mystery inspired by Kuldhara folklore: a stalled family car and a gate that will not open after sunset; no real incident is claimed.",
    },
    {
        "genre": "true_incident_horror",
        "topic": "Fictional rural highway mystery: a dashcam records a second set of headlights that never appears in the side mirror; no real driver is claimed.",
    },
    {
        "genre": "true_incident_horror",
        "topic": "Fictional trek mystery inspired by Lambi Dehar folklore: a family torch signal appears beyond a fenced trail; no real witness is claimed.",
    },
]


_SCARE_3D_ARCHETYPES: list[tuple[str, str, str]] = [
    ("cursed_object", "kamra", "aaina/ghadi/sandook"),
    ("highway_loop", "toll", "car/lantern/khat"),
    ("last_station_signal", "station", "ghadi/phone/lantern"),
    ("stepwell_whisper", "baoli", "diya/matka/chappal"),
    ("domestic_favor_trap", "chaukhat", "chai/lantern/chappal"),
    ("midnight_kitchen_clue", "rasoi", "chai/roti/diya"),
    ("peepal_warning", "peepal", "sandook/diya/lantern"),
    ("haveli_locked_door", "haveli", "aaina/sandook/phone"),
]


def _build_researched_topic_pool(dissections: list[dict[str, Any]]) -> list[dict[str, str]]:
    """Synthesize fresh, non-copying, scare-focused 3D premises from live outlier patterns."""
    pool: list[dict[str, str]] = []
    seen: set[str] = set()
    # Interleave live outlier patterns with our 3D-native scare archetypes & folklore seeds; NEVER copy an observed plot.
    idx_fiction = 0
    for d_idx, d in enumerate(dissections[:8]):
        title = str(d.get("title") or "").strip()
        sg = str(d.get("subgenre") or "village_folklore_prohibition")
        hf = str(d.get("inferred_hook_formula") or "The Clock")
        arch_name, set_hint, prop_hint = _SCARE_3D_ARCHETYPES[d_idx % len(_SCARE_3D_ARCHETYPES)]
        if title:
            synth = (
                f"100% original Hindi 3D horror thriller ({arch_name}, set={set_hint}, props={prop_hint}) "
                f"inspired ONLY by the curiosity-gap structure of ({sg}, {hf}) — invent brand-new characters, "
                "Indian clock/number contradiction hook, escalating physical clues, silence-before-scare reveal, "
                "and cliffhanger ending with CTA 'Part 2 chahiye? Comment mein Part 2 chahiye likho.' "
                "NEVER copy competitor plots, titles, or characters."
            )
            key = synth.lower()
            if key not in seen:
                seen.add(key)
                pool.append({
                    "genre": sg,
                    "topic": synth,
                    "source": "live_yt_research",
                    "archetype": arch_name,
                    "set_hint": set_hint,
                    "prop_hint": prop_hint,
                    "reference_views": str(d.get("views", 0)),
                })
        if idx_fiction < len(_FOLKLORE_FICTION_SEEDS):
            rc = _FOLKLORE_FICTION_SEEDS[idx_fiction]
            idx_fiction += 1
            if rc["topic"].lower() not in seen:
                seen.add(rc["topic"].lower())
                pool.append({"genre": rc["genre"], "topic": rc["topic"], "source": "fictional_folklore_inspiration"})
    while idx_fiction < len(_FOLKLORE_FICTION_SEEDS):
        rc = _FOLKLORE_FICTION_SEEDS[idx_fiction]
        idx_fiction += 1
        if rc["topic"].lower() not in seen:
            seen.add(rc["topic"].lower())
            pool.append({"genre": rc["genre"], "topic": rc["topic"], "source": "fictional_folklore_inspiration"})
    return pool


def _is_recent_upload(upload_date: str, max_age_days: int = 45) -> bool:
    """Return True when YYYYMMDD upload_date is within max_age_days."""
    if not upload_date or len(upload_date) != 8 or not upload_date.isdigit():
        return False
    try:
        dt = datetime.strptime(upload_date, "%Y%m%d").replace(tzinfo=timezone.utc)
        return (datetime.now(timezone.utc) - dt).days <= max_age_days
    except ValueError:
        return False


def analyze_viral_playbook(rows: list[dict[str, Any]], ranked: dict[str, Any]) -> dict[str, Any]:
    """Build a structured non-copying viral playbook (titles, 21-hook map, thumbnails, structure) for story_engine."""
    outliers = list(ranked.get("outliers") or [])
    recent_viral = sorted(
        [r for r in rows if _is_recent_upload(str(r.get("upload_date") or ""))],
        key=lambda r: -int(r.get("views", 0) or 0),
    )
    by_views = sorted(rows, key=lambda r: -int(r.get("views", 0) or 0))
    merged_top: list[dict[str, Any]] = []
    seen_keys: set[str] = set()
    for candidate in recent_viral[:6] + outliers[:6] + by_views[:10]:
        key = str(candidate.get("url") or candidate.get("title") or "").strip().lower()
        if key and key in seen_keys:
            continue
        if key:
            seen_keys.add(key)
        merged_top.append(candidate)

    dissections = [_extract_viral_breakdown(r) for r in merged_top[:10]]
    series_recent = sorted(
        [r for r in rows if is_series_title(r.get("title", "")) and _is_recent_upload(str(r.get("upload_date") or ""))],
        key=lambda r: -int(r.get("views", 0) or 0),
    )
    series_outliers = [r for r in outliers if is_series_title(r.get("title", ""))]
    series_views = sorted(
        [r for r in rows if is_series_title(r.get("title", ""))],
        key=lambda r: -int(r.get("views", 0) or 0),
    )
    merged_series: list[dict[str, Any]] = []
    seen_series: set[str] = set()
    for candidate in series_recent[:4] + series_outliers[:4] + series_views[:6]:
        key = str(candidate.get("url") or candidate.get("title") or "").strip().lower()
        if key and key in seen_series:
            continue
        if key:
            seen_series.add(key)
        merged_series.append(candidate)
    series_dissections = [_extract_viral_breakdown(r) for r in merged_series[:6]]
    series_subgenres: dict[str, int] = {}
    for d in series_dissections:
        sg = d["subgenre"]
        series_subgenres[sg] = series_subgenres.get(sg, 0) + 1

    formula_counts: dict[str, int] = {}
    subgenre_counts: dict[str, int] = {}
    for d in dissections:
        hf = d["inferred_hook_formula"]
        sg = d["subgenre"]
        formula_counts[hf] = formula_counts.get(hf, 0) + 1
        subgenre_counts[sg] = subgenre_counts.get(sg, 0) + 1

    learned_patterns: dict[str, Any] = {}
    patterns_path = ROOT_DIR / "config" / "viral_story_patterns.json"
    if patterns_path.exists():
        try:
            learned_patterns = json.loads(patterns_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            learned_patterns = {}

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "top_hook_formulas": sorted(formula_counts.items(), key=lambda kv: -kv[1]),
        "hot_subgenres": sorted(subgenre_counts.items(), key=lambda kv: -kv[1]),
        "hot_series_subgenres": sorted(series_subgenres.items(), key=lambda kv: -kv[1]),
        "available_21_formulas": [{"id": f["id"], "name": f["name"], "shape": f["shape"]} for f in _HOOK_FORMULAS],
        "learned_channel_patterns": learned_patterns.get("mandatory_daily_story_blueprint", []),
        "viral_examples_analyzed": dissections,
        "viral_series_analyzed": series_dissections,
        "recent_trending_topics": [
            {
                "title": d["title"],
                "subgenre": d["subgenre"],
                "views": d["views"],
                "upload_date": d.get("upload_date", ""),
                "hook_formula": d["inferred_hook_formula"],
                "adaptation_angle": d["original_adaptation_angle"],
            }
            for d in dissections[:6]
        ],
        "recent_series_trends": [
            {
                "title": d["title"],
                "subgenre": d["subgenre"],
                "views": d["views"],
                "upload_date": d.get("upload_date", ""),
                "hook_formula": d["inferred_hook_formula"],
                "adaptation_angle": d["original_adaptation_angle"],
            }
            for d in series_dissections[:5]
        ],
        "researched_topic_pool": _build_researched_topic_pool(dissections),
    }


def _ytdlp_search(query: str, max_results: int = 12) -> list[dict[str, Any]]:
    """Fetch public YouTube search results via yt-dlp without login or cookies."""
    cmd = [
        sys.executable, "-m", "yt_dlp",
        f"ytsearch{max_results}:{query}",
        "--flat-playlist", "--dump-single-json", "--no-warnings", "--ignore-errors",
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=45, check=False)
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return []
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
        ts = entry.get("timestamp")
        up_date = str(entry.get("upload_date") or "")
        if not up_date and isinstance(ts, (int, float)) and ts > 0:
            up_date = datetime.fromtimestamp(float(ts), tz=timezone.utc).strftime("%Y%m%d")
        rows.append({
            "channel": ch,
            "channel_url": entry.get("channel_url") or entry.get("uploader_url") or "",
            "title": entry.get("title", ""),
            "views": int(views),
            "upload_date": up_date,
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
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=45, check=False)
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return []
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
        ts = entry.get("timestamp")
        up_date = str(entry.get("upload_date") or "")
        if not up_date and isinstance(ts, (int, float)) and ts > 0:
            up_date = datetime.fromtimestamp(float(ts), tz=timezone.utc).strftime("%Y%m%d")
        rows.append({
            "channel": ch_name,
            "title": entry.get("title", ""),
            "views": int(views),
            "upload_date": up_date,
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

    # Auto-enrich top discovered channels with < 4 search hits so swipe.py can compute real median outliers
    by_ch: dict[str, list[dict[str, Any]]] = {}
    for r in collected:
        by_ch.setdefault(str(r.get("channel") or ""), []).append(r)
    extra_urls = list(channel_urls or [])
    seen_ch_urls = set(extra_urls)
    for _ch, vids in sorted(by_ch.items(), key=lambda kv: -max(int(v.get("views", 0) or 0) for v in kv[1])):
        if len(vids) >= 4:
            continue
        cu = next((str(v.get("channel_url") or "") for v in vids if v.get("channel_url")), "")
        if cu and cu not in seen_ch_urls:
            seen_ch_urls.add(cu)
            extra_urls.append(cu)
        if len(extra_urls) >= 4 + len(channel_urls or []):
            break
    for cu in extra_urls:
        collected.extend(_ytdlp_channel_recent(cu, max_videos=12))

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
            "top_public_listings": [
                {"title": ex["title"], "views": ex["views"], "hook_formula": ex["inferred_hook_formula"], "observed_title_signals": ex["observed_title_signals"], "url": ex["url"]}
                for ex in playbook.get("viral_examples_analyzed", [])[:3]
            ],
        },
        "note": (
            "Ranked by own-channel median multiple (requires >=4 videos per channel)."
            if ranked.get("outliers")
            else "No qualifying within-channel outliers were found; public listings are retained as descriptive topic signals, not causal evidence."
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
