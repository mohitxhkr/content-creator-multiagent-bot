"""Continuous YouTube channel monitor: analytics pattern learning, comment triage, safe auto-reply, and Pin selection."""
import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .best_time import evaluate_viral_momentum
from .config import ROOT_DIR, ensure_dirs, load_config
from .sequels import requests_part_two, viewer_requests
from .viral_scout import infer_subgenre
from .youtube_api import (
    fetch_channel_comment_threads,
    fetch_recent_channel_videos,
    has_oauth_credentials,
    optimize_channel_search_seo,
    post_first_comment,
    reply_to_comment,
    triage_comments,
)


def _detect_title_traits(title: str) -> list[str]:
    traits: list[str] = []
    low = title.lower()
    if "?" in title or any(w in low for w in ("kyun", "kaise", "kaun", "why", "who")):
        traits.append("open_question")
    if any(ch.isdigit() for ch in title):
        traits.append("concrete_number")
    if any(w in low for w in ("part", "p1", "p2", "s1", "e1", "e2")):
        traits.append("serialized_part")
    if any(w in low for w in ("chakwa", "talkies", "haveli", "baba", "gaon", "night")):
        traits.append("indian_folklore_landmark")
    return traits or ["atmospheric_hook"]


def analyze_channel_winners(channel_videos: list[dict[str, Any]]) -> dict[str, Any]:
    """Identify which story subgenre, format, and title traits earn highest views/engagement on YOUR channel."""
    if not channel_videos:
        return {
            "total_videos": 0,
            "top_videos": [],
            "winning_pattern": {
                "winning_subgenre": "village_folklore_prohibition",
                "winning_format": "short",
                "winning_title_traits": ["concrete_number", "open_question", "indian_folklore_landmark"],
                "future_story_directive": (
                    "Lead with Pre-Existing Belief + Domestic Reference + Prohibition Indian folklore "
                    "(Rahasyami Kuan, Gaon Ki Chudail, Pahaadon Ka Bhoot, Kala Jadu) & Night Job Rules."
                ),
            },
        }

    enriched: list[dict[str, Any]] = []
    subgenre_views: dict[str, int] = {}
    fmt_views: dict[str, int] = {}
    trait_views: dict[str, int] = {}

    for v in channel_videos:
        views = int(v.get("views", 0))
        likes = int(v.get("likes", 0))
        comments = int(v.get("comments", 0))
        eng = round(((likes + comments) / max(1, views)) * 100.0, 2) if views > 0 else 0.0
        sg = infer_subgenre(str(v.get("title", "")))
        fmt = str(v.get("format") or ("short" if int(v.get("duration_sec", 0)) <= 180 else "long"))
        traits = _detect_title_traits(str(v.get("title", "")))

        weight = max(1, views + likes * 5 + comments * 10)
        subgenre_views[sg] = subgenre_views.get(sg, 0) + weight
        fmt_views[fmt] = fmt_views.get(fmt, 0) + weight
        for tr in traits:
            trait_views[tr] = trait_views.get(tr, 0) + weight

        enriched.append({
            "id": v.get("id", ""),
            "title": v.get("title", ""),
            "format": fmt,
            "subgenre": sg,
            "views": views,
            "likes": likes,
            "comments": comments,
            "engagement_pct": eng,
            "title_traits": traits,
        })

    enriched.sort(key=lambda r: (-r["views"], -r["likes"]))
    winning_sg = max(subgenre_views.items(), key=lambda kv: kv[1])[0]
    winning_fmt = max(fmt_views.items(), key=lambda kv: kv[1])[0]
    top_traits = [k for k, _ in sorted(trait_views.items(), key=lambda kv: -kv[1])[:3]]
    best = enriched[0]

    momentum = evaluate_viral_momentum(channel_videos)
    directive = (
        f"Double down on '{winning_sg}' ({winning_fmt.upper()}) using {', '.join(top_traits)} hooks inspired by top performer "
        f"'{best['title']}' ({best['views']} views). Keep 100% original plot & Green-$ safety."
    )
    return {
        "total_videos": len(enriched),
        "best_video": best,
        "top_videos": enriched[:5],
        "momentum": momentum,
        "winning_pattern": {
            "winning_subgenre": winning_sg,
            "winning_format": winning_fmt,
            "winning_title_traits": top_traits,
            "future_story_directive": directive,
        },
    }


def _trim_under_30_words(text: str) -> str:
    words = text.strip().split()
    if len(words) <= 28:
        return " ".join(words)
    return " ".join(words[:28]).rstrip(",;:") + "..."


