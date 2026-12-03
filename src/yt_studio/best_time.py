"""Best-time YouTube publish scheduler & viral-momentum detector."""
from datetime import datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

from .config import load_config


def next_best_publish_at(
    fmt: str = "short",
    now_utc: datetime | None = None,
    analytics_best_hour_local: int | None = None,
    cfg: dict | None = None,
    platform: str = "youtube",
) -> dict[str, Any]:
    """Compute the next optimal publishAt UTC ISO-8601 & Unix timestamp per platform (youtube/instagram/facebook)."""
    cfg = cfg or load_config()
    sched = cfg.get("schedule", {}).get("best_publish_windows_ist", {})
    social_cfg = cfg.get("social", {})
    tz_name = cfg.get("channel", {}).get("timezone", "Asia/Kolkata")
    tz = ZoneInfo(tz_name)

    now_utc = now_utc or datetime.now(timezone.utc)
    now_local = now_utc.astimezone(tz)

    plat = platform.lower().strip()
    if analytics_best_hour_local is not None:
        slots = [f"{analytics_best_hour_local:02d}:00"]
    elif plat in ("instagram", "facebook") and plat in social_cfg:
        slots = list(social_cfg[plat].get("best_publish_windows_ist") or ["19:30"])
    else:
        slots = sched.get("shorts" if fmt == "short" else "long_form", ["20:00"])

    best_days = set(sched.get("best_days_long", [])) if plat == "youtube" else set()
    candidates: list[datetime] = []

    for day_offset in range(0, 8):
        day_dt = now_local + timedelta(days=day_offset)
        day_name = day_dt.strftime("%A")
        if plat == "youtube" and fmt == "long" and best_days and day_name not in best_days:
            continue
        for hhmm in slots:
            hh, mm = map(int, hhmm.split(":"))
            cand_local = day_dt.replace(hour=hh, minute=mm, second=0, microsecond=0)
            if cand_local > now_local + timedelta(minutes=20):
                candidates.append(cand_local)

    if not candidates:
        cand_local = (now_local + timedelta(hours=2)).replace(minute=0, second=0, microsecond=0)
    else:
        cand_local = min(candidates)

    cand_utc = cand_local.astimezone(timezone.utc)
    return {
        "platform": plat,
        "publish_at_utc": cand_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "publish_at_local": cand_local.isoformat(),
        "publish_at_unix": int(cand_utc.timestamp()),
        "timezone": tz_name,
        "format": fmt,
    }


def next_best_social_slots(
    fmt: str = "short",
    now_utc: datetime | None = None,
    cfg: dict | None = None,
) -> dict[str, dict[str, Any]]:
    """Return optimal staggered publish slots across YouTube Shorts, Instagram Reels, and Facebook Reels."""
    cfg = cfg or load_config()
    now_utc = now_utc or datetime.now(timezone.utc)
    return {
        "youtube": next_best_publish_at(fmt=fmt, now_utc=now_utc, cfg=cfg, platform="youtube"),
        "instagram": next_best_publish_at(fmt="reel", now_utc=now_utc, cfg=cfg, platform="instagram"),
        "facebook": next_best_publish_at(fmt="reel", now_utc=now_utc, cfg=cfg, platform="facebook"),
    }


def evaluate_viral_momentum(channel_videos: list[dict[str, Any]], min_multiple: float = 2.0) -> dict[str, Any]:
    """Detect if any recent channel upload has crossed >=2.0x channel median and trigger follow-up Shorts/Part-2."""
    if len(channel_videos) < 2:
        return {"viral_hits": [], "trigger_followup": False, "reason": "Fewer than 2 channel videos available"}
    views_sorted = sorted(int(v.get("views", 0)) for v in channel_videos)
    mid = len(views_sorted) // 2
    median_views = views_sorted[mid] if len(views_sorted) % 2 else (views_sorted[mid - 1] + views_sorted[mid]) / 2.0
    hits = []
    for v in channel_videos:
        vw = int(v.get("views", 0))
        mult = (vw / median_views) if median_views > 0 else 0.0
        if mult >= min_multiple:
            hits.append({
                "video_id": v.get("id", ""),
                "title": v.get("title", ""),
                "views": vw,
                "channel_median": int(median_views),
                "multiple": round(mult, 2),
            })
    hits.sort(key=lambda r: -r["multiple"])
    return {
        "channel_median": int(median_views),
        "viral_hits": hits,
        "trigger_followup": len(hits) > 0,
        "recommended_action": (
            f"Create Part 2 + 2 Shorts spinning off '{hits[0]['title']}' ({hits[0]['multiple']}x median) at next peak slot."
            if hits
            else "Continue regular daily Shorts + 2x/week Long cadence."
        ),
    }
