"""Official Meta Graph API integration for Instagram Reels & Facebook Page Reels publishing, queue scheduling, and comments."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import subprocess
import time
from typing import Any

# pyrefly: ignore[missing-import]
import cv2
# pyrefly: ignore[missing-import]
import requests

from .config import ROOT_DIR, ensure_dirs, get_ffmpeg_exe, load_config
from .youtube_api import triage_comments


def _meta_creds() -> dict[str, str]:
    return {
        "access_token": os.getenv("META_ACCESS_TOKEN", "").strip(),
        "ig_user_id": os.getenv("META_IG_USER_ID", "").strip(),
        "fb_page_id": os.getenv("META_FB_PAGE_ID", "").strip(),
        "graph_version": os.getenv("META_GRAPH_VERSION", "v22.0").strip() or "v22.0",
    }


def has_meta_credentials(platform: str | None = None) -> tuple[bool, list[str]]:
    """Return whether required Meta Graph API env credentials exist without exposing secret values."""
    c = _meta_creds()
    missing: list[str] = []
    if not c["access_token"]:
        missing.append("META_ACCESS_TOKEN")
    if platform in (None, "instagram") and not c["ig_user_id"]:
        missing.append("META_IG_USER_ID")
    if platform in (None, "facebook") and not c["fb_page_id"]:
        missing.append("META_FB_PAGE_ID")
    if platform is None:
        has_any = bool(c["access_token"] and (c["ig_user_id"] or c["fb_page_id"]))
        return has_any, missing
    return len(missing) == 0, missing


def _probe_duration_sec(video_path: Path) -> float:
    cap = cv2.VideoCapture(str(video_path))
    try:
        fps = cap.get(cv2.CAP_PROP_FPS) or 24.0
        frames = cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0.0
        if frames > 0 and fps > 0:
            return round(float(frames / fps), 2)
    finally:
        cap.release()
    return 0.0


def prepare_reel_mp4(src_mp4: Path, out_mp4: Path, max_duration_sec: float = 89.0) -> dict[str, Any]:
    """Produce a clean, watermark-free H.264/AAC-LC 9:16 MP4 compliant with Instagram & Facebook Reels (<=89s)."""
    src_mp4 = Path(src_mp4)
    out_mp4 = Path(out_mp4)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)

    dur = _probe_duration_sec(src_mp4)
    ffmpeg = get_ffmpeg_exe()

    # Preserve complete narrative inside <=89s AND encode crisp 720x1280 Meta-compliant stream (<~6MB so rupload never hits 35s timeout)
    factor = min(1.38, max(1.02, round(dur / max(15.0, max_duration_sec - 1.5), 3))) if dur > max_duration_sec else 1.0
    vf_parts = [f"setpts=PTS/{factor:.4f}"] if factor > 1.0 else []
    vf_parts.extend(["fps=30", "scale=720:1280:flags=lanczos"])
    cmd = [
        ffmpeg,
        "-y",
        "-i",
        str(src_mp4),
        "-vf",
        ",".join(vf_parts),
    ]
    if factor > 1.0:
        cmd += ["-filter:a", f"atempo={factor:.4f}"]
    cmd += [
        "-c:v",
        "libx264",
        "-profile:v",
        "high",
        "-level",
        "4.0",
        "-preset",
        "medium",
        "-crf",
        "25",
        "-maxrate",
        "550k",
        "-bufsize",
        "1100k",
        "-g",
        "60",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "96k",
        "-ar",
        "48000",
        "-ac",
        "2",
        "-movflags",
        "+faststart",
        str(out_mp4),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=240)
    if proc.returncode != 0 or not out_mp4.exists():
        # Safe fallback copy/trim
        subprocess.run(
            [ffmpeg, "-y", "-i", str(src_mp4), "-t", f"{max_duration_sec:.1f}", "-c", "copy", "-movflags", "+faststart", str(out_mp4)],
            capture_output=True,
            timeout=90,
        )
    new_dur = _probe_duration_sec(out_mp4)
    return {"reel_path": str(out_mp4), "duration_sec": new_dur, "speed_factor": factor, "adjusted": factor > 1.0}


def upload_facebook_reel(
    video_path: Path,
    caption: str,
    publish_at_unix: int | None = None,
    mode: str = "scheduled",
    manifest_out: Path | None = None,
) -> dict[str, Any]:
    """Publish or natively schedule a Facebook Page Reel via Meta Graph API /{page_id}/video_reels."""
    c = _meta_creds()
    ok_creds, missing = has_meta_credentials("facebook")
    manifest: dict[str, Any] = {
        "platform": "facebook",
        "mode": mode,
        "video_path": str(video_path),
        "caption": caption,
        "scheduled_publish_time": int(publish_at_unix) if (mode == "scheduled" and publish_at_unix) else None,
        "uploaded": False,
        "facebook_video_id": None,
        "facebook_url": None,
    }

    if mode == "dry-run" or not ok_creds:
        manifest["note"] = (
            "Dry-run Facebook Reels manifest saved."
            if mode == "dry-run"
            else f"Missing Meta env vars {missing}; saved ready-to-upload Facebook manifest instead."
        )
        if manifest_out:
            manifest_out.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
        return manifest

    base = f"https://graph.facebook.com/{c['graph_version']}/{c['fb_page_id']}/video_reels"
    start_resp = requests.post(
        base,
        data={"upload_phase": "start", "access_token": c["access_token"]},
        timeout=30,
    )
    start_resp.raise_for_status()
    start_data = start_resp.json()
    vid_id = start_data["video_id"]
    upload_url = start_data["upload_url"]

    file_size = Path(video_path).stat().st_size
    with open(video_path, "rb") as fh:
        up_resp = requests.post(
            upload_url,
            headers={
                "Authorization": f"OAuth {c['access_token']}",
                "offset": "0",
                "file_size": str(file_size),
                "Content-Type": "application/octet-stream",
            },
            data=fh,
            timeout=180,
        )
    up_resp.raise_for_status()

    finish_payload: dict[str, Any] = {
        "upload_phase": "finish",
        "video_id": vid_id,
        "description": caption,
        "access_token": c["access_token"],
    }
    if mode == "scheduled" and publish_at_unix:
        finish_payload["video_state"] = "SCHEDULED"
        finish_payload["scheduled_publish_time"] = int(publish_at_unix)
    else:
        finish_payload["video_state"] = "PUBLISHED"

    fin_resp = requests.post(base, data=finish_payload, timeout=30)
    fin_resp.raise_for_status()

    manifest["uploaded"] = True
    manifest["facebook_video_id"] = vid_id
    manifest["facebook_url"] = f"https://www.facebook.com/reel/{vid_id}"
    if manifest_out:
        manifest_out.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    return manifest


def _instagram_publish_now(video_path: Path, caption: str, share_to_feed: bool = True) -> str:
    """Execute 3-step resumable Instagram Graph API Reels container upload + media_publish."""
    c = _meta_creds()
    base = f"https://graph.facebook.com/{c['graph_version']}/{c['ig_user_id']}"
    init_resp = requests.post(
        f"{base}/media",
        data={
            "media_type": "REELS",
            "upload_type": "resumable",
            "caption": caption,
            "share_to_feed": "true" if share_to_feed else "false",
            "access_token": c["access_token"],
        },
        timeout=30,
    )
    init_resp.raise_for_status()
    init_data = init_resp.json()
    container_id = init_data["id"]
    upload_uri = init_data.get("uri") or f"https://rupload.facebook.com/ig-api-upload/{c['graph_version']}/{container_id}"

    file_size = Path(video_path).stat().st_size
    raw_bytes = Path(video_path).read_bytes()
    up_resp = requests.post(
        upload_uri,
        headers={
            "Authorization": f"OAuth {c['access_token']}",
            "offset": "0",
            "file_size": str(file_size),
            "Content-Type": "application/octet-stream",
        },
        data=raw_bytes,
        timeout=180,
    )
    if not up_resp.ok:
        raise RuntimeError(f"Instagram rupload HTTP {up_resp.status_code}: {up_resp.text}")

    status_url = f"https://graph.facebook.com/{c['graph_version']}/{container_id}"
    for _ in range(18):
        st = requests.get(
            status_url,
            params={"fields": "status_code", "access_token": c["access_token"]},
            timeout=20,
        )
        st.raise_for_status()
        code = st.json().get("status_code")
        if code == "FINISHED":
            break
        if code == "ERROR":
            raise RuntimeError(f"Instagram container {container_id} processing failed: {st.text}")
        time.sleep(3)

    pub_resp = requests.post(
        f"{base}/media_publish",
        data={"creation_id": container_id, "access_token": c["access_token"]},
        timeout=30,
    )
    pub_resp.raise_for_status()
    return str(pub_resp.json()["id"])


def upload_instagram_reel(
    video_path: Path,
    caption: str,
    publish_at_utc: str | None = None,
    mode: str = "scheduled",
    manifest_out: Path | None = None,
    queue_dir: Path | None = None,
    share_to_feed: bool = True,
) -> dict[str, Any]:
    """Queue for peak-time Instagram Reel publishing (scheduled) or publish live now (public)."""
    ok_creds, missing = has_meta_credentials("instagram")
    q_dir = queue_dir or (ROOT_DIR / "output" / "social_queue" / "instagram")

    manifest: dict[str, Any] = {
        "platform": "instagram",
        "mode": mode,
        "video_path": str(video_path),
        "caption": caption,
        "publish_at_utc": publish_at_utc,
        "uploaded": False,
        "queued": False,
        "instagram_media_id": None,
        "instagram_url": None,
    }

    if mode == "dry-run" or not ok_creds:
        manifest["note"] = (
            "Dry-run Instagram Reels manifest saved."
            if mode == "dry-run"
            else f"Missing Meta env vars {missing}; saved ready-to-upload Instagram manifest instead."
        )
        if manifest_out:
            manifest_out.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
        return manifest

    if mode == "scheduled" and publish_at_utc:
        q_dir.mkdir(parents=True, exist_ok=True)
        q_file = q_dir / f"{Path(video_path).stem}_ig_queue.json"
        q_payload = {
            "platform": "instagram",
            "video_path": str(video_path),
            "caption": caption,
            "publish_at_utc": publish_at_utc,
            "share_to_feed": share_to_feed,
            "manifest_out": str(manifest_out) if manifest_out else None,
            "status": "queued",
        }
        q_file.write_text(json.dumps(q_payload, indent=2, ensure_ascii=False), encoding="utf-8")
        manifest["queued"] = True
        manifest["queue_file"] = str(q_file)
        manifest["note"] = (
            f"Instagram Graph API publishes immediately; queued cleanly to publish automatically at {publish_at_utc}."
        )
        if manifest_out:
            manifest_out.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
        return manifest

    ig_media_id = _instagram_publish_now(video_path=video_path, caption=caption, share_to_feed=share_to_feed)
    manifest["uploaded"] = True
    manifest["instagram_media_id"] = ig_media_id
    manifest["instagram_url"] = f"https://www.instagram.com/reel/{ig_media_id}/"
    # Mark any matching scheduled queue job as published so background cron never double-posts it
    q_file = q_dir / f"{Path(video_path).stem}_ig_queue.json"
    if q_file.exists():
        try:
            q_job = json.loads(q_file.read_text(encoding="utf-8"))
            q_job["status"] = "published"
            q_job["instagram_media_id"] = ig_media_id
            q_job["published_at_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            q_file.write_text(json.dumps(q_job, indent=2, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass
    if manifest_out:
        manifest_out.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    return manifest


def flush_instagram_queue(now_utc: datetime | None = None, queue_dir: Path | None = None) -> dict[str, Any]:
    """Publish any queued Instagram Reels whose target IST/UTC publish window has arrived."""
    q_dir = queue_dir or (ROOT_DIR / "output" / "social_queue" / "instagram")
    if not q_dir.exists():
        return {"checked": 0, "published": []}

    ok_creds, _ = has_meta_credentials("instagram")
    now = now_utc or datetime.now(timezone.utc)
    published: list[dict[str, Any]] = []
    checked = 0

    for qf in sorted(q_dir.glob("*_ig_queue.json")):
        try:
            job = json.loads(qf.read_text(encoding="utf-8"))
        except Exception:
            continue
        if job.get("status") != "queued":
            continue
        checked += 1
        target_str = str(job.get("publish_at_utc", ""))
        try:
            target_dt = datetime.fromisoformat(target_str.replace("Z", "+00:00"))
        except Exception:
            continue
        if now >= target_dt and ok_creds:
            try:
                mid = _instagram_publish_now(
                    Path(job["video_path"]),
                    job["caption"],
                    share_to_feed=bool(job.get("share_to_feed", True)),
                )
                job["status"] = "published"
                job["instagram_media_id"] = mid
                job["published_at_utc"] = now.strftime("%Y-%m-%dT%H:%M:%SZ")
                qf.write_text(json.dumps(job, indent=2, ensure_ascii=False), encoding="utf-8")
                if job.get("manifest_out") and Path(job["manifest_out"]).exists():
                    m = json.loads(Path(job["manifest_out"]).read_text(encoding="utf-8"))
                    m.update({"uploaded": True, "queued": False, "instagram_media_id": mid})
                    Path(job["manifest_out"]).write_text(json.dumps(m, indent=2, ensure_ascii=False), encoding="utf-8")
                published.append({"queue_file": str(qf), "instagram_media_id": mid})
            except Exception as exc:
                job["last_error"] = str(exc)
                qf.write_text(json.dumps(job, indent=2, ensure_ascii=False), encoding="utf-8")

    return {"checked": checked, "published": published}


def _meta_reply_to_comment(comment_id: str, reply_text: str) -> dict[str, Any]:
    c = _meta_creds()
    url = f"https://graph.facebook.com/{c['graph_version']}/{comment_id}/replies"
    resp = requests.post(url, data={"message": reply_text.strip(), "access_token": c["access_token"]}, timeout=20)
    resp.raise_for_status()
    return {"reply_id": resp.json().get("id"), "parent_id": comment_id, "text": reply_text}


def _draft_social_reply(comment_text: str, category: str) -> str | None:
    if category == "bait":
        return None
    low = comment_text.lower()
    if category == "questions":
        if "part 2" in low or "kab" in low or "next" in low:
            return "Part 2 par kaam shuru hai — follow karlo taaki agla twist aur raat 1:18 ka raaz miss na ho!"
        return "Bahut sharp guess! Is clue ka asli twist next Reel mein khulega — tumhara option kya hai?"
    if category == "corrections":
        return "Point bilkul sahi pakda aapne — agle episode mein detail aur crisp rakhenge. Shukriya!"
    return "Shukriya itni dhyan se dekhne ke liye — kaunsa scene sabse zyada chilling laga comment mein batao!"


def monitor_meta_social(auto_reply: bool = True, max_replies: int = 5) -> dict[str, Any]:
    """Flush queued IG Reels + monitor Instagram/Facebook Reels metrics and safely reply to comments."""
    dirs = ensure_dirs(load_config())
    replied_path = dirs["analytics_dir"] / "meta_replied_comments.json"
    replied_ids: set[str] = set()
    if replied_path.exists():
        try:
            replied_ids = set(json.loads(replied_path.read_text(encoding="utf-8")))
        except Exception:
            replied_ids = set()

    flushed = flush_instagram_queue()
    c = _meta_creds()
    if not c["access_token"]:
        return {
            "status": "no_meta_creds",
            "instagram_queue_flushed": flushed,
            "comments_scanned": 0,
            "posted_replies": 0,
        }

    collected_comments: list[dict[str, str]] = []
    # 1. Fetch Instagram Reels comments
    if c["ig_user_id"]:
        try:
            mr = requests.get(
                f"https://graph.facebook.com/{c['graph_version']}/{c['ig_user_id']}/media",
                params={"fields": "id,caption,media_type", "limit": 6, "access_token": c["access_token"]},
                timeout=20,
            ).json()
            for m in mr.get("data", []):
                mid = m.get("id")
                cr = requests.get(
                    f"https://graph.facebook.com/{c['graph_version']}/{mid}/comments",
                    params={"fields": "id,text,username,timestamp", "limit": 15, "access_token": c["access_token"]},
                    timeout=20,
                ).json()
                for cm in cr.get("data", []):
                    collected_comments.append({
                        "platform": "instagram",
                        "comment_id": str(cm.get("id", "")),
                        "text": str(cm.get("text", "")),
                        "author": str(cm.get("username", "viewer")),
                    })
        except Exception:
            pass

    # 2. Fetch Facebook Page Reels comments
    if c["fb_page_id"]:
        try:
            fr = requests.get(
                f"https://graph.facebook.com/{c['graph_version']}/{c['fb_page_id']}/video_reels",
                params={"fields": "id,description", "limit": 6, "access_token": c["access_token"]},
                timeout=20,
            ).json()
            for v in fr.get("data", []):
                vid = v.get("id")
                cr = requests.get(
                    f"https://graph.facebook.com/{c['graph_version']}/{vid}/comments",
                    params={"fields": "id,message,from,created_time", "limit": 15, "access_token": c["access_token"]},
                    timeout=20,
                ).json()
                for cm in cr.get("data", []):
                    collected_comments.append({
                        "platform": "facebook",
                        "comment_id": str(cm.get("id", "")),
                        "text": str(cm.get("message", "")),
                        "author": str((cm.get("from") or {}).get("name", "viewer")),
                    })
        except Exception:
            pass

    triaged = triage_comments(collected_comments)
    posted: list[dict[str, Any]] = []
    for cat in ("questions", "corrections", "praise"):
        for cm in triaged["piles"][cat]:
            cid = str(cm.get("comment_id", ""))
            if not cid or cid in replied_ids:
                continue
            reply = _draft_social_reply(str(cm.get("text", "")), cat)
            if not reply:
                continue
            if auto_reply and len(posted) < max_replies:
                try:
                    _meta_reply_to_comment(cid, reply)
                    replied_ids.add(cid)
                    posted.append({"platform": cm.get("platform"), "comment_id": cid, "reply": reply})
                except Exception:
                    pass

    replied_path.write_text(json.dumps(sorted(replied_ids), indent=2), encoding="utf-8")
    return {
        "status": "ok",
        "instagram_queue_flushed": flushed,
        "comments_scanned": len(collected_comments),
        "comment_counts": triaged["counts"],
        "posted_replies": len(posted),
        "replies": posted,
    }
