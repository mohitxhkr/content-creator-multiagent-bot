"""End-to-end Multi-Agent YouTube 2D Animation Pipeline Runner."""
import argparse
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

from . import editorial
from .audio_engine import synthesize_beats_audio
from .best_time import evaluate_viral_momentum, next_best_publish_at, next_best_social_slots
from .config import ROOT_DIR, ensure_dirs, load_config
from .meta_api import has_ig_video_hosting, prepare_reel_mp4, upload_facebook_reel, upload_instagram_reel
from .monetization_guard import audit_cross_platform_monetization, audit_monetization_compliance
from .story_engine import (
    SequelUnavailable, _load_studio_intelligence, eligible_sequel, generate_story_package,
    require_sequel_request, save_series_state, select_next_story_plan,
)
from .thumbnail_gen import generate_thumbnail
from .video_composer import compose_video, extract_short_from_long
from .viral_scout import scan_viral_niches
from .weekly_planner import scheduled_story
from . import cartoon_direction
from .visual_generator import generate_story_frames
from .youtube_api import (
    fetch_recent_channel_videos, has_oauth_credentials, post_first_comment,
    triage_comments, upload_video_package,
)

YT_TOOLS_DIR = ROOT_DIR / "src" / "yt_tools"
if str(YT_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(YT_TOOLS_DIR))

# pyrefly: ignore[missing-import]
from chapters import build_chapters  # noqa: E402
# pyrefly: ignore[missing-import]
from deadair import analyze_cues, load as load_srt  # noqa: E402
# pyrefly: ignore[missing-import]
from hookscore import score_hooks_list  # noqa: E402


_DEVANAGARI_MAP: dict[str, str] = {
    "अ": "a", "आ": "aa", "इ": "i", "ई": "ee", "उ": "u", "ऊ": "oo", "ऋ": "ri",
    "ए": "e", "ऐ": "ai", "ओ": "o", "औ": "au", "अं": "am", "ः": "h",
    "क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "ng",
    "च": "ch", "छ": "chh", "ज": "j", "झ": "jh", "ञ": "ny",
    "ट": "t", "ठ": "th", "ड": "d", "ढ": "dh", "ण": "n",
    "त": "t", "थ": "th", "द": "d", "ध": "dh", "न": "n",
    "प": "p", "फ": "ph", "ब": "b", "भ": "bh", "म": "m",
    "य": "y", "र": "r", "ल": "l", "व": "v", "श": "sh", "ष": "sh", "स": "s", "ह": "h",
    "क़": "q", "ख़": "kh", "ग़": "gh", "ज़": "z", "ड़": "r", "ढ़": "rh", "फ़": "f",
    "ा": "a", "ि": "i", "ी": "ee", "ु": "u", "ू": "oo", "ृ": "ri",
    "े": "e", "ै": "ai", "ो": "o", "ौ": "au", "ं": "n", "ँ": "n", "़": "", "्": "",
    "।": ".", "॥": ".",
}
_MATRA_CHARS = set("ािीुूृेैोौ्ंँः")
_CONSONANTS = set("कखगघङचछजझञटठडढणतथदधनपफबभमयरलवशषसह")


def _ensure_hinglish_text(text: str) -> str:
    """Guarantee Reels captions and YouTube descriptions are clean Roman Hinglish (no Devanagari script)."""
    if not text or not re.search(r"[\u0900-\u097F]", text):
        return text.strip()
    out: list[str] = []
    n = len(text)
    i = 0
    while i < n:
        ch = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        # Handle nukta digraphs first (e.g. फ़, ज़, ड़)
        if nxt == "़" and (ch + nxt) in _DEVANAGARI_MAP:
            base = _DEVANAGARI_MAP[ch + nxt]
            i += 2
            nxt_after = text[i] if i < n else ""
            out.append(base)
            if nxt_after not in _MATRA_CHARS and nxt_after in _CONSONANTS:
                out.append("a")
            continue
        if ch in _CONSONANTS:
            out.append(_DEVANAGARI_MAP[ch])
            # Add inherent 'a' unless followed by matra/halant or end of word
            if nxt not in _MATRA_CHARS and re.match(r"[\u0900-\u097F]", nxt or ""):
                out.append("a")
            i += 1
            continue
        if ch in _DEVANAGARI_MAP:
            out.append(_DEVANAGARI_MAP[ch])
            i += 1
            continue
        if "\u0900" <= ch <= "\u097F":
            i += 1
            continue
        out.append(ch)
        i += 1
    res = re.sub(r"\s{2,}", " ", "".join(out)).strip()
    return res


def _build_pinned_comment_question(pkg: dict[str, Any]) -> str:
    """Return a sharp Hinglish 1-word debate prompt for YouTube pinned comments & Reels captions."""
    raw = _ensure_hinglish_text(str(pkg.get("comment_question") or "").strip())
    if raw:
        return raw[:180]
    genre_key = str(pkg.get("genre", "")).lower()
    story_slug = str(pkg.get("id", "")).lower()
    if genre_key == "zombie_survival" or "zombie" in story_slug:
        return "Tumhare paas 40 second hain: 1 (Shutter band rakho) ya 2 (Bahar niklo)? Comment karo!"
    if any(k in story_slug for k in ("kuan", "chudail", "peepal", "dadi", "nani", "pahaad")):
        return "Sach batana: 1 (Raat ko bahar jaate) ya 2 (Chupchap andar rukte)? Vote karo!"
    if any(k in story_slug for k in ("job", "shift", "guard", "mall", "hospital", "lighthouse", "forest")):
        return "Aisi night shift mein tum kya karte: 1 (Rule todte) ya 2 (Naukri chhodte)? Comment karo!"
    return "Tumhara faisla kya hota: 1 (Wapas mudte) ya 2 (Aage badhte)? Comment mein likho!"


