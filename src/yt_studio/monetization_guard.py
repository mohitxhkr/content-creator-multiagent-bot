"""YouTube Partner Program (YPP) & Advertiser-Friendly Monetization Compliance Auditor."""
import hashlib
import re
from pathlib import Path
from typing import Any

# Words that commonly trigger Yellow ($) limited ads when used in titles, thumbnails, or first 30s
_HIGH_RISK_AD_TERMS: tuple[str, ...] = (
    "maut",
    "death",
    "dead",
    "kill",
    "murder",
    "khoon",
    "blood",
    "bloody",
    "gore",
    "torture",
    "suicide",
    "corpse",
    "lash",
    "morgue",
    "मौत",
    "खून",
    "लाश",
    "हत्या",
    "मरे",
    "सड़ा",
)

# Overused AI-slop horror cliches that reduce novelty and trigger repetitious-content patterns
_CLICHE_PATTERNS: tuple[str, ...] = (
    "shutter",
    "guard",
    "infected",
    "zombie",
    "rule #1",
    "rule number",
    "drop",
    "phone vibrate",
    "knock",
)


def _find_terms(text: str, terms: tuple[str, ...]) -> list[str]:
    low = text.lower()
    hits = []
    for term in terms:
        # Python's \w excludes vowel signs. Treat Hindi combining marks as
        # part of the word so कमरे and कैमरे don't match the standalone मरे.
        if re.search(rf"(?<![\w\u0900-\u0903\u093a-\u094f\u0951-\u0957\u0962\u0963]){re.escape(term)}"
                     rf"(?![\w\u0900-\u0903\u093a-\u094f\u0951-\u0957\u0962\u0963])", low):
            hits.append(term)
    return hits


def _hash_file(path: Path) -> str | None:
    if not path.exists() or not path.is_file():
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def audit_monetization_compliance(
    pkg: dict[str, Any],
    seo: dict[str, Any],
    beats_timings: list[dict[str, Any]] | None = None,
    frame_paths: list[list[Path]] | None = None,
    series_history: list[str] | None = None,
) -> dict[str, Any]:
    """Audit a story/video package against YPP Inauthentic Content, Ad-Friendly ($), and Metadata policies."""
    title = str(seo.get("title") or (pkg.get("winning_package") or {}).get("title") or "")
    thumb = str(seo.get("thumbnail_text") or (pkg.get("winning_package") or {}).get("thumb") or "")
    desc = str(seo.get("description") or "")
    beats = pkg.get("beats") or []

    # 1. Advertiser-Friendly Check (especially critical first 30 seconds + packaging)
    opening_beats = []
    acc_t = 0.0
    for idx, b in enumerate(beats):
        dur = float((beats_timings[idx]["duration"]) if beats_timings and idx < len(beats_timings) else 3.5)
        opening_beats.append(f"{b.get('vo', '')} {b.get('subtitle', '')}")
        acc_t += dur
        if acc_t >= 30.0:
            break

    early_text = " ".join([title, thumb, desc] + opening_beats)
    full_text = " ".join([early_text] + [f"{b.get('vo', '')} {b.get('subtitle', '')}" for b in beats])

    early_ad_flags = _find_terms(early_text, _HIGH_RISK_AD_TERMS)
    full_ad_flags = _find_terms(full_text, _HIGH_RISK_AD_TERMS)

    ad_status = "GREEN"
    if early_ad_flags:
        ad_status = "YELLOW_RISK"
    elif len(full_ad_flags) >= 2:
        ad_status = "CAUTION"

    # 2. Visual & Narrative Originality (YPP Inauthentic / Repetitious Content check)
    visual_hashes: list[str] = []
    if frame_paths:
        for group in frame_paths:
            if group:
                h = _hash_file(Path(group[0]))
                if h:
                    visual_hashes.append(h)

    unique_visuals = len(set(visual_hashes))
    total_visuals = len(visual_hashes) or len(beats)
    visual_uniqueness_ratio = round(unique_visuals / max(1, total_visuals), 2) if visual_hashes else None

    full_low = full_text.lower()
    cliche_hits = [c for c in _CLICHE_PATTERNS if c in full_low]

    # Check if recent channel episodes share the exact same story ID or heavy topic overlap
    overlap_flags: list[str] = []
    if series_history and pkg.get("id") in series_history:
        overlap_flags.append(f"story_id '{pkg.get('id')}' already appears in recent uploads")

    inauthentic_risk = "LOW"
    warnings: list[str] = []
    fixes: list[str] = []

    if early_ad_flags:
        warnings.append(
            f"Ad-suitability risk in title/hook/first-30s: found sensitive terms {early_ad_flags}."
        )
        fixes.append(
            "Replace 'maut/khoon/morgue' in title, description, and opening 30s with psychological mystery terms (e.g., 'raaz', 'aakhri mauka', 'laal nishaan')."
        )
    elif full_ad_flags:
        warnings.append(
            f"Mild dark horror words later in script {full_ad_flags}; keep visuals non-graphic to retain Green ($)."
        )

    if visual_uniqueness_ratio is not None and visual_uniqueness_ratio < 0.85:
        inauthentic_risk = "MEDIUM"
        warnings.append(
            f"Only {unique_visuals}/{total_visuals} frames are visually distinct ({int(visual_uniqueness_ratio*100)}%); avoid reusing cropped frames across future uploads to satisfy YPP Inauthentic Content policy."
        )
        fixes.append("Generate distinct unique artwork for every visual beat in upcoming videos.")

    if len(cliche_hits) >= 4:
        warnings.append(
            f"High horror trope density ({cliche_hits}); vary settings across Indian folklore, psychological paradoxes, and mystery landmarks."
        )
        fixes.append("Rotate to fresh non-zombie/non-shutter story archetypes for next episode.")

    if "fiction" not in desc.lower() and "animated" not in desc.lower() and "kalpanik" not in desc.lower():
        warnings.append("Description lacks clear 'Fictional 2D Animated Story' context disclaimer.")
        fixes.append("Include fictional animated entertainment disclaimer in YouTube description.")

    if "sachchi" in title.lower() or "sacchi" in title.lower() or "true story" in title.lower():
        warnings.append("Title claims 'true story' on fictional AI horror; YouTube YPP prefers accurate fiction framing.")
        fixes.append("Remove 'True Story / Sacchi Kahani' from fictional horror titles.")

    overall_ypp_ready = (ad_status == "GREEN") and (inauthentic_risk == "LOW") and not overlap_flags

    return {
        "ypp_ready": overall_ypp_ready,
        "ad_suitability": ad_status,
        "inauthentic_content_risk": inauthentic_risk,
        "synthetic_disclosure_required": False,  # Stylized non-realistic 2D cartoon animation
        "synthetic_disclosure_note": (
            "Stylized 2D comic cartoon animation generally does not require the 'Altered or synthetic content' "
            "flag (required only for realistic people/events); keep Made-for-Kids=False and frame clearly as fictional animation."
        ),
        "early_30s_ad_flags": early_ad_flags,
        "full_script_ad_flags": full_ad_flags,
        "visual_uniqueness_ratio": visual_uniqueness_ratio,
        "cliche_hits": cliche_hits,
        "overlap_flags": overlap_flags,
        "warnings": warnings,
        "recommended_fixes": fixes,
    }


