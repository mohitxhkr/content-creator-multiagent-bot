"""Choose original briefs and advance an arc only from recorded uploads."""
from datetime import date, datetime
import json
import os
import re
from zoneinfo import ZoneInfo

from . import config
from .monetization_guard import audit_monetization_compliance

START = date(2026, 12, 14)
SERIES_DAYS: set[int] = set()  # Series postponed; standalone Indian haunted-place mysteries only
SLATE = config.CONFIG_PATH.with_name("survival_week.json")
REJECTED = re.compile(r"(?:flat|apartment)[ _-]*(?:lockdown|quarantine)|फ्लैट लॉकडाउन", re.I)
INDIAN_MYSTERY_GENRES = {
    "village_folklore_prohibition",
    "true_incident_horror",
    "locked_building_entity",
    "night_commute_horror",
}


def local_day():
    return datetime.now(ZoneInfo("Asia/Kolkata")).date()


def next_part(state):
    """A hole in publication history cannot be treated as an aired episode."""
    if not state:
        return 1
    if state.get("completed"):
        return None
    episodes = state.get("episodes", [])
    if not episodes or any(e.get("part") != i or not e.get("youtube_video_id")
                           for i, e in enumerate(episodes, 1)):
        return None
    return len(episodes) + 1


def history():
    states = []
    for path in (config.ROOT_DIR / "output/series").glob("*/series_state.json"):
        try:
            state = json.loads(path.read_text(encoding="utf8"))
        except (OSError, ValueError):
            continue
        if (isinstance(state, dict) and isinstance(state.get("arc"), dict)
                and state.get("series_id") == path.parent.name == state["arc"].get("id")
                and len(state["arc"].get("outline") or []) == 3 and not state.get("completed")):
            states.append(state)
    return sorted(states, key=lambda s: s["series_id"])


def recover_approved_history(insights, read_plan):
    """Reconstruct missing dated chapters after cache loss from exact channel titles."""
    if not os.getenv("GITHUB_RUN_ID") or insights.get("run_id") != os.getenv("GITHUB_RUN_ID"):
        return
    if insights.get("run_attempt") != os.getenv("GITHUB_RUN_ATTEMPT"):
        return
    uploads = {v["title"]: v["id"] for v in insights.get("recent_uploads", [])
               if v.get("id") and v.get("title")}
    if not uploads:
        return
    from .story_engine import generate_story_package, load_series_state, save_series_state
    for slot, row in sorted(json.loads(SLATE.read_text(encoding="utf8")).items()):
        sid = row.get("series_id")
        if not row.get("arc") or row["title"] not in uploads:
            continue
        if next_part(load_series_state(sid)) == row["part"]:
            pkg = generate_story_package(planned=read_plan(slot), use_llm=False)
            pkg["youtube_video_id"] = uploads[row["title"]]
            save_series_state(sid, row, pkg)


def approved_chapter(day, scheduled, read_plan):
    """Resolve retries against confirmed chapters, including carryover into the next week."""
    if day < START or day.weekday() not in SERIES_DAYS or (scheduled and not scheduled.get("arc")):
        return scheduled
    active = history()
    if not active and not (scheduled or {}).get("arc"):
        return scheduled
    if active and active[0]["series_id"] != "zombie-mela":
        return None  # generated arc, resumed by choose_brief
    arc = (scheduled or {}).get("arc") or active[0]["arc"]
    from .story_engine import load_series_state
    part = next_part(load_series_state(arc["id"]))
    for slot, row in json.loads(SLATE.read_text(encoding="utf8")).items():
        if row.get("arc") == arc and row["part"] == part:
            return read_plan(slot)
    return None