_HAUNTED_PLACE_TOKENS = (
    "bhangarh", "kuldhara", "dow-hill", "dow hill", "begunkodor", "dumas", "shaniwarwada",
    "agrasen", "baoli", "barog", "savoy", "lambi", "gp block", "highway", "nh-33", "nh-48",
    "nh-948", "nh-3", "expressway", "kasara", "ghat", "satyamangalam", "marve", "madh", "ecr",
    "east coast road", "haunted",
)


def _extract_haunted_place_name(pkg: dict[str, Any], title: str) -> str:
    topic = str(pkg.get("topic") or "").strip()
    if "—" in topic or "-" in topic:
        head = re.split(r"\s+[—–-]\s+", topic, maxsplit=1)[0].strip()
        clean = re.sub(r"\s*\([^)]*\)", "", head).strip()
        if 3 <= len(clean) <= 45:
            return clean
    return re.sub(r"[:?].*$", "", title).strip()[:40] or "Haunted Place India"


def _build_seo_package(pkg: dict[str, Any], chapters_data: dict[str, Any] | None) -> dict[str, Any]:
    title = _ensure_hinglish_text(pkg["winning_package"]["title"])
    genre_key = str(pkg.get("genre", "horror"))
    genre_tag = genre_key.replace("_", " ")
    story_slug = str(pkg.get("id", "")).replace("-", " ")
    topic_low = str(pkg.get("topic", "")).lower()
    fmt = str(pkg.get("format", "short"))
    raw_hook = _ensure_hinglish_text(str(pkg["winning_hook"]["hook"]))
    part_num = int(pkg.get("part", 1))
    chap_lines = ""
    if chapters_data and chapters_data.get("valid"):
        chap_lines = "\n\nChapters:\n" + "\n".join(f"{c['label']} {c['draft_title']}" for c in chapters_data["chapters"])

    fmt_hash = "#shorts " if fmt == "short" else ""
    is_3d = os.getenv("YT_3D_RENDER", "0") == "1" or "3d" in story_slug or "3d" in str(pkg.get("topic", "")).lower()
    is_haunted_place = (
        genre_key == "true_incident_horror"
        or any(k in story_slug or k in topic_low for k in _HAUNTED_PLACE_TOKENS)
    )
    is_highway = any(k in story_slug or k in topic_low for k in ("highway", "nh-33", "nh-48", "nh-948", "nh-3", "expressway", "ghat", "ecr", "marve", "madh"))
    place_name = _extract_haunted_place_name(pkg, title) if is_haunted_place else ""
    place_low = place_name.lower()
    if is_3d:
        niche_hashes = "#3dhorror #3danimation #3dhindihorror #horrorshorts #viralhorror #bhootiyakahani"
        niche_tags = [
            f"{place_low} horror story" if place_low else "3d horror story hindi",
            "3d animated horror story hindi",
            "3d horror story hindi",
            "hindi horror story 3d animation",
            "bhootiya kahani 3d",
            "3d horror shorts india",
            "hindi suspense thriller shorts",
        ]
        niche_query = f"{place_low} 3d horror story hindi" if place_low else "3d animated horror story hindi"
    elif is_haunted_place:
        niche_hashes = (
            "#hauntedplacesinindia #hauntedhighway #indianhorrormystery #hauntedplaces #bhootiyakahani"
            if is_highway
            else "#hauntedplacesinindia #hauntedplaces #indianhorrormystery #folkloremystery #bhootiyakahani"
        )
        niche_tags = [
            f"{place_low} horror story",
            f"{place_low} haunted story hindi",
            "haunted places in india",
            "indian haunted highway horror" if is_highway else "real haunted places in india",
            "haunted places horror story hindi",
            "indian horror mystery hindi",
        ]
        niche_query = f"{place_low} haunted story hindi" if place_low else "haunted places in india horror story"
    elif any(k in story_slug for k in ("kuan", "chudail", "dadi", "nani", "peepal", "kala", "pahaad")):
        niche_hashes = "#gaonkichudail #kalajadu #indianfolklore"
        niche_tags = [
            "gaon ki chudail horror story",
            "rahasyami kuan story hindi",
            "dadi nani bhoot ki kahani",
            "kala jadu horror animation",
        ]
        niche_query = "gaon ki chudail hindi horror animated story"
    elif any(k in story_slug for k in ("job", "forest", "lighthouse", "mall", "hospital", "rule", "ranger", "guard")):
        niche_hashes = "#hauntedjob #nightshift #ruleshorror"
        niche_tags = [
            "night job horror rules hindi",
            "haunted forest ranger story",
            "haunted mall hospital rules",
        ]
        niche_query = "night shift horror rules hindi animated"
    elif any(k in story_slug for k in ("zombie", "outbreak", "quarantine")):
        niche_hashes = "#zombieoutbreak #survivalhorror #day1"
        niche_tags = [
            "zombie outbreak hindi animated",
            "zombie survival story hindi",
        ]
        niche_query = "zombie outbreak hindi animated story"
    elif "chakwa" in story_slug:
        niche_hashes = "#chakwa #chakwahorror #indianfolklore"
        niche_tags = [
            "chakwa horror story",
            "indian folklore horror hindi",
        ]
        niche_query = "chakwa horror story hindi animation"
    else:
        niche_hashes = f"#{genre_key.replace('_', '')} #bhootiyakahani"
        niche_tags = [
            "bhootiya kahani 2d animation",
            "scary animated stories hindi",
        ]
        niche_query = f"{genre_tag} hindi animated story"

    ch_cfg = load_config().get("channel", {})
    ch_name = ch_cfg.get("name", "LateNight Scares")
    ch_handle = ch_cfg.get("handle", "@latenight_scares")
    ch_hash = "#" + "".join(c for c in ch_name.lower() if c.isalnum())
    comment_q = _build_pinned_comment_question(pkg)
    anim_label = "3D Animated" if is_3d else "2D Animated"
    anim_hash = "#3danimation" if is_3d else "#2danimation"
    place_search_line = (
        f"Haunted Places in India Mystery — {place_name} ki kahani, backstory aur raat ka khaufnak incident.\n"
        if is_haunted_place and place_name and not is_3d
        else ""
    )
    description = (
        f"{raw_hook}\n\n"
        f"{place_search_line}"
        f"{comment_q}\n\n"
        f"Aisi original {anim_label} mysteries ke liye {ch_name} / Late Night Scares ({ch_handle}) ko follow karo.\n"
        + f"{chap_lines}\n\n"
        f"More on {ch_name} ({ch_handle}): {anim_label} Indian Horror Mystery, Haunted Places, Village Folklore & Midnight Thrillers (Daily 8:30 PM IST).\n"
        f"Binge Playlist: https://www.youtube.com/playlist?list=PLEIir8vmMs8k\n"
        f"[Original {anim_label} Mystery & Horror Fiction — Made for Entertainment Only]\n"
        f"{fmt_hash}#hindihorrorstory #indianhorrormystery {anim_hash} #animatedhorror #hindimystery #scarystories #bhootiyakahani {niche_hashes} {ch_hash}"
        + (f" #part{part_num}" if part_num > 1 else "")
    )
    if pkg.get("description"):
        base_d = _ensure_hinglish_text(pkg["description"]).strip()
        if "@latenight_scares" not in base_d.lower():
            base_d = f"{base_d}\n\nSubscribe {ch_name} / Late Night Scares ({ch_handle}) — Daily 8:30 PM IST"
        description = base_d + (" #shorts" if fmt == "short" else "")
    base_tags = [
        ch_name,
        "Late Night Scares",
        ch_handle,
        "hindi horror story animated",
        "3d horror story hindi" if is_3d else "2d horror story hindi",
        "scary animated story hindi",
        genre_tag,
        story_slug,
    ]
    tags = list(dict.fromkeys([*niche_tags, *base_tags]))[:15]
    target_queries = [
        niche_query,
        "haunted places in india horror story",
        "hindi horror story animated",
    ] if is_haunted_place else [
        "hindi horror story animated",
        "2d horror story animation hindi",
        niche_query,
    ]
    return {
        "title": title,
        "thumbnail_text": pkg["winning_package"]["thumb"],
        "description": description,
        "pinned_comment_question": comment_q,
        "tags": tags,
        "target_queries": target_queries,
    }