_META_CROSSPOST_LEAK_TERMS: tuple[str, ...] = (
    "youtube",
    "subscribe",
    "bell icon",
    "tiktok",
    "capcut",
    "ytshorts",
    "shorts feed",
)


def audit_cross_platform_monetization(
    pkg: dict[str, Any],
    seo: dict[str, Any],
    social_packages: dict[str, dict[str, Any]] | None = None,
    reel_duration_sec: float | None = None,
    beats_timings: list[dict[str, Any]] | None = None,
    frame_paths: list[list[Path]] | None = None,
    series_history: list[str] | None = None,
) -> dict[str, Any]:
    """Audit simultaneous YouTube YPP + Meta (Instagram & Facebook Reels) monetization eligibility."""
    yt_audit = audit_monetization_compliance(
        pkg=pkg,
        seo=seo,
        beats_timings=beats_timings,
        frame_paths=frame_paths,
        series_history=series_history,
    )

    social_packages = social_packages or {}
    meta_warnings: list[str] = []
    meta_fixes: list[str] = []

    for plat in ("instagram", "facebook"):
        sp = social_packages.get(plat) or {}
        cap = str(sp.get("caption", "")).lower()
        leaks = [t for t in _META_CROSSPOST_LEAK_TERMS if t in cap]
        if leaks:
            meta_warnings.append(f"{plat.title()} caption contains competing-platform terms {leaks} (hurts Reels reach/originality).")
            meta_fixes.append(f"Use native {plat.title()} CTAs ('Follow for Part 2' / 'Comment your guess') instead of {leaks}.")
        hashtags = [w for w in cap.split() if w.startswith("#")]
        if len(hashtags) > 6:
            meta_warnings.append(f"{plat.title()} caption has {len(hashtags)} hashtags; 3-5 niche hashtags perform best on Meta Reels.")
            meta_fixes.append("Trim Instagram/Facebook hashtags to <=5 hyper-relevant niche tags.")

    if reel_duration_sec is not None and reel_duration_sec > 90.0:
        meta_warnings.append(
            f"Raw Short duration is {reel_duration_sec:.1f}s (>90s Instagram Reels limit); build a <=89s watermark-free reel variant before uploading."
        )
        meta_fixes.append("Run prepare_reel_mp4(..., max_duration_sec=89.0) so IG & FB receive a native <=89s H.264/AAC cut.")

    meta_ready = (yt_audit["ad_suitability"] == "GREEN") and (yt_audit["inauthentic_content_risk"] == "LOW") and not meta_warnings
    return {
        **yt_audit,
        "meta_monetization_ready": meta_ready,
        "meta_originality_policy": "ORIGINAL_2D_FICTION_UNWATERMARKED",
        "meta_ai_disclosure_note": (
            "Meta Content Monetization allows AI-assisted 2D storytelling with original narration and editing; "
            "always upload clean watermark-free MP4s and avoid cross-platform prompts ('Subscribe/TikTok/YouTube')."
        ),
        "meta_warnings": meta_warnings,
        "meta_fixes": meta_fixes,
        "all_platforms_ready": bool(yt_audit["ypp_ready"] and meta_ready),
    }
