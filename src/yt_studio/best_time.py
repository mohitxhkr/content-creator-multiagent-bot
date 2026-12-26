"""Best-time YouTube publish scheduler & viral-momentum detector."""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from typing import Any
from urllib.request import Request, urlopen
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
        slots = sched.get("shorts" if fmt == "short" else "long_form", ["20:30"])

    best_days = set(sched.get("best_days_long", [])) if plat == "youtube" else set()
    candidates: list[datetime] = []

    for day_offset in range(0, 8):
        day_dt = now_local + timedelta(days=day_offset)
        day_name = day_dt.strftime("%A")
        if plat == "youtube" and fmt == "long" and best_days and day_name not in best_days:
            continue
        recovery = cfg.get("schedule", {}).get("recovery_slots_ist", {}).get(day_dt.date().isoformat())
        day_slots = list(slots)
        if recovery and fmt != "long" and plat in ("youtube", "facebook") and analytics_best_hour_local is None:
            day_slots.append(recovery)
        # Rotate the preferred slot by day so uploads don't stick to one identical clock time every day
        if analytics_best_hour_local is None and len(day_slots) > 1 and not recovery:
            rot = day_dt.toordinal() % len(day_slots)
            day_slots = [day_slots[rot]]
        for hhmm in day_slots:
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
    """Describe relative performance. Only verified viewer requests can qualify a sequel."""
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
        "trigger_followup": False,
        "recommended_action": (
            "Review the strongest video's opening and pacing for a new standalone story."
            if hits
            else "Continue regular daily Shorts + 2x/week Long cadence."
        ),
    }


def should_skip_daily_schedule(
    event_name: str,
    analytics_dir: Path,
    repo: str = "",
    current_run_id: str = "",
    gh_token: str = "",
    now_utc: datetime | None = None,
    tz_name: str = "Asia/Kolkata",
    publish_mode: str = "scheduled",
) -> tuple[bool, str]:
    """Guard scheduled uploads from both cron and Cloudflare dispatches."""
    if publish_mode != "scheduled" or event_name not in ("schedule", "workflow_dispatch"):
        return False, "No scheduled upload requested"

    tz = ZoneInfo(tz_name)
    now_dt = now_utc or datetime.now(timezone.utc)
    today_local = now_dt.astimezone(tz).strftime("%Y-%m-%d")

    marker = analytics_dir / "last_cloud_publish_ist.txt"
    if marker.exists():
        saved_date = marker.read_text(encoding="utf-8", errors="ignore").strip()
        if saved_date == today_local:
            return True, f"Daily cache marker already recorded publish for {today_local} ({tz_name})"

    if repo and gh_token:
        try:
            url = (
                f"https://api.github.com/repos/{repo}/actions/workflows/"
                "daily_horror_pipeline.yml/runs?status=completed&per_page=10"
            )
            req = Request(
                url,
                headers={
                    "Authorization": f"Bearer {gh_token}",
                    "Accept": "application/vnd.github+json",
                    "User-Agent": "Content-Creator-Agents",
                },
            )
            with urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            for r in data.get("workflow_runs", []):
                if str(r.get("id", "")) == str(current_run_id):
                    continue
                if r.get("conclusion") != "success":
                    continue
                # Only completed production runs count. A preview also returns success.
                if r.get("display_title") != "Daily publish" or r.get("head_branch") != "main":
                    continue
                ts = str(r.get("created_at") or "").replace("Z", "+00:00")
                if ts:
                    r_date = datetime.fromisoformat(ts).astimezone(tz).strftime("%Y-%m-%d")
                    if r_date == today_local:
                        return True, f"GitHub Actions run {r.get('id')} ({r.get('event')}) already succeeded today ({today_local} {tz_name})"
        except Exception:
            pass

    return False, f"Ready to publish scheduled Reel for {today_local} ({tz_name})"


def mark_daily_cloud_published(
    analytics_dir: Path,
    now_utc: datetime | None = None,
    tz_name: str = "Asia/Kolkata",
) -> str:
    """Persist today's local IST publish date marker into analytics_dir for actions/cache."""
    analytics_dir.mkdir(parents=True, exist_ok=True)
    tz = ZoneInfo(tz_name)
    today_local = (now_utc or datetime.now(timezone.utc)).astimezone(tz).strftime("%Y-%m-%d")
    (analytics_dir / "last_cloud_publish_ist.txt").write_text(today_local + "\n", encoding="utf-8")
    return today_local