def _build_social_packages(pkg: dict[str, Any], seo: dict[str, Any], cfg: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Build Meta-compliant Instagram & Facebook Reels captions strictly in Hinglish (3-5 hashtags, zero Devanagari/YT leaks)."""
    hook = _ensure_hinglish_text(str(pkg["winning_hook"]["hook"]))
    ch_name = cfg.get("channel", {}).get("name", "LateNight Scares")
    brand_hash = "#" + "".join(c for c in ch_name.lower() if c.isalnum())
    story_slug = str(pkg.get("id", "")).lower()

    if genre_tag := str(pkg.get("genre", "")):
        pass
    is_3d = os.getenv("YT_3D_RENDER", "0") == "1" or "3d" in story_slug or "3d" in str(pkg.get("topic", "")).lower()
    if is_3d:
        niche_tag = "#3DHorror"
    elif genre_tag == "true_incident_horror" or any(k in story_slug for k in _HAUNTED_PLACE_TOKENS):
        niche_tag = "#HauntedHighway" if any(k in story_slug for k in ("highway", "nh-", "ghat", "ecr", "marve", "madh", "expressway")) else "#HauntedPlacesIndia"
    elif "chakwa" in story_slug:
        niche_tag = "#ChakwaMystery"
    elif "lift" in story_slug or "floor" in story_slug:
        niche_tag = "#Floor14Mystery"
    else:
        niche_tag = "#HorrorAnimation"

    anim_hash = "#3DAnimation" if is_3d else "#2DAnimation"
    anim_footer = "[Original 3D Animated Mystery Fiction]" if is_3d else "[Original 2D Animated Mystery Fiction]"
    ig_max = int(cfg.get("social", {}).get("instagram", {}).get("max_hashtags", 8))
    fb_max = int(cfg.get("social", {}).get("facebook", {}).get("max_hashtags", 8))
    ig_tags = list(dict.fromkeys(["#HorrorReels", "#HindiHorrorStory", anim_hash, niche_tag, "#BhootiyaKahani", "#IndianHorror", "#ScaryStories", brand_hash]))[:ig_max]
    fb_tags = list(dict.fromkeys(["#HindiHorror", "#AnimatedStories", "#ScaryReels", niche_tag, anim_hash, "#BhootiyaKahani", "#HorrorReels", brand_hash]))[:fb_max]

    ch_handle = cfg.get("channel", {}).get("handle", "@latenight_scares")
    comment_q = seo.get("pinned_comment_question") or _build_pinned_comment_question(pkg)
    share_cta = "Us dost ko tag karo jo raat ko akele horror reel nahi dekh sakta!"
    base_story_body = (
        f"{hook}\n\n"
        f"{comment_q}\n"
        f"{share_cta} ({ch_name} {ch_handle} ko Follow karo!)\n\n"
        + anim_footer
    )
    fb_title = _ensure_hinglish_text(str(seo["title"]))
    ig_title = fb_title + "\n\n" if pkg.get("arc") else ""
    return {
        "instagram": {
            "caption": f"{ig_title}{base_story_body}\n\n{' '.join(ig_tags)}",
            "hashtags": ig_tags,
        },
        "facebook": {
            "caption": f"{fb_title}\n\n{base_story_body}\n\n{' '.join(fb_tags)}",
            "hashtags": fb_tags,
        },
    }


def _distribute_multi_platform(
    work_dir: Path,
    fmt: str,
    pkg: dict[str, Any],
    seo: dict[str, Any],
    primary_mp4: Path,
    thumb_path: Path,
    repurposed_shorts: list[dict[str, Any]],
    beats_timings: list[dict[str, Any]] | None,
    frame_paths: list[list[Path]] | None,
    publish_mode: str,
    platforms: list[str] | None,
    cfg: dict[str, Any],
) -> dict[str, Any]:
    """Audit monetization across YT + Meta and publish/schedule across selected platforms in each peak IST slot."""
    enabled_platforms = [
        p.lower().strip()
        for p in (platforms or cfg.get("publishing", {}).get("platforms") or ["youtube", "instagram", "facebook"])
        if p.strip()
    ]
    slots = next_best_social_slots(fmt=fmt, cfg=cfg)
    social_packages = _build_social_packages(pkg, seo, cfg)

    # Determine the clean 9:16 Reels video source (prepare <=89s watermark-free MP4 for Instagram & Facebook)
    need_meta = any(p in enabled_platforms for p in ("instagram", "facebook"))
    reel_src = primary_mp4 if fmt == "short" else (Path(repurposed_shorts[0]["file"]) if repurposed_shorts else None)
    reel_info: dict[str, Any] | None = None
    reel_mp4: Path | None = None

    if need_meta and reel_src and reel_src.exists():
        max_sec = float(cfg.get("social", {}).get("instagram", {}).get("max_duration_sec", 89))
        reel_mp4 = work_dir / f"{pkg['id']}_reel_clean.mp4"
        reel_info = prepare_reel_mp4(reel_src, reel_mp4, max_duration_sec=max_sec, full_hd=has_ig_video_hosting())

    monetization_audit = audit_cross_platform_monetization(
        pkg=pkg,
        seo=seo,
        social_packages=social_packages if need_meta else None,
        reel_duration_sec=float(reel_info["duration_sec"]) if reel_info else None,
        beats_timings=beats_timings,
        frame_paths=frame_paths,
    )

    if publish_mode != "dry-run" and monetization_audit.get("ad_suitability") == "YELLOW_RISK":
        raise ValueError(
            f"Blocked multi-platform publish: episode {pkg['id']} has YELLOW_RISK flags "
            f"{monetization_audit.get('early_30s_ad_flags')}."
        )

    manifests: dict[str, Any] = {}
    if "youtube" in enabled_platforms:
        try:
            manifests["youtube"] = upload_video_package(
                video_path=primary_mp4,
                title=seo["title"],
                description=seo["description"],
                tags=seo["tags"],
                thumbnail_path=thumb_path,
                publish_at_utc=slots["youtube"]["publish_at_utc"],
                mode=publish_mode,
                manifest_out=work_dir / "publish_manifest.json",
            )
            if publish_mode != "dry-run" and not manifests["youtube"].get("uploaded"):
                reason = manifests["youtube"].get("note") or "YouTube upload returned uploaded=False"
                manifests["youtube"]["error"] = reason
                print(f"[team_runner] YouTube NOT uploaded: {reason}")
        except Exception as exc:
            err_msg = str(exc)
            if "invalid_grant" in err_msg:
                err_msg = (
                    "YouTube OAuth token expired/revoked (invalid_grant). "
                    "Re-auth locally (python -m src.yt_studio.youtube_api) & update GitHub Secret YOUTUBE_TOKEN_JSON. "
                    f"Detail: {exc}"
                )
            print(f"[team_runner] YouTube upload error (continuing other platforms): {err_msg}")
            manifests["youtube"] = {"platform": "youtube", "mode": publish_mode, "uploaded": False, "error": err_msg}

    if "instagram" in enabled_platforms and reel_mp4 and reel_mp4.exists():
        ig_immediate = bool(cfg.get("publishing", {}).get("instagram_immediate_on_schedule", True))
        ig_mode = "public" if (publish_mode == "scheduled" and ig_immediate) else publish_mode
        try:
            manifests["instagram"] = upload_instagram_reel(
                video_path=reel_mp4,
                caption=social_packages["instagram"]["caption"],
                publish_at_utc=slots["instagram"]["publish_at_utc"],
                mode=ig_mode,
                manifest_out=work_dir / "ig_publish_manifest.json",
                share_to_feed=bool(cfg.get("social", {}).get("instagram", {}).get("share_to_feed", True)),
            )
        except Exception as exc:
            print(f"[team_runner] Instagram upload error (continuing other platforms): {exc}")
            manifests["instagram"] = {"platform": "instagram", "mode": ig_mode, "uploaded": False, "error": str(exc)}

    if "facebook" in enabled_platforms and reel_mp4 and reel_mp4.exists():
        try:
            manifests["facebook"] = upload_facebook_reel(
                video_path=reel_mp4,
                caption=social_packages["facebook"]["caption"],
                publish_at_unix=slots["facebook"]["publish_at_unix"],
                mode=publish_mode,
                manifest_out=work_dir / "fb_publish_manifest.json",
            )
        except Exception as exc:
            print(f"[team_runner] Facebook upload error: {exc}")
            manifests["facebook"] = {"platform": "facebook", "mode": publish_mode, "uploaded": False, "error": str(exc)}

    for platform in enabled_platforms:
        if platform not in manifests:
            manifests[platform] = {
                "platform": platform, "mode": publish_mode, "uploaded": False,
                "error": "Missing Reel video" if platform in ("instagram", "facebook") else "Unknown platform",
            }
    youtube = manifests.get("youtube", {})
    if publish_mode != "dry-run" and youtube.get("uploaded") and youtube.get("youtube_video_id"):
        pkg["youtube_video_id"] = youtube["youtube_video_id"]
        comment_q = str(seo.get("pinned_comment_question") or _build_pinned_comment_question(pkg)).strip()
        if comment_q:
            try:
                youtube["first_comment"] = post_first_comment(youtube["youtube_video_id"], comment_q)
            except Exception as exc:
                print(f"[team_runner] First comment skipped (non-fatal): {exc}")
                youtube["first_comment"] = {"posted": False, "error": str(exc)}
        bible = pkg.get("story_bible") or {}
        save_series_state(pkg.get("series_id"), {**pkg, **bible}, pkg)

    if publish_mode != "dry-run" and enabled_platforms and manifests:
        if not any(bool(m.get("uploaded")) or bool(m.get("queued")) for m in manifests.values()):
            raise RuntimeError(f"All enabled platform uploads failed: {manifests}")

    return {
        "platforms": enabled_platforms,
        "social_packages": social_packages,
        "reel_info": reel_info,
        "slots": slots,
        "monetization_audit": monetization_audit,
        "manifests": manifests,
    }


def _prepare_daily_story(fmt: str, genre: str | None, topic: str | None, use_llm: bool,
                         series_id: str | None, part: int, planned: dict | None, automatic: bool,
                         brief: dict | None = None) -> dict:
    """Keep automatic runs usable when the model fails. Never replace a directed render."""
    try:
        pkg = generate_story_package(
            fmt=fmt, genre=genre, topic=topic, use_llm=use_llm, series_id=series_id, part=part, planned=planned, brief=brief,
        )
    except SequelUnavailable:
        if not automatic:
            raise
        print("[team_runner] No usable chapter available. Deferring the chapter and using a standalone.")
    else:
        if not automatic:
            return pkg
        audit = audit_monetization_compliance(pkg, _build_seo_package(pkg, None))
        if not audit["full_script_ad_flags"]:
            return pkg
        print("[team_runner] Draft failed the wording check. Using a standalone before narration.")
    # This alternative still goes through both timed preflight and final distribution checks.
    return generate_story_package(fmt=fmt, genre=genre, use_llm=False)


def run_production_pipeline(
    fmt: str = "short",
    genre: str | None = None,
    topic: str | None = None,
    run_scout: bool = False,
    publish_mode: str = "scheduled",
    extract_shorts_from_long: bool = True,
    use_llm: bool = True,
    series_id: str | None = None,
    part: int = 1,
    custom_frames_dir: Path | None = None,
    custom_clips_dir: Path | None = None,
    override_audio: Path | None = None,
    platforms: list[str] | None = None,
) -> dict[str, Any]:
    """Execute the full multi-agent pipeline from niche research -> 2D animation -> publish manifest."""
    cfg = load_config()
    dirs = ensure_dirs(cfg)
    prod = cfg.get("production", {})

    # 1. Viral Niche Scout + Own-Channel Feedback Sequel Planner
    viral_report = None
    automatic = False
    brief = None
    day = editorial.local_day()
    daily = fmt == "short" and not any((series_id, genre, topic)) and part == 1
    planned = scheduled_story(day.isoformat()) if daily else None
    if daily and day >= editorial.START:
        if publish_mode != "dry-run":
            editorial.recover_approved_history(_load_studio_intelligence()["insights"], scheduled_story)
        planned = editorial.approved_chapter(day, planned, scheduled_story)
    if run_scout and not planned:
        viral_report = scan_viral_niches(out_dir=dirs["viral_cache"])

    if planned:
        print(f"[team_runner] Scheduled script: {planned['id']}")
    elif use_llm and series_id is None and topic is None and part == 1:
        automatic = True
        choice = None
        if daily and day >= editorial.START:
            intel = _load_studio_intelligence()
            if day.weekday() in editorial.SERIES_DAYS or not eligible_sequel(intel["insights"], fmt):
                choice = editorial.choose_brief(day, intel)
        if choice:
            brief, part = choice
            plan = {"mode": "editorial", "reason": brief["name"], "series_id": brief["id"],
                    "part": part, "genre": brief["genre"]}
        else:
            plan = select_next_story_plan(
                fmt=fmt,
                genre=genre or "true_incident_horror",
            )
        genre = plan.get("genre") or genre
        topic = plan.get("topic") or topic
        if plan.get("series_id"):
            series_id = str(plan["series_id"])
            part = int(plan.get("part", 1))
        print(f"[team_runner] Auto-story plan ({plan.get('mode')}): {plan.get('reason')}")
    elif run_scout and not genre and viral_report:
        genre = viral_report.get("recommended_subgenre")

    # 2. Story & Hook Scoring (/yt-script + /yt-package)
    pkg = _prepare_daily_story(
        fmt=fmt,
        genre=genre,
        topic=topic,
        use_llm=use_llm,
        series_id=series_id,
        part=part,
        planned=planned,
        automatic=automatic,
        brief=brief,
    )
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    base_dir = dirs["shorts_dir"] if fmt == "short" else dirs["episodes_dir"]
    work_dir = base_dir / f"{stamp}_{pkg['id']}"
    work_dir.mkdir(parents=True, exist_ok=True)
    (work_dir / "story_package.json").write_text(
        json.dumps(pkg, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    # 3. Synthesize TTS + SFX + SRT
    audio_info = synthesize_beats_audio(
        pkg["beats"],
        work_dir=work_dir,
        cfg=cfg,
        tts_backend=prod.get("tts_backend", "hybrid"),
        override_audio=override_audio,
    )

    # 4. Run /yt-edit EDL diagnostic on generated SRT
    cues = load_srt(audio_info["srt_path"])
    edl = analyze_cues(cues, floor=0.45)

    # Use exact speech timings before spending any image generation quota.
    if publish_mode != "dry-run":
        preflight = audit_monetization_compliance(pkg, _build_seo_package(pkg, None), audio_info["beat_timings"])
        if preflight["ad_suitability"] == "YELLOW_RISK":
            raise ValueError(f"Script blocked before rendering: {preflight['early_30s_ad_flags']}")

    # 5. Generate 3D scene placeholders (when YT_3D_RENDER=1) or 2D AI frames
    w, h = prod["short_resolution"] if fmt == "short" else prod["long_resolution"]
    eff_visual_backend = os.getenv("YT_VISUAL_BACKEND", "").strip() or prod.get("visual_backend", "hybrid")
    use_3d = os.getenv("YT_3D_RENDER", "0") == "1" and custom_frames_dir is None and not custom_clips_dir
    if use_3d:
        from PIL import Image
        from .visual_generator import SceneAnimationRenderer

        frames_dir = work_dir / "frames"
        frames_dir.mkdir(parents=True, exist_ok=True)
        fallback_renderer = SceneAnimationRenderer(w, h)
        beat_frames = []
        for idx, beat in enumerate(pkg["beats"]):
            fp = frames_dir / f"beat_{idx:02d}_3d.png"
            if not fp.exists():
                arr = fallback_renderer.render_frame(beat, 0.45, None, beat_idx=idx)
                Image.fromarray(arr).save(fp)
            beat_frames.append([fp])
    else:
        beat_frames = generate_story_frames(
            pkg["beats"],
            frames_dir=work_dir / "frames",
            width=w,
            height=h,
            visual_backend="procedural" if custom_clips_dir else eff_visual_backend,
            frames_per_beat=2,
            custom_frames_dir=custom_frames_dir,
            series_id=pkg.get("series_id"),
        )

    # 6. Compose final 2D animated MP4
    final_mp4 = work_dir / f"{pkg['id']}_{fmt}.mp4"
    compose_video(
        beats=pkg["beats"],
        beat_frames=beat_frames,
        audio_info=audio_info,
        work_dir=work_dir,
        out_mp4=final_mp4,
        width=w,
        height=h,
        fps=int(prod.get("fps", 30)),
        captions_enabled=bool(prod.get("captions_enabled", True)),
        custom_clips_dir=custom_clips_dir,
    )

    # 7. Generate 1280x720 Pro High-CTR Thumbnail strictly from this video's frames
    thumb_path = work_dir / "thumbnail.png"
    generate_thumbnail(
        thumb_text=pkg["winning_package"]["thumb"] or "MAT KHOLNA",
        scene=pkg["beats"][0].get("scene", "hospital_corridor"),
        out_path=thumb_path,
        # Use reviewed story frames for the cover, too.
        use_ai=not use_3d and not cartoon_direction.enabled() and eff_visual_backend in (
            "twin_only", "hybrid", "gemini", "local_sd", "cloudflare",
        ),
        episode_badge=pkg.get("episode_badge"),
        thumb_prompt=pkg.get("thumb_prompt"),
        beats=pkg["beats"],
        video_frames=beat_frames,
        video_path=final_mp4,
        topic=pkg.get("topic"),
    )

    # 8. Chapters (/yt-chapters) & SEO (/yt-seo)
    chapters_data = build_chapters(cues, target=5) if (fmt == "long" and len(cues) >= 6) else None
    if chapters_data and pkg.get("chapters_blueprint"):
        # Retitle draft chapters with story blueprint titles where counts align
        for ch_out, ch_bp in zip(chapters_data["chapters"], pkg["chapters_blueprint"]):
            ch_out["draft_title"] = ch_bp["title"]

    seo = _build_seo_package(pkg, chapters_data)

    # 9. Extract vertical Shorts from Long video (/yt-shorts)
    repurposed_shorts: list[dict[str, Any]] = []
    if fmt == "long" and extract_shorts_from_long and len(audio_info["beat_timings"]) >= 8:
        timings = audio_info["beat_timings"]
        # Pick 2 self-contained dramatic spans (~22-35s each)
        spans = [(0, min(4, len(timings) - 1)), (max(5, len(timings) - 5), len(timings) - 1)]
        for s_idx, (b_start, b_end) in enumerate(spans, start=1):
            t0 = timings[b_start]["start"]
            t1 = timings[b_end]["end"]
            if t1 - t0 < 12.0:
                continue
            short_out = work_dir / f"{pkg['id']}_repurposed_short_{s_idx}.mp4"
            extract_short_from_long(final_mp4, t0, t1, short_out)
            repurposed_hook = pkg["beats"][b_start]["vo"]
            repurposed_shorts.append({
                "file": str(short_out),
                "start_sec": t0,
                "end_sec": t1,
                "hook_score": score_hooks_list([repurposed_hook])[0],
                "on_screen_opening": pkg["beats"][b_start].get("subtitle", ""),
            })

    # 10. Multi-Platform Monetization Audit + Peak IST Scheduling & Upload (YouTube + Instagram + Facebook Reels)
    dist = _distribute_multi_platform(
        work_dir=work_dir,
        fmt=fmt,
        pkg=pkg,
        seo=seo,
        primary_mp4=final_mp4,
        thumb_path=thumb_path,
        repurposed_shorts=repurposed_shorts,
        beats_timings=audio_info.get("beat_timings"),
        frame_paths=beat_frames,
        publish_mode=publish_mode,
        platforms=platforms,
        cfg=cfg,
    )
    monetization_audit = dist["monetization_audit"]
    slot = dist["slots"]["youtube"]
    manifest = dist["manifests"].get("youtube")

    summary = {
        "work_dir": str(work_dir),
        "format": fmt,
        "story_id": pkg["id"],
        "series_id": pkg.get("series_id"),
        "part": pkg.get("part", 1),
        "episode_badge": pkg.get("episode_badge"),
        "next_part_hook": pkg.get("next_part_hook", ""),
        "genre": pkg["genre"],
        "video_path": str(final_mp4),
        "reel_video_path": dist["reel_info"]["reel_path"] if dist.get("reel_info") else None,
        "thumbnail_path": str(thumb_path),
        "srt_path": audio_info["srt_path"],
        "duration_sec": audio_info["duration"],
        "top_two_hooks": pkg["top_two_hooks"],
        "top_three_titles": pkg["top_three_titles"],
        "edl_summary": {"cuts": len(edl["cuts"]), "removed_sec": edl["removed"]},
        "chapters": chapters_data,
        "seo": seo,
        "social_packages": dist["social_packages"],
        "monetization_audit": monetization_audit,
        "repurposed_shorts": repurposed_shorts,
        "best_schedule": slot,
        "social_schedules": dist["slots"],
        "publish_manifest": manifest,
        "social_manifests": dist["manifests"],
        "viral_scout_summary": (
            {"recommended_subgenre": viral_report["recommended_subgenre"], "collected": viral_report["collected_count"]}
            if viral_report
            else None
        ),
    }
    (work_dir / "episode_report.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    return summary


def publish_episode_dir(
    episode_dir: Path,
    mode: str = "scheduled",
    platforms: list[str] | None = None,
) -> dict[str, Any]:
    """Publish an already-rendered episode folder across YouTube, Instagram, and Facebook in their peak IST slots."""
    episode_dir = Path(episode_dir)
    report_path = episode_dir / "episode_report.json"
    if not report_path.exists():
        raise FileNotFoundError(f"episode_report.json not found in {episode_dir}")
    report = json.loads(report_path.read_text(encoding="utf-8"))

    cfg = load_config()
    fmt = str(report.get("format", "short"))
    story_id = str(report.get("story_id", ""))
    part = int(report.get("part", 1))
    package_path = episode_dir / "story_package.json"
    if package_path.exists():
        pkg = json.loads(package_path.read_text(encoding="utf-8"))
        if mode != "dry-run":
            require_sequel_request(fmt, pkg.get("series_id"), int(pkg.get("part", part)), pkg.get("arc"))
    else:
        # Backward compatibility for episodes created before packages were persisted.
        pkg = generate_story_package(
            fmt=fmt,
            series_id=str(report.get("series_id") or story_id),
            part=part,
            use_llm=False,
        )

    seo = _build_seo_package(pkg, report.get("chapters"))
    timings_path = episode_dir / "beat_timings.json"
    beats_timings = json.loads(timings_path.read_text(encoding="utf-8")) if timings_path.exists() else None
    frames_dir = episode_dir / "frames"
    frame_groups = (
        [[p] for p in sorted(frames_dir.iterdir()) if p.suffix.lower() in (".png", ".jpg", ".jpeg")]
        if frames_dir.exists()
        else None
    )

    video_path = Path(report["video_path"])
    thumb_path = Path(report["thumbnail_path"])
    dist = _distribute_multi_platform(
        work_dir=episode_dir,
        fmt=fmt,
        pkg=pkg,
        seo=seo,
        primary_mp4=video_path,
        thumb_path=thumb_path,
        repurposed_shorts=report.get("repurposed_shorts") or [],
        beats_timings=beats_timings,
        frame_paths=frame_groups,
        publish_mode=mode,
        platforms=platforms,
        cfg=cfg,
    )

    report["seo"] = seo
    report["social_packages"] = dist["social_packages"]
    report["reel_video_path"] = dist["reel_info"]["reel_path"] if dist.get("reel_info") else None
    report["monetization_audit"] = dist["monetization_audit"]
    report["best_schedule"] = dist["slots"]["youtube"]
    report["social_schedules"] = dist["slots"]
    if "youtube" in dist["manifests"]:
        report["publish_manifest"] = dist["manifests"]["youtube"]
    report["social_manifests"] = dist["manifests"]
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return {
        "episode_dir": str(episode_dir),
        "title": seo["title"],
        "platforms": dist["platforms"],
        "seo": seo,
        "social_packages": dist["social_packages"],
        "monetization_audit": dist["monetization_audit"],
        "social_schedules": dist["slots"],
        "social_manifests": dist["manifests"],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Multi-Agent YouTube, Instagram & Facebook Reels Studio Runner")
    parser.add_argument("--format", choices=["short", "long", "both"], default="short")
    parser.add_argument("--genre", default=None)
    parser.add_argument("--topic", default=None)
    parser.add_argument("--series", default=None, help="Series slug for multi-part serialized continuity")
    parser.add_argument("--part", type=int, default=1, help="Episode/Part number (1, 2, 3...)")
    parser.add_argument("--frames-dir", default=None, help="Optional folder of custom 2D images (beat_00.png...)")
    parser.add_argument("--clips-dir", default=None, help="Optional folder of 8-10s MP4 clips (e.g. Google Flow) to stitch")
    parser.add_argument("--audio-file", default=None, help="Optional pre-recorded MP3/WAV narration (or folder of beat_XX.mp3) e.g. exported Bunty audio")
    parser.add_argument("--scout", action="store_true", help="Run live yt-dlp viral niche scout first")
    parser.add_argument("--publish", choices=["dry-run", "scheduled", "public"], default="scheduled")
    parser.add_argument("--platforms", default=None, help="Comma-separated platforms: youtube,instagram,facebook (default from config)")
    parser.add_argument("--publish-dir", default=None, help="Publish an already-rendered episode folder directly with updated SEO & thumbnail")
    parser.add_argument("--no-llm", action="store_true", help="Use offline original story templates")
    parser.add_argument("--check-momentum", action="store_true", help="Check channel viral momentum via YouTube API")
    args = parser.parse_args()

    plat_list = (
        ["youtube", "instagram", "facebook"]
        if args.platforms and args.platforms.lower() == "all"
        else ([p.strip().lower() for p in args.platforms.split(",") if p.strip()] if args.platforms else None)
    )

    if args.publish_dir:
        res = publish_episode_dir(Path(args.publish_dir), mode=args.publish, platforms=plat_list)
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return

    if args.check_momentum:
        ok, sec, _ = has_oauth_credentials()
        if not ok:
            print(json.dumps({"status": "no_oauth", "expected_secret": str(sec)}, indent=2))
            return
        vids = fetch_recent_channel_videos()
        print(json.dumps(evaluate_viral_momentum(vids), indent=2, ensure_ascii=False))
        return

    formats = ["long", "short"] if args.format == "both" else [args.format]
    results = []
    for f in formats:
        res = run_production_pipeline(
            fmt=f,
            genre=args.genre,
            topic=args.topic,
            run_scout=args.scout,
            publish_mode=args.publish,
            use_llm=not args.no_llm,
            series_id=args.series,
            part=args.part,
            custom_frames_dir=Path(args.frames_dir) if args.frames_dir else None,
            custom_clips_dir=Path(args.clips_dir) if args.clips_dir else None,
            override_audio=Path(args.audio_file) if args.audio_file else None,
            platforms=plat_list,
        )
        results.append(res)
    print(json.dumps(results, indent=2, ensure_ascii=False))

    # Emit clear per-platform status to GitHub Actions Step Summary & fail visibly on partial platform failures
    failed_platforms: list[str] = []
    any_uploaded = False
    summary_lines = ["## Multi-Platform Publish Report", ""]
    for res in results:
        ep_title = res.get("title") or (res.get("seo") or {}).get("title") or res.get("winning_title") or "Untitled"
        summary_lines.append(f"- **Story ID:** `{res.get('story_id')}` | **Title:** {ep_title}")
        for plat, mf in (res.get("social_manifests") or {}).items():
            any_uploaded |= bool(mf.get("uploaded"))
            ok = bool(mf.get("uploaded")) or bool(mf.get("queued"))
            err = mf.get("error") or mf.get("note") or ""
            url = mf.get("youtube_url") or mf.get("instagram_url") or mf.get("facebook_url") or ""
            sched = mf.get("publish_at_utc") or mf.get("scheduled_publish_time") or ""
            if args.publish == "dry-run" and not mf.get("error") and not ok:
                summary_lines.append(f"- **{plat.upper()}**: Preview only")
            elif ok:
                summary_lines.append(f"- **{plat.upper()}**: OK ({url or sched})")
            else:
                summary_lines.append(f"- **{plat.upper()}**: FAILED — `{err}`")
                if args.publish != "dry-run" or mf.get("error"):
                    failed_platforms.append(f"{plat}: {err}")
                    if os.getenv("GITHUB_ACTIONS") == "true":
                        print(f"::error title={plat.upper()} publish failed::{err}")

    # Preserve the daily lock even when another platform failed in the same run.
    output_path = os.getenv("GITHUB_OUTPUT", "").strip()
    if output_path and args.publish == "scheduled" and any_uploaded:
        with open(output_path, "a", encoding="utf-8") as output:
            output.write("uploaded=true\n")

    summary_path = os.getenv("GITHUB_STEP_SUMMARY", "").strip()
    if summary_path:
        try:
            with open(summary_path, "a", encoding="utf-8") as sf:
                sf.write("\n".join(summary_lines) + "\n")
        except Exception:
            pass

    if failed_platforms and os.getenv("GITHUB_ACTIONS") == "true":
        raise SystemExit(
            "One or more enabled platforms failed in cloud run -> " + " | ".join(failed_platforms)
        )


if __name__ == "__main__":
    main()
