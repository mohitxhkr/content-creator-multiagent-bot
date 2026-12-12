"""Official Meta Graph API integration for Instagram Reels & Facebook Page Reels publishing, queue scheduling, and comments."""
from datetime import datetime, timezone
import hashlib
import hmac
import json
import os
from pathlib import Path
import shutil
import subprocess
import time
from typing import Any
from urllib.parse import quote, urlparse
import uuid

# pyrefly: ignore[missing-import]
import cv2
# pyrefly: ignore[missing-import]
import requests

from .config import ROOT_DIR, ensure_dirs, get_ffmpeg_exe, load_config
from .youtube_api import triage_comments


_RESOLVED_FB_PAGE_ID: str | None = None


def _resolve_fb_page_id(access_token: str, graph_version: str) -> str:
    """Resolve Facebook Page ID automatically from a Page Access Token (/me) or User Token (/me/accounts) if env unset."""
    global _RESOLVED_FB_PAGE_ID
    if _RESOLVED_FB_PAGE_ID:
        return _RESOLVED_FB_PAGE_ID
    if not access_token:
        return ""
    try:
        r = requests.get(
            f"https://graph.facebook.com/{graph_version}/me",
            params={"fields": "id,category", "access_token": access_token},
            timeout=10,
        )
        if r.ok:
            data = r.json() if isinstance(r.json(), dict) else {}
            if data.get("category") and data.get("id"):
                _RESOLVED_FB_PAGE_ID = str(data["id"])
                return _RESOLVED_FB_PAGE_ID
        acc = requests.get(
            f"https://graph.facebook.com/{graph_version}/me/accounts",
            params={"fields": "id", "limit": "1", "access_token": access_token},
            timeout=10,
        )
        if acc.ok:
            rows = (acc.json() or {}).get("data") or []
            if rows and rows[0].get("id"):
                _RESOLVED_FB_PAGE_ID = str(rows[0]["id"])
                return _RESOLVED_FB_PAGE_ID
        if r.ok and (r.json() or {}).get("id"):
            _RESOLVED_FB_PAGE_ID = str(r.json()["id"])
            return _RESOLVED_FB_PAGE_ID
    except Exception:
        pass
    return ""


