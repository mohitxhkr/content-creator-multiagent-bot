"""YouTube Data API v3 integration: OAuth2, auto-schedule upload, thumbnails, comments, and stats."""
import json
import os
from pathlib import Path
from typing import Any

from .config import ROOT_DIR, load_config

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.force-ssl",
    "https://www.googleapis.com/auth/youtube.readonly",
]


def has_oauth_credentials() -> tuple[bool, Path, Path]:
    cfg = load_config()
    sec_rel = os.getenv("YOUTUBE_CLIENT_SECRETS", "credentials/client_secret.json")
    tok_rel = os.getenv("YOUTUBE_TOKEN_FILE", "credentials/youtube_token.json")
    sec_path = (ROOT_DIR / sec_rel) if not Path(sec_rel).is_absolute() else Path(sec_rel)
    tok_path = (ROOT_DIR / tok_rel) if not Path(tok_rel).is_absolute() else Path(tok_rel)
    return sec_path.exists(), sec_path, tok_path


def get_youtube_service():
    """Authenticate and return a YouTube Data API v3 resource."""
    # pyrefly: ignore[missing-import]
    from google.auth.transport.requests import Request
    # pyrefly: ignore[missing-import]
    from google.oauth2.credentials import Credentials
    # pyrefly: ignore[missing-import]
    from google_auth_oauthlib.flow import InstalledAppFlow
    # pyrefly: ignore[missing-import]
    from googleapiclient.discovery import build

    ok, sec_path, tok_path = has_oauth_credentials()
    if not ok:
        raise FileNotFoundError(
            f"YouTube OAuth client secrets not found at {sec_path}. "
            "Download OAuth Desktop Client JSON from Google Cloud Console and save it there."
        )

    creds = None
    if tok_path.exists():
        creds = Credentials.from_authorized_user_file(str(tok_path), SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(str(sec_path), SCOPES)
            creds = flow.run_local_server(port=0)
        tok_path.parent.mkdir(parents=True, exist_ok=True)
        tok_path.write_text(creds.to_json(), encoding="utf-8")

    return build("youtube", "v3", credentials=creds)


def upload_video_package(
    video_path: Path,
    title: str,
    description: str,
    tags: list[str],
    thumbnail_path: Path | None = None,
    publish_at_utc: str | None = None,
    mode: str = "scheduled",
    manifest_out: Path | None = None,
) -> dict[str, Any]:
    """Upload or dry-run schedule a video + thumbnail via YouTube Data API v3."""
    cfg = load_config()
    pub_cfg = cfg.get("publishing", {})
    if mode == "scheduled" and not publish_at_utc:
        raise ValueError("Scheduled YouTube upload requires a publish_at_utc timestamp.")
    tags_clean = [t.strip() for t in tags if t.strip()][:15]

    status_block: dict[str, Any] = {
        "selfDeclaredMadeForKids": bool(pub_cfg.get("made_for_kids", False)),
    }
    if mode == "public":
        status_block["privacyStatus"] = "public"
    else:
        status_block["privacyStatus"] = "private"
        if publish_at_utc:
            status_block["publishAt"] = publish_at_utc

    manifest = {
        "mode": mode,
        "video_path": str(video_path),
        "thumbnail_path": str(thumbnail_path) if thumbnail_path else None,
        "snippet": {
            "title": title[:100],
            "description": description,
            "tags": tags_clean,
            "categoryId": str(pub_cfg.get("category_id", "24")),
            "defaultLanguage": cfg["channel"].get("language", "hi-IN"),
        },
        "status": status_block,
        "uploaded": False,
        "youtube_video_id": None,
        "youtube_url": None,
    }

    ok_creds, sec_path, _ = has_oauth_credentials()
    if mode == "dry-run" or not ok_creds:
        manifest["note"] = (
            "Dry-run manifest saved."
            if mode == "dry-run"
            else f"OAuth credentials missing at {sec_path}; saved ready-to-upload manifest instead."
        )
        if manifest_out:
            manifest_out.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
        return manifest

    # pyrefly: ignore[missing-import]
    from googleapiclient.http import MediaFileUpload

    yt = get_youtube_service()
    body = {"snippet": manifest["snippet"], "status": manifest["status"]}
    media = MediaFileUpload(str(video_path), mimetype="video/mp4", chunksize=8 * 1024 * 1024, resumable=True)
    req = yt.videos().insert(part="snippet,status", body=body, media_body=media)
    resp = None
    while resp is None:
        _, resp = req.next_chunk()

    vid_id = resp["id"]
    thumb_uploaded = False
    thumb_note = None
    if thumbnail_path and thumbnail_path.exists():
        try:
            yt.thumbnails().set(
                videoId=vid_id,
                media_body=MediaFileUpload(str(thumbnail_path), mimetype="image/png"),
            ).execute()
            thumb_uploaded = True
        except Exception as exc:
            thumb_note = f"Video uploaded, but YouTube blocked custom thumbnail upload ({exc}). Enable Intermediate Features in Studio or upload thumbnail.png manually."

    manifest["uploaded"] = True
    manifest["youtube_video_id"] = vid_id
    manifest["youtube_url"] = f"https://www.youtube.com/watch?v={vid_id}"
    manifest["thumbnail_uploaded"] = thumb_uploaded
    # Auto-add future non-zombie uploads to the Indian Horror Mystery binge playlist
    if "zombie" not in str(manifest.get("snippet", {}).get("title") or "").lower():
        try:
            yt.playlistItems().insert(
                part="snippet",
                body={
                    "snippet": {
                        "playlistId": "PLEIir8vmMs8k",
                        "resourceId": {"kind": "youtube#video", "videoId": vid_id},
                    }
                },
            ).execute()
        except Exception:
            pass
    if thumb_note:
        manifest["thumbnail_note"] = thumb_note
    if manifest_out:
        manifest_out.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    return manifest


def _parse_iso_duration_sec(iso_str: str | None) -> int:
    if not iso_str:
        return 0
    import re as _re
    m = _re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", str(iso_str))
    if not m:
        return 0
    return int(m.group(1) or 0) * 3600 + int(m.group(2) or 0) * 60 + int(m.group(3) or 0)


def fetch_recent_channel_videos(max_results: int = 12) -> list[dict[str, Any]]:
    """Fetch recent uploads and stats for the authenticated channel."""
    yt = get_youtube_service()
    ch_resp = yt.channels().list(part="contentDetails", mine=True).execute()
    items = ch_resp.get("items", [])
    if not items:
        return []
    uploads_pl = items[0]["contentDetails"]["relatedPlaylists"]["uploads"]
    pl_resp = yt.playlistItems().list(part="contentDetails", playlistId=uploads_pl, maxResults=max_results).execute()
    vid_ids = [i["contentDetails"]["videoId"] for i in pl_resp.get("items", [])]
    if not vid_ids:
        return []
    vids_resp = yt.videos().list(part="snippet,statistics,contentDetails", id=",".join(vid_ids)).execute()
    out = []
    for v in vids_resp.get("items", []):
        st = v.get("statistics", {})
        dur_sec = _parse_iso_duration_sec((v.get("contentDetails") or {}).get("duration"))
        out.append({
            "id": v["id"],
            "title": v["snippet"]["title"],
            "published_at": v["snippet"]["publishedAt"],
            "duration_sec": dur_sec,
            "format": "short" if 0 < dur_sec <= 180 else "long",
            "views": int(st.get("viewCount", 0)),
            "likes": int(st.get("likeCount", 0)),
            "comments": int(st.get("commentCount", 0)),
        })
    return out


def fetch_channel_comment_threads(video_ids: list[str], max_per_video: int = 20) -> list[dict[str, Any]]:
    """Fetch recent comment threads across channel videos and detect whether the channel owner already replied."""
    if not video_ids:
        return []
    yt = get_youtube_service()
    ch_resp = yt.channels().list(part="id", mine=True).execute()
    own_channel_id = (ch_resp.get("items") or [{}])[0].get("id", "")

    threads: list[dict[str, Any]] = []
    for vid_id in video_ids:
        try:
            resp = yt.commentThreads().list(
                part="snippet,replies",
                videoId=vid_id,
                maxResults=max_per_video,
                order="time",
                textFormat="plainText",
            ).execute()
        except Exception:
            continue

        for item in resp.get("items", []):
            top = (item.get("snippet") or {}).get("topLevelComment", {})
            snip = top.get("snippet") or {}
            top_author_cid = (snip.get("authorChannelId") or {}).get("value", "")
            replies_list = (item.get("replies") or {}).get("comments", [])
            already_replied = (top_author_cid == own_channel_id) or any(
                ((r.get("snippet") or {}).get("authorChannelId") or {}).get("value", "") == own_channel_id
                for r in replies_list
            )
            threads.append({
                "comment_id": top.get("id", ""),
                "video_id": vid_id,
                "author": snip.get("authorDisplayName", "Viewer"),
                "is_viewer": bool(own_channel_id and top_author_cid and top_author_cid != own_channel_id),
                "text": snip.get("textDisplay", ""),
                "published_at": snip.get("publishedAt", ""),
                "like_count": int(snip.get("likeCount", 0)),
                "already_replied": already_replied,
            })
    return threads


def post_first_comment(video_id: str, text: str) -> dict[str, Any]:
    """Post an engagement debate question as a top-level comment on our newly uploaded video."""
    vid = str(video_id or "").strip()
    body_text = str(text or "").strip()
    if not vid or not body_text:
        return {"posted": False, "reason": "missing_video_id_or_text"}
    creds_ok = has_oauth_credentials()
    if not (creds_ok[0] if isinstance(creds_ok, tuple) else bool(creds_ok)):
        return {"posted": False, "reason": "oauth_credentials_missing"}

    yt = get_youtube_service()
    resp = yt.commentThreads().insert(
        part="snippet",
        body={
            "snippet": {
                "videoId": vid,
                "topLevelComment": {
                    "snippet": {
                        "textOriginal": body_text[:500],
                    }
                },
            }
        },
    ).execute()
    top_id = (
        ((resp.get("snippet") or {}).get("topLevelComment") or {}).get("id")
        or resp.get("id")
    )
    return {
        "posted": True,
        "video_id": vid,
        "comment_id": top_id,
        "text": body_text[:500],
    }


def reply_to_comment(parent_id: str, text: str) -> dict[str, Any]:
    """Post a concise reply under an existing YouTube top-level comment."""
    yt = get_youtube_service()
    resp = yt.comments().insert(
        part="snippet",
        body={
            "snippet": {
                "parentId": parent_id,
                "textOriginal": text.strip(),
            }
        },
    ).execute()
    return {
        "reply_id": resp.get("id"),
        "parent_id": parent_id,
        "text": (resp.get("snippet") or {}).get("textOriginal", text),
    }


def triage_comments(comments: list[dict[str, str]]) -> dict[str, Any]:
    """Sort comments into the 4 /yt-comment piles (Questions, Corrections, Praise, Bait) + pin candidate."""
    piles: dict[str, list[dict[str, str]]] = {
        "questions": [],
        "corrections": [],
        "praise": [],
        "bait": [],
    }
    bait_kw = ("fake", "bakwas", "trash", "bot", "clickbait", "chutiya", "scam", "cringe")
    corr_kw = ("actually", "galat", "wrong", "correction", "mistake", "should be", "nahi hota")

    for c in comments:
        txt = (c.get("text") or "").strip()
        tl = txt.lower()
        if any(b in tl for b in bait_kw):
            piles["bait"].append(c)
        elif "?" in txt or any(q in tl for q in ("part 2", "kab", "kyun", "kaise", "option a", "option b", "kaun", "which", "how", "why")):
            piles["questions"].append(c)
        elif any(k in tl for k in corr_kw):
            piles["corrections"].append(c)
        else:
            piles["praise"].append(c)

    pin_candidate = piles["questions"][0] if piles["questions"] else (piles["praise"][0] if piles["praise"] else None)
    return {
        "counts": {k: len(v) for k, v in piles.items()},
        "piles": piles,
        "pin_candidate": pin_candidate,
    }


def _format_channel_keywords(terms: list[str]) -> str:
    """Format keywords for YouTube brandingSettings (quote multi-word phrases)."""
    formatted: list[str] = []
    seen: set[str] = set()
    for raw in terms:
        clean = str(raw or "").strip().replace('"', "")
        if not clean:
            continue
        key = clean.lower()
        if key in seen:
            continue
        seen.add(key)
        formatted.append(f'"{clean}"' if (" " in clean or "-" in clean) else clean)
    return " ".join(formatted)[:490]


def optimize_channel_search_seo(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """Ensure YouTube channel brandingSettings optimize search ranking for @latenight_scares & Hindi horror terms."""
    from .config import load_config

    conf = cfg or load_config()
    ch_cfg = conf.get("channel", {})
    ch_name = str(ch_cfg.get("name", "LateNight Scares"))
    handle = str(ch_cfg.get("handle", "@latenight_scares"))
    country = str(ch_cfg.get("country", "IN"))
    keywords_list = list(
        ch_cfg.get("keywords")
        or [
            ch_name,
            "Late Night Scares",
            "LateNightScares",
            f"{ch_name} - Animated Horror",
            handle,
            "late night scares hindi",
            "hindi horror story 2d animation",
            "gaon ki chudail story",
            "rahasyami kuan kahani",
            "dadi nani bhoot ki kahani",
            "kala jadu horror story",
            "pahaadon ka bhoot",
            "haunted forest night job rules",
            "zombie apocalypse outbreak hindi",
        ]
    )
    kw_str = _format_channel_keywords(keywords_list)

    if not has_oauth_credentials():
        return {"updated": False, "reason": "OAuth credentials missing", "keywords": kw_str}

    yt = get_youtube_service()
    resp = yt.channels().list(part="snippet,brandingSettings", mine=True).execute()
    items = resp.get("items") or []
    if not items:
        return {"updated": False, "reason": "No authenticated channel found"}

    ch = items[0]
    cid = ch["id"]
    branding = dict(ch.get("brandingSettings") or {})
    ch_brand = dict(branding.get("channel") or {})
    existing_desc = str(ch_brand.get("description") or (ch.get("snippet") or {}).get("description") or "").strip()

    import re as _re
    base_desc = _re.split(r"\n+Search & Official Channel:", existing_desc)[0].strip()
    seo_footer = (
        f"Search & Official Channel: {ch_name} / Late Night Scares ({handle}) — Original 2D Animated Hindi Horror, "
        "Village Folklore (Chudail, Rahasyami Kuan, Kala Jadu, Dadi-Nani Kahani), Night Shift Rules & Zombie Survival Series.\n"
        "Daily new Shorts & Episodes at 8:30 PM IST."
    )
    if base_desc:
        new_desc = f"{base_desc}\n\n{seo_footer}"[:1000]
    else:
        new_desc = (
            f"Welcome to {ch_name} / Late Night Scares ({handle})! Har raat 8:30 PM IST asli Indian village folklore, "
            "Dadi-Nani ki rahasyami kahaniyan, Haunted Night Job Rules aur Zombie Outbreak 2D animated horror stories.\n\n"
            f"{seo_footer}"
        )[:1000]

    ch_brand["keywords"] = kw_str
    ch_brand["country"] = country
    ch_brand["defaultLanguage"] = str(ch_cfg.get("language", "hi")).split("-")[0]
    ch_brand["description"] = new_desc
    branding["channel"] = ch_brand

    upd = yt.channels().update(
        part="brandingSettings",
        body={"id": cid, "brandingSettings": branding},
    ).execute()
    upd_ch = (upd.get("brandingSettings") or {}).get("channel") or {}
    return {
        "updated": True,
        "channel_id": cid,
        "handle": handle,
        "country": upd_ch.get("country", country),
        "keywords": upd_ch.get("keywords", kw_str),
        "description_len": len(str(upd_ch.get("description", new_desc))),
    }


def backfill_channel_brand_seo(max_videos: int = 20) -> dict[str, Any]:
    """Ensure existing channel videos & branded playlists include LateNight Scares / Late Night Scares search signals."""
    creds_ok = has_oauth_credentials()
    if not (creds_ok[0] if isinstance(creds_ok, tuple) else bool(creds_ok)):
        return {"updated_videos": 0, "playlists": []}

    yt = get_youtube_service()
    ch_resp = yt.channels().list(part="contentDetails,snippet", mine=True).execute()
    items = ch_resp.get("items") or []
    if not items:
        return {"updated_videos": 0, "playlists": []}
    ch = items[0]
    cid = ch["id"]
    upl = ch["contentDetails"]["relatedPlaylists"]["uploads"]

    pl_resp = yt.playlistItems().list(part="contentDetails", playlistId=upl, maxResults=max_videos).execute()
    vid_ids = [i["contentDetails"]["videoId"] for i in pl_resp.get("items", [])]
    updated_videos = 0
    brand_tags = ["LateNight Scares", "Late Night Scares", "LateNightScares", "@latenight_scares"]

    if vid_ids:
        vids = yt.videos().list(part="snippet", id=",".join(vid_ids)).execute()
        for v in vids.get("items", []):
            sn = dict(v.get("snippet") or {})
            tags = list(sn.get("tags") or [])
            desc = str(sn.get("description") or "")
            changed = False

            low_tags = {t.lower() for t in tags}
            missing_bt = [bt for bt in brand_tags if bt.lower() not in low_tags]
            if missing_bt:
                merged = list(dict.fromkeys(brand_tags + tags))
                sn["tags"] = merged[:15]
                changed = True

            if "late night scares" not in desc.lower() or "@latenight_scares" not in desc.lower():
                brand_line = "\n\nWatch more on LateNight Scares / Late Night Scares (@latenight_scares) — Daily 8:30 PM IST #LateNightScares"
                sn["description"] = (desc.rstrip() + brand_line)[:4950]
                changed = True

            if changed:
                yt.videos().update(part="snippet", body={"id": v["id"], "snippet": sn}).execute()
                updated_videos += 1

    # Ensure 2 keyword-indexed branded playlists exist containing recent uploads
    existing_pls = yt.playlists().list(part="snippet", channelId=cid, maxResults=25).execute().get("items", [])
    by_title = {p["snippet"]["title"].lower(): p["id"] for p in existing_pls}
    target_pls = [
        (
            "LateNight Scares - Hindi Animated Horror Shorts",
            "Official LateNight Scares (Late Night Scares @latenight_scares) 2D animated Hindi horror stories, daily 8:30 PM IST.",
            vid_ids[:12],
        ),
        (
            "Late Night Scares - Indian Folklore & Haunted Night Rules",
            "Binge-watch Late Night Scares (@latenight_scares): gaon ki chudail, night job rules, and survival horror mysteries.",
            vid_ids[:8],
        ),
    ]
    created_or_verified: list[dict[str, Any]] = []
    for pl_title, pl_desc, vids_for_pl in target_pls:
        pid = by_title.get(pl_title.lower())
        if not pid:
            pl_new = yt.playlists().insert(
                part="snippet,status",
                body={
                    "snippet": {"title": pl_title, "description": pl_desc, "defaultLanguage": "hi"},
                    "status": {"privacyStatus": "public"},
                },
            ).execute()
            pid = pl_new["id"]
            for vid in vids_for_pl:
                try:
                    yt.playlistItems().insert(
                        part="snippet",
                        body={"snippet": {"playlistId": pid, "resourceId": {"kind": "youtube#video", "videoId": vid}}},
                    ).execute()
                except Exception:
                    pass
        created_or_verified.append({"title": pl_title, "id": pid})

    return {"updated_videos": updated_videos, "total_checked": len(vid_ids), "playlists": created_or_verified}