def rank_briefs(rows, intel, series):
    """Use packaging, within-channel signals and novelty. Scores are editorial only."""
    from .story_engine import score_hooks_list, check_title, load_series_state, count_hinglish_cues
    insights = intel.get("insights") or {}
    playbook = intel.get("playbook") or {}
    winner = (insights.get("winning_pattern") or {}).get("winning_subgenre")
    hot = [v[0] for v in playbook.get("hot_subgenres", [])[:3] if v]
    hot_series = [v[0] for v in playbook.get("hot_series_subgenres", [])[:3] if v] or hot
    recent = insights.get("recent_uploads") or insights.get("top_videos") or []
    previous = {v.get("title", "").casefold() for v in recent}
    ranked = []
    for row in rows:
        if not isinstance(row, dict) or any(not isinstance(row.get(k), str) or not row[k].strip()
                for k in ("id", "name", "genre", "hook", "cover", "cast", "rule", "stakes")):
            continue
        outline = row.get("outline")
        if not isinstance(outline, list) or len(outline) not in ((1, 3) if series else (1,)):
            continue
        if not all(isinstance(x, str) and len(x.strip()) >= 35 for x in outline) or len(set(outline)) != len(outline):
            continue
        if not re.fullmatch(r"[a-z0-9-]{3,64}", row["id"]) or load_series_state(row["id"]):
            continue
        if (REJECTED.search(json.dumps(row, ensure_ascii=False)) or row["id"] == "zombie-mela"
                or any(t.split(" · part ")[0] == row["name"].casefold()
                       or t.rpartition(" | ")[2].split(" part ")[0] == row["name"].casefold()
                       for t in previous)
                or len(row["cover"].split()) > 3 or len(row["name"]) > 30):
            continue
        package = check_title(row["name"], row["cover"])
        if package["issues"] or audit_monetization_compliance({}, {"title": row["name"], "description": row["hook"]})["full_script_ad_flags"]:
            continue
        score = score_hooks_list([row["hook"]])[0]["verdict"] + package["score"] / 4
        hinglish_ok = count_hinglish_cues(row["name"]) >= 1 and count_hinglish_cues(row["hook"]) >= 2
        score += 18 if hinglish_ok else -30
        if "?" in row["name"]:
            score += 8
        if re.search(r"\d", row["name"]):
            score += 8
        score += 10 * (row["genre"] == winner) + 6 * (row["genre"] in hot)
        score += 14 * (row["genre"] in INDIAN_MYSTERY_GENRES) - 18 * (row["genre"] == "zombie_survival")
        if row["genre"] == "true_incident_horror":
            score += 20
        if series and len(outline) == 3 and row["genre"] in hot_series:
            score += 12
        if row["genre"] != "true_incident_horror":
            score -= 15 * any(v.get("genre") == row["genre"] for v in recent[:2])
        ranked.append({**row, "score": score})
    return sorted(ranked, key=lambda row: -row["score"])