def _meta_creds() -> dict[str, str]:
    tok = os.getenv("META_ACCESS_TOKEN", "").strip()
    gv = os.getenv("META_GRAPH_VERSION", "v22.0").strip() or "v22.0"
    fb_id = os.getenv("META_FB_PAGE_ID", "").strip()
    if not fb_id and len(tok) > 25:
        fb_id = _resolve_fb_page_id(tok, gv)
    return {
        "access_token": tok,
        "ig_user_id": os.getenv("META_IG_USER_ID", "").strip(),
        "fb_page_id": fb_id,
        "graph_version": gv,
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


def has_ig_video_hosting() -> bool:
    """Return True when a public HTTPS host (Cloudinary, Cloudflare R2/S3, or base URL) is configured for full 1080p video_url Reels."""
    if os.getenv("IG_PUBLIC_VIDEO_BASE_URL", "").strip():
        return True
    if os.getenv("CLOUDINARY_URL", "").strip() or (
        os.getenv("CLOUDINARY_CLOUD_NAME", "").strip() and os.getenv("CLOUDINARY_UPLOAD_PRESET", "").strip()
    ):
        return True
    if all(
        os.getenv(k, "").strip()
        for k in ("R2_ENDPOINT_URL", "R2_BUCKET", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_PUBLIC_BASE_URL")
    ):
        return True
    return False


def _upload_cloudinary_video(video_path: Path) -> str:
    """Upload full-HD MP4 to Cloudinary (unsigned preset or signed CLOUDINARY_URL) and return public HTTPS URL."""
    c_url = os.getenv("CLOUDINARY_URL", "").strip()
    cloud = os.getenv("CLOUDINARY_CLOUD_NAME", "").strip()
    preset = os.getenv("CLOUDINARY_UPLOAD_PRESET", "").strip()
    api_key = os.getenv("CLOUDINARY_API_KEY", "").strip()
    api_secret = os.getenv("CLOUDINARY_API_SECRET", "").strip()

    if c_url:
        parsed = urlparse(c_url)
        cloud = parsed.hostname or cloud
        api_key = parsed.username or api_key
        api_secret = parsed.password or api_secret

    if not cloud:
        raise RuntimeError("Missing Cloudinary cloud name in CLOUDINARY_URL or CLOUDINARY_CLOUD_NAME.")

    endpoint = f"https://api.cloudinary.com/v1_1/{cloud}/video/upload"
    public_id = f"reels/{Path(video_path).stem}_{int(time.time())}"
    file_size = Path(video_path).stat().st_size
    chunk_size = 5 * 1024 * 1024
    upload_id = str(uuid.uuid4())

    def _signed_fields() -> dict[str, Any]:
        fields: dict[str, Any] = {"public_id": public_id}
        if preset and not (api_key and api_secret):
            fields["upload_preset"] = preset
        elif api_key and api_secret:
            ts = int(time.time())
            to_sign = "&".join(f"{k}={fields[k]}" for k in sorted(fields)) + f"&timestamp={ts}" + api_secret
            fields["timestamp"] = str(ts)
            fields["api_key"] = api_key
            fields["signature"] = hashlib.sha1(to_sign.encode("utf-8")).hexdigest()
        else:
            raise RuntimeError("Set CLOUDINARY_URL (signed) or CLOUDINARY_CLOUD_NAME + CLOUDINARY_UPLOAD_PRESET.")
        return fields

    if file_size <= chunk_size:
        with open(video_path, "rb") as fh:
            resp = requests.post(endpoint, data=_signed_fields(), files={"file": (Path(video_path).name, fh, "video/mp4")}, timeout=180)
        resp.raise_for_status()
        sec_url = resp.json().get("secure_url")
    else:
        sec_url = None
        with open(video_path, "rb") as fh:
            while True:
                start_byte = fh.tell()
                chunk = fh.read(chunk_size)
                if not chunk:
                    break
                end_byte = start_byte + len(chunk) - 1
                resp = requests.post(
                    endpoint,
                    headers={
                        "X-Unique-Upload-Id": upload_id,
                        "Content-Range": f"bytes {start_byte}-{end_byte}/{file_size}",
                    },
                    data=_signed_fields(),
                    files={"file": (Path(video_path).name, chunk, "application/octet-stream")},
                    timeout=180,
                )
                resp.raise_for_status()
                payload = resp.json()
                if payload.get("secure_url"):
                    sec_url = payload.get("secure_url")
    if not sec_url:
        raise RuntimeError("Cloudinary upload completed without returning secure_url.")
    return str(sec_url)


def _upload_r2_video(video_path: Path) -> str:
    """Upload full-HD MP4 directly to Cloudflare R2 / S3-compatible bucket via AWS SigV4 PUT (zero extra deps)."""
    endpoint = os.getenv("R2_ENDPOINT_URL", "").strip().rstrip("/")
    bucket = os.getenv("R2_BUCKET", "").strip()
    access_key = os.getenv("R2_ACCESS_KEY_ID", "").strip()
    secret_key = os.getenv("R2_SECRET_ACCESS_KEY", "").strip()
    public_base = os.getenv("R2_PUBLIC_BASE_URL", "").strip().rstrip("/")
    region = os.getenv("R2_REGION", "auto").strip() or "auto"

    obj_key = f"reels/{int(time.time())}_{Path(video_path).name}"
    raw = Path(video_path).read_bytes()
    payload_hash = hashlib.sha256(raw).hexdigest()

    now = datetime.now(timezone.utc)
    amz_date = now.strftime("%Y%m%dT%H%M%SZ")
    date_stamp = now.strftime("%Y%m%d")
    parsed_ep = urlparse(endpoint)
    host = parsed_ep.netloc
    base_prefix = parsed_ep.path.rstrip("/")
    canonical_uri = quote(f"{base_prefix}/{bucket}/{obj_key}", safe="/-_.~")
    canonical_headers = f"host:{host}\nx-amz-content-sha256:{payload_hash}\nx-amz-date:{amz_date}\n"
    signed_headers = "host;x-amz-content-sha256;x-amz-date"
    canonical_req = f"PUT\n{canonical_uri}\n\n{canonical_headers}\n{signed_headers}\n{payload_hash}"

    scope = f"{date_stamp}/{region}/s3/aws4_request"
    str_to_sign = f"AWS4-HMAC-SHA256\n{amz_date}\n{scope}\n{hashlib.sha256(canonical_req.encode()).hexdigest()}"

    def _hmac(key: bytes, msg: str) -> bytes:
        return hmac.new(key, msg.encode("utf-8"), hashlib.sha256).digest()

    k_signing = _hmac(_hmac(_hmac(_hmac(f"AWS4{secret_key}".encode("utf-8"), date_stamp), region), "s3"), "aws4_request")
    sig = hmac.new(k_signing, str_to_sign.encode("utf-8"), hashlib.sha256).hexdigest()
    auth = f"AWS4-HMAC-SHA256 Credential={access_key}/{scope}, SignedHeaders={signed_headers}, Signature={sig}"

    put_url = f"{endpoint}/{bucket}/{quote(obj_key, safe='/')}"
    resp = requests.put(
        put_url,
        data=raw,
        headers={
            "Authorization": auth,
            "Content-Type": "video/mp4",
            "x-amz-content-sha256": payload_hash,
            "x-amz-date": amz_date,
        },
        timeout=300,
    )
    resp.raise_for_status()
    return f"{public_base}/{quote(obj_key, safe='/')}"


def _resolve_instagram_video_url(video_path: Path, explicit_video_url: str | None = None) -> str | None:
    """Resolve a public HTTPS video_url for Meta's async full-1080p container pull, or None for rupload fallback."""
    if explicit_video_url and explicit_video_url.strip().startswith(("http://", "https://")):
        return explicit_video_url.strip()

    base_url = os.getenv("IG_PUBLIC_VIDEO_BASE_URL", "").strip().rstrip("/")
    if base_url:
        root = Path(os.getenv("IG_PUBLIC_VIDEO_ROOT", str(ROOT_DIR / "output"))).resolve()
        resolved = Path(video_path).resolve()
        try:
            rel = resolved.relative_to(root).as_posix()
        except ValueError:
            rel = resolved.name
        return f"{base_url}/{quote(rel, safe='/')}"

    if os.getenv("CLOUDINARY_URL", "").strip() or (
        os.getenv("CLOUDINARY_CLOUD_NAME", "").strip() and os.getenv("CLOUDINARY_UPLOAD_PRESET", "").strip()
    ):
        return _upload_cloudinary_video(Path(video_path))

    if all(
        os.getenv(k, "").strip()
        for k in ("R2_ENDPOINT_URL", "R2_BUCKET", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_PUBLIC_BASE_URL")
    ):
        return _upload_r2_video(Path(video_path))

    return None


def prepare_reel_mp4(
    src_mp4: Path,
    out_mp4: Path,
    max_duration_sec: float = 89.0,
    full_hd: bool = False,
) -> dict[str, Any]:
    """Produce a clean watermark-free H.264/AAC MP4 (full 1080x1920 when video_url host is set, or compact for rupload)."""
    src_mp4 = Path(src_mp4)
    out_mp4 = Path(out_mp4)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)

    dur = _probe_duration_sec(src_mp4)
    ffmpeg = get_ffmpeg_exe()

    factor = min(1.38, max(1.02, round(dur / max(15.0, max_duration_sec - 1.5), 3))) if dur > max_duration_sec else 1.0
    if full_hd:
        target_res = "scale=1080:1920:flags=lanczos"
        target_fps = "fps=24"
        crf = "22"
        maxrate = "1200k"
        bufsize = "2400k"
        audio_br = "96k"
        gop = "48"
    else:
        compact_for_duration = (dur / factor) > 55.0
        target_res = "scale=540:960:flags=lanczos" if compact_for_duration else "scale=720:1280:flags=lanczos"
        target_fps = "fps=20" if compact_for_duration else "fps=24"
        crf = "29" if compact_for_duration else "28"
        maxrate = "90k" if compact_for_duration else "200k"
        bufsize = "180k" if compact_for_duration else "400k"
        audio_br = "48k" if compact_for_duration else "64k"
        gop = "40" if compact_for_duration else "48"
    vf_parts = [f"setpts=PTS/{factor:.4f}"] if factor > 1.0 else []
    vf_parts.extend([target_fps, target_res])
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
        crf,
        "-maxrate",
        maxrate,
        "-bufsize",
        bufsize,
        "-g",
        gop,
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        audio_br,
        "-ar",
        "48000",
        "-ac",
        "2",
        "-shortest",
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
    if mode == "scheduled" and not publish_at_unix:
        raise ValueError("Scheduled Facebook Reel requires a publish_at_unix timestamp.")
    ok_creds, missing = (False, []) if mode == "dry-run" else has_meta_credentials("facebook")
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

    c = _meta_creds()
    base = f"https://graph.facebook.com/{c['graph_version']}/{c['fb_page_id']}/video_reels"
    start_resp = requests.post(
        base,
        data={"upload_phase": "start", "access_token": c["access_token"]},
        timeout=30,
    )
    if not start_resp.ok:
        raise RuntimeError(f"Facebook video_reels start HTTP {start_resp.status_code}: {start_resp.text}")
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
    if not up_resp.ok:
        raise RuntimeError(f"Facebook rupload HTTP {up_resp.status_code}: {up_resp.text}")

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
    if not fin_resp.ok and finish_payload.get("video_state") == "SCHEDULED":
        raise RuntimeError(
            f"Facebook rejected scheduled publishing (HTTP {fin_resp.status_code}); "
            f"the Reel was not published immediately: {fin_resp.text[:250]}"
        )
    if not fin_resp.ok:
        raise RuntimeError(f"Facebook finish HTTP {fin_resp.status_code}: {fin_resp.text}")
    fin_data = fin_resp.json() if fin_resp.text else {}
    if isinstance(fin_data, dict) and (fin_data.get("error") or fin_data.get("success") is False):
        raise RuntimeError(f"Facebook finish rejected: {fin_data}")

    manifest["uploaded"] = True
    manifest["facebook_video_id"] = vid_id
    manifest["facebook_url"] = f"https://www.facebook.com/reel/{vid_id}"
    if manifest_out:
        manifest_out.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    return manifest


def _instagram_publish_now(
    video_path: Path,
    caption: str,
    share_to_feed: bool = True,
    video_url: str | None = None,
) -> tuple[str, str]:
    """Execute 3-step Instagram Reels publish (prefer async full-1080p video_url pull when hosted, else rupload)."""
    c = _meta_creds()
    base = f"https://graph.facebook.com/{c['graph_version']}/{c['ig_user_id']}"
    resolved_url = _resolve_instagram_video_url(Path(video_path), explicit_video_url=video_url)

    if resolved_url:
        init_resp = requests.post(
            f"{base}/media",
            data={
                "media_type": "REELS",
                "video_url": resolved_url,
                "caption": caption,
                "share_to_feed": "true" if share_to_feed else "false",
                "access_token": c["access_token"],
            },
            timeout=30,
        )
        init_resp.raise_for_status()
        container_id = init_resp.json()["id"]
        transport = "video_url"
    else:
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
        transport = "resumable"

    status_url = f"https://graph.facebook.com/{c['graph_version']}/{container_id}"
    polls = 40 if resolved_url else 18
    for _ in range(polls):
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
    return str(pub_resp.json()["id"]), transport


def upload_instagram_reel(
    video_path: Path,
    caption: str,
    publish_at_utc: str | None = None,
    mode: str = "scheduled",
    manifest_out: Path | None = None,
    queue_dir: Path | None = None,
    share_to_feed: bool = True,
    video_url: str | None = None,
) -> dict[str, Any]:
    """Queue for peak-time Instagram Reel publishing (scheduled) or publish live now (public)."""
    if mode == "scheduled" and not publish_at_utc:
        raise ValueError("Scheduled Instagram Reel requires a publish_at_utc timestamp.")
    ok_creds, missing = (False, []) if mode == "dry-run" else has_meta_credentials("instagram")
    q_dir = queue_dir or (ROOT_DIR / "output" / "social_queue" / "instagram")

    manifest: dict[str, Any] = {
        "platform": "instagram",
        "mode": mode,
        "video_path": str(video_path),
        "video_url": video_url,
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
            "video_url": video_url,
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

    ig_media_id, transport = _instagram_publish_now(
        video_path=video_path,
        caption=caption,
        share_to_feed=share_to_feed,
        video_url=video_url,
    )
    manifest["uploaded"] = True
    manifest["transport"] = transport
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
                mid, _ = _instagram_publish_now(
                    Path(job["video_path"]),
                    job["caption"],
                    share_to_feed=bool(job.get("share_to_feed", True)),
                    video_url=job.get("video_url"),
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
    ig_reels: list[dict[str, Any]] = []
    # 1. Fetch Instagram Reels metrics + comments
    if c["ig_user_id"]:
        try:
            mr = requests.get(
                f"https://graph.facebook.com/{c['graph_version']}/{c['ig_user_id']}/media",
                params={"fields": "id,caption,media_type,like_count,comments_count,timestamp", "limit": 8, "access_token": c["access_token"]},
                timeout=20,
            ).json()
            for m in mr.get("data", []):
                mid = m.get("id")
                plays = 0
                try:
                    ins = requests.get(
                        f"https://graph.facebook.com/{c['graph_version']}/{mid}/insights",
                        params={"metric": "plays,reach", "access_token": c["access_token"]},
                        timeout=15,
                    ).json()
                    for row in ins.get("data", []):
                        if row.get("name") in ("plays", "views"):
                            vals = row.get("values") or []
                            if vals:
                                plays = int(vals[0].get("value", 0))
                except Exception:
                    plays = 0
                ig_reels.append({
                    "id": str(mid or ""),
                    "caption": str(m.get("caption", "")).splitlines()[0][:110],
                    "plays": plays,
                    "likes": int(m.get("like_count", 0) or 0),
                    "comments": int(m.get("comments_count", 0) or 0),
                    "timestamp": m.get("timestamp", ""),
                })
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
    ig_reels.sort(key=lambda r: (-r["plays"], -(r["likes"] + r["comments"] * 3)))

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
        "top_ig_reels": ig_reels[:5],
        "top_ig_questions": [q.get("text", "") for q in triaged["piles"]["questions"][:5]],
    }