def draft_comment_reply(
    comment_text: str,
    category: str,
    video_title: str,
) -> str | None:
    """Draft a <30-word channel-voice persona reply respecting yt-comment rules (skip Bait)."""
    if category == "bait":
        return None

    ch_name = load_config().get("channel", {}).get("name", "LateNight Scares")
    if requests_part_two(comment_text):
        return "Tumhari request mil gayi! Is kahani ka kaunsa raaz tum aur samajhna chahoge?"
    from .config import get_gemini_api_keys
    gemini_keys = get_gemini_api_keys()
    if gemini_keys:
        # pyrefly: ignore[missing-import]
        from google import genai
        prompt = (
            f"You are {ch_name}, a mysterious Hindi/Hinglish 3D animated horror storyteller.\n"
            f"Write a natural reply UNDER 24 WORDS to this viewer comment on video '{video_title}'.\n"
            f"Category: {category}. Comment: \"{comment_text}\"\n"
            "Rules: Warm Hinglish storyteller voice. Never promise or tease sequels or release dates. Answer corrections plainly, zero profanity. Return ONLY the reply text."
        )
        for cur_key in gemini_keys:
            try:
                client = genai.Client(api_key=cur_key)
                resp = client.models.generate_content(model="gemini-2.5-flash", contents=prompt)
                cand = (resp.text or "").strip().strip('"')
                if cand and "thanks!" not in cand.lower():
                    return _trim_under_30_words(cand)
            except Exception:
                continue

    if category == "questions":
        return "Tumhe kis clue se sabse pehle shak hua?"
    if category == "corrections":
        return _trim_under_30_words(
            "Point bilkul sahi pakda aapne — agle episode mein detail aur tight rakhenge. Dhanyawad!"
        )
    return _trim_under_30_words(
        "Shukriya itni dhyan se dekhne ke liye! Kaunsa scene sabse zyada chilling laga?"
    )