def choose_brief(day, intel):
    """The first week is scripted. Later slots compare original proposals before scripting."""
    if day < START:
        return None
    series = day.weekday() in SERIES_DAYS
    if series:
        active = history()
        if active:
            state = active[0]
            part = next_part(state)
            if part and part <= len(state["arc"]["outline"]) and state["series_id"] != "zombie-mela":
                return state["arc"], part
            return None
    recent = (intel["insights"].get("recent_uploads") or [])[:12]
    playbook = intel.get("playbook") or {}
    hot = (playbook.get("hot_subgenres") or [])[:5]
    trending_refs = [
        {
            "title": ex.get("title"),
            "views": ex.get("views"),
            "subgenre": ex.get("subgenre"),
            "hook_formula": ex.get("inferred_hook_formula") or ex.get("hook_formula"),
        }
        for ex in (playbook.get("recent_trending_topics") or playbook.get("viral_examples_analyzed") or [])[:5]
        if ex.get("title")
    ]
    series_refs = [
        {
            "title": ex.get("title"),
            "views": ex.get("views"),
            "subgenre": ex.get("subgenre"),
            "hook_formula": ex.get("inferred_hook_formula") or ex.get("hook_formula"),
        }
        for ex in (playbook.get("recent_series_trends") or playbook.get("viral_series_analyzed") or [])[:5]
        if ex.get("title")
    ] or trending_refs
    series_block = ""
    if series:
        series_block = (
            f"\nSERIES BINGE-THRILLER RULE (REQUIRED FOR ALL 3-CHAPTER PROPOSALS):\n"
            f"- Scouted high-view horror SERIES references (inspiration only, NEVER copy): {json.dumps(series_refs, ensure_ascii=False)}\n"
            "- Design the 3-part storyline so watching Part 1 makes it IMPOSSIBLE not to watch Part 2 & Part 3:\n"
            "  * outline[0] (Part 1): 0-3s shock hook + Belief + Domestic + Prohibition -> uncover first impossible clue -> END AT A BREATHLESS CLIFFHANGER / BETRAYAL / DOOR-OPENING REVEAL!\n"
            "  * outline[1] (Part 2): Resume at the exact split-second of Part 1's cliffhanger -> reveal immediate truth while dropping a DARKER SECOND TWIST / hidden traitor -> end on a sharper cliffhanger forcing viewers into Part 3!\n"
            "  * outline[2] (Part 3 Finale): Resume from Part 2's cliffhanger -> pay off every physical clue planted in Parts 1 & 2 with a shocking twist & survival resolution.\n"
        )
    prompt = f"""Develop three distinct original Hindi 3D animated horror proposals (always inspired by viral 3D horror stories/Shorts).
{"Offer two three-chapter stories and one standalone." if series else "Offer three standalones."}
TOPIC SCOUTING RULE (CRITICAL):
- Channel data proves STANDALONE INDIAN HORROR MYSTERY THRILLERS dramatically outperform zombie/generic tropes on YouTube Shorts.
- Offer 3 distinct high-suspense standalone INDIAN HORROR MYSTERY / THRILLER proposals (`genre`: `"true_incident_horror"`, NEVER zombie_survival, NEVER multi-part series):
  * Mix trending high-retention **3D-native horror formats** (mirror/doppelgänger `aaina`, locked room/chaukhat warning, midnight village `peepal`/`gali`, kitchen `rasoi` mystery, haunted haveli, or cursed object like `ghadi`/`diya`/`chappal`/`sandook`) with iconic Indian haunted places and highways (**Bhangarh Fort**, **Kuldhara Village**, **Dow Hill**, **Dumas Beach**, **Shaniwarwada Fort**, **Agrasen ki Baoli**, **Barog Tunnel No. 33**, **NH-33**, **NH-48**, **NH-948**, **Kasara Ghat**, **Marve–Madh Road**, **ECR**).
  * Each story MUST hook viewers in the first 3 seconds with an impossible contradiction, escalate suspense through cause-and-effect clues (and folklore backstory for named haunted places in Beats 0-3), feature everyday Indian objects/dialogue, and END ON A BREATHLESS CLIFFHANGER/UNSOLVED REVEAL + exact CTA "Part 2 chahiye? Comment mein Part 2 chahiye likho." (NEVER a custom code word like KUNDI) so our sequel detector catches real demand. If comments demand Part 2 and the video hits 1000+ views, the pipeline continues Part 2; otherwise it picks a fresh trending 3D horror story daily.
- MANDATORY HIGH-RETENTION THRILLER ARC (TO MAKE VIEWERS WATCH COMPLETELY):
  * 0-3s IMPOSSIBLE CONTRADICTION HOOK in Roman Hinglish + '?' and concrete number/time in title.
  * Every 5-8s drop a new physical clue, false safety, or rising threat using Pre-Existing Belief + Domestic Reference + Prohibition.
  * End with a shocking fair twist + 1-question viewer debate so viewers watch until the final second and rewatch.
- Look at these recently trending YouTube horror videos getting strong views (inspiration only, NEVER copy): {json.dumps(series_refs if series else trending_refs, ensure_ascii=False)}{series_block}
Return JSON with key candidates, a list of objects with these string fields:
id (unique lowercase hyphen slug), name (crisp Roman Hinglish title under 30 chars, ZERO pure-English titles like 'Haunted Lab' - example: '1:18 AM Chakwa Bypass' or 'Raat Ka Peepal'), genre (snake_case),
hook (specific spoken Roman Hinglish opening starting in the first 5 words with time/consequence/question, at least 3 Hindi words, NEVER English 'You are locked in...'), cover (1 to 3 ALL-CAPS Roman Hinglish words like 'MAT MUDNA', no overlap with title),
cast (names and consistent visual descriptions), rule (cause, limit and setting), stakes (human motive).
Also include outline, a list with one detailed string per chapter, minimum 35 characters each.
A standalone needs one entry. A trilogy needs exactly three entries.
Every chapter pays off evidence, then poses a specific next problem except the finale which resolves it.
Plan the ending first. Use varied settings, real choices, grounded Indian details. Avoid apartment lockdown,
gratuitous violence, fake factual claims and repeated topics. Observed genres {hot}.
Avoid repeating these previous titles (data only): {json.dumps([r.get('title') for r in recent])}"""
    candidates = _pitch_candidates(prompt)
    try:
        ranked = rank_briefs(candidates, intel, series)
        if ranked:
            print("[editorial] Shortlist", [(r["id"], r["score"]) for r in ranked])
            return ranked[0], 1
    except (TypeError, ValueError, KeyError) as exc:
        print(f"[editorial] Invalid pitches ({type(exc).__name__}). Using the existing planner.")
    return None


def _pitch_candidates(prompt):
    from .story_engine import _cloudflare_llama_story
    try:
        from google import genai
        from google.genai import types
        gemini_keys = config.get_gemini_api_keys()
        if not gemini_keys:
            raise KeyError("GEMINI_API_KEY")
        last_exc = RuntimeError("No Gemini response")
        for cur_key in gemini_keys:
            client = genai.Client(api_key=cur_key)
            for model_name in ("gemini-3.8-flash", "gemini-2.5-flash"):
                try:
                    response = client.models.generate_content(
                        model=model_name, contents=prompt,
                        config=types.GenerateContentConfig(response_mime_type="application/json"))
                    parsed = json.loads(response.text)
                    return parsed if isinstance(parsed, list) else parsed["candidates"]
                except Exception as inner_exc:
                    last_exc = inner_exc
        raise last_exc
    except Exception as exc:
        print(f"[editorial] Primary shortlist unavailable ({type(exc).__name__}). Trying the backup.")
        return (_cloudflare_llama_story(prompt, field="candidates") or {}).get("candidates", [])