def run_channel_monitor(
    auto_reply: bool = True,
    max_replies: int = 5,
    max_videos: int = 12,
    refresh_calendar: bool = True,
) -> dict[str, Any]:
    """Run analytics winner discovery, comment triage + auto-replies, and weekly calendar refresh."""
    cfg = load_config()
    dirs = ensure_dirs(cfg)
    analytics_dir = dirs["analytics_dir"]
    insights_path = analytics_dir / "channel_insights.json"
    replied_log_path = analytics_dir / "replied_comments.json"

    ok_creds, sec_path, _ = has_oauth_credentials()
    if not ok_creds:
        return {"status": "no_oauth", "expected_secret": str(sec_path)}

    videos = fetch_recent_channel_videos(max_results=max_videos)
    video_map = {v["id"]: v for v in videos}
    winner_report = analyze_channel_winners(videos)

    replied_ids: set[str] = set()
    if replied_log_path.exists():
        try:
            replied_ids = set(json.loads(replied_log_path.read_text(encoding="utf-8")))
        except Exception:
            replied_ids = set()

    threads = fetch_channel_comment_threads([v["id"] for v in videos], max_per_video=100)
    demand = viewer_requests(videos, threads)
    # The wider demand scan should not expand the reply queue.
    reply_threads = []
    remaining = {v["id"]: 20 for v in videos[:8]}
    for thread in threads:
        vid = thread["video_id"]
        if thread.get("is_viewer") and remaining.get(vid, 0):
            remaining[vid] -= 1
            reply_threads.append(thread)
    triaged = triage_comments([
        {
            "comment_id": t["comment_id"],
            "video_id": t["video_id"],
            "author": t["author"],
            "text": t["text"],
            "already_replied": str(t["already_replied"]),
        }
        for t in reply_threads
    ])

    thread_by_id = {t["comment_id"]: t for t in threads}
    drafted_actions: list[dict[str, Any]] = []
    posted_replies: list[dict[str, Any]] = []

    ch_name = cfg.get("channel", {}).get("name", "LateNight Scares")
    for cat in ("questions", "corrections", "praise"):
        for c in triaged["piles"][cat]:
            if auto_reply and len(posted_replies) >= max_replies:
                break
            cid = str(c.get("comment_id", ""))
            orig = thread_by_id.get(cid, {})
            if not cid or cid in replied_ids or orig.get("already_replied"):
                continue
            vid_title = (video_map.get(str(c.get("video_id", "")), {}) or {}).get("title", f"{ch_name} Story")
            reply_text = draft_comment_reply(str(c.get("text", "")), cat, vid_title)
            if not reply_text:
                continue
            item = {
                "comment_id": cid,
                "video_id": c.get("video_id"),
                "category": cat,
                "comment_text": c.get("text"),
                "reply_text": reply_text,
                "posted": False,
            }
            if auto_reply and len(posted_replies) < max_replies:
                try:
                    post_res = reply_to_comment(cid, reply_text)
                    item["posted"] = True
                    item["reply_id"] = post_res.get("reply_id")
                    replied_ids.add(cid)
                    posted_replies.append(item)
                except Exception as exc:
                    item["error"] = str(exc)
            drafted_actions.append(item)

    replied_log_path.write_text(json.dumps(sorted(replied_ids), indent=2), encoding="utf-8")

    # Seed a 1-word debate starter comment on recent public YouTube Shorts that still have 0 comments
    seeded_path = analytics_dir / "seeded_comment_videos.json"
    seeded_ids: set[str] = set()
    if seeded_path.exists():
        try:
            seeded_ids = set(json.loads(seeded_path.read_text(encoding="utf-8")))
        except Exception:
            seeded_ids = set()
    seeded_now: list[str] = []
    if auto_reply and ok_creds and videos:
        for v in videos[:8]:
            vid_id = str(v.get("id") or "")
            if not vid_id or vid_id in seeded_ids or int(v.get("comments", 0)) > 0:
                continue
            v_title = str(v.get("title") or "")
            if "zombie" in v_title.lower():
                starter = "Tumhare paas 40 second hain: 1 (Chhupke raho) ya 2 (Bhaago)? Comment karo!"
            elif any(k in v_title.lower() for k in ("kuan", "chudail", "peepal", "chhat", "kapde", "chakwa")):
                starter = "Sach batana: 1 (Awaaz pe mudte) ya 2 (Seedha ghar bhaagte)? Vote karo!"
            else:
                starter = "Aisi raat mein tum kya karte: 1 (Check karte) ya 2 (Wapas mudte)? Comment karo!"
            try:
                res = post_first_comment(vid_id, starter)
                if res.get("posted"):
                    seeded_ids.add(vid_id)
                    seeded_now.append(vid_id)
            except Exception:
                pass
            if len(seeded_now) >= 3:
                break
        if seeded_now:
            seeded_path.write_text(json.dumps(sorted(seeded_ids), indent=2), encoding="utf-8")

    meta_summary = None
    try:
        from .meta_api import monitor_meta_social
        meta_summary = monitor_meta_social(auto_reply=auto_reply, max_replies=max_replies)
    except Exception as exc:
        meta_summary = {"status": "error", "error": str(exc)}

    channel_seo = None
    if ok_creds:
        try:
            channel_seo = optimize_channel_search_seo(cfg)
        except Exception as exc:
            channel_seo = {"updated": False, "error": str(exc)}

    top_questions = [q.get("text", "") for q in triaged["piles"]["questions"][:5]]
    for iq in (meta_summary or {}).get("top_ig_questions", []) or []:
        if iq and iq not in top_questions:
            top_questions.append(iq)
    top_ig_reels = (meta_summary or {}).get("top_ig_reels") or []

    insights = {
        "run_id": os.getenv("GITHUB_RUN_ID", ""),
        "run_attempt": os.getenv("GITHUB_RUN_ATTEMPT", ""),
        "part_two_requests": demand,
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "channel_video_count": winner_report["total_videos"],
        "best_video": winner_report.get("best_video"),
        "top_videos": winner_report.get("top_videos", []),
        "recent_uploads": [{"id": v.get("id"), "title": v.get("title", ""),
                            "genre": infer_subgenre(v.get("title", ""))} for v in videos],
        "best_ig_reel": top_ig_reels[0] if top_ig_reels else None,
        "top_ig_reels": top_ig_reels,
        "momentum": winner_report.get("momentum"),
        "winning_pattern": winner_report.get("winning_pattern"),
        "comment_counts": triaged["counts"],
        "pin_candidate": triaged.get("pin_candidate"),
        "top_viewer_questions": top_questions[:8],
        "drafted_or_posted_replies": drafted_actions,
        "posted_count": len(posted_replies),
    }
    insights_path.write_text(json.dumps(insights, indent=2, ensure_ascii=False), encoding="utf-8")

    calendar_summary = None
    if refresh_calendar:
        try:
            from .weekly_planner import build_weekly_calendar
            calendar_summary = build_weekly_calendar()
        except Exception:
            calendar_summary = None

    return {
        "status": "ok",
        "insights_path": str(insights_path),
        "videos_reviewed": len(videos),
        "winning_pattern": winner_report.get("winning_pattern"),
        "comments_scanned": len(threads),
        "comment_counts": triaged["counts"],
        "posted_replies": len(posted_replies),
        "pin_candidate": triaged.get("pin_candidate"),
        "channel_seo": channel_seo,
        "weekly_calendar_path": calendar_summary.get("json_path") if calendar_summary else None,
        "meta_social_monitor": meta_summary,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Continuous Channel Monitor, Pattern Learner & Comment Auto-Replier")
    parser.add_argument("--auto-reply", action="store_true", help="Post generated <30-word Hinglish replies live to unanswered comments")
    parser.add_argument("--max-replies", type=int, default=5, help="Max live comment replies per run")
    parser.add_argument("--no-calendar", action="store_true", help="Skip rebuilding the 7-day content calendar")
    args = parser.parse_args()

    res = run_channel_monitor(
        auto_reply=args.auto_reply,
        max_replies=args.max_replies,
        refresh_calendar=not args.no_calendar,
    )
    print(json.dumps(res, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
