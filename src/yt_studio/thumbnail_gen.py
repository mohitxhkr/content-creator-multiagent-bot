"""High-CTR 1280x720 YouTube horror thumbnail generator derived strictly from each episode's own video frames."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
from typing import Any

# pyrefly: ignore[missing-import]
import imageio_ffmpeg
# pyrefly: ignore[missing-import]
import numpy as np
# pyrefly: ignore[missing-import]
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

from .config import ROOT_DIR, load_config
from .visual_generator import (
    _LocalComicPipeline,
    _build_corridor_bg,
    _build_metro_bg,
    _build_mountain_bg,
    _draw_animated_character,
    _draw_animated_threat,
    _load_font,
    _try_cloudflare_flux_frame,
    _try_gemini_frame,
    _try_pollinations_frame,
)

_REACTION_SCENES = {"face_closeup_fear", "cliffhanger_end", "phone_pov", "flashlight_beam"}
_THREAT_SCENES = {
    "pillar_ambush",
    "window_stare",
    "shutter_outside",
    "elevator_doors",
    "hospital_corridor",
    "mountain_road",
    "highway_dark",
    "metro_train",
    "aisle_shelves",
    "cliffhanger_end",
}


def _extract_keyframes_from_video(video_path: Path, out_dir: Path, count: int = 6) -> list[Path]:
    """Sample evenly spaced still frames from a video MP4 so thumbnails match that exact video."""
    if not video_path.exists():
        return []
    out_dir.mkdir(parents=True, exist_ok=True)
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    # Grab frames across early-hook, mid-rising action, and late-climax windows
    duration = 60.0
    try:
        probe = subprocess.run(
            [ffmpeg, "-i", str(video_path)],
            capture_output=True,
            text=True,
            timeout=15,
        )
        for line in probe.stderr.splitlines():
            if "Duration:" in line:
                hms = line.split("Duration:")[1].split(",")[0].strip().split(":")
                if len(hms) == 3:
                    duration = max(6.0, float(hms[0]) * 3600 + float(hms[1]) * 60 + float(hms[2]))
                break
    except Exception:
        pass

    fracs = [0.10, 0.26, 0.44, 0.62, 0.80, 0.93][:count]
    extracted: list[Path] = []
    for idx, frac in enumerate(fracs):
        ts = max(0.2, min(duration - 0.3, duration * frac))
        out_img = out_dir / f"vframe_{idx:02d}.png"
        try:
            subprocess.run(
                [ffmpeg, "-y", "-ss", f"{ts:.2f}", "-i", str(video_path), "-frames:v", "1", "-q:v", "2", str(out_img)],
                capture_output=True,
                timeout=20,
            )
            if out_img.exists() and out_img.stat().st_size > 1000:
                extracted.append(out_img)
        except Exception:
            continue
    return extracted


def _analyze_frame_saliency(path: Path) -> dict[str, float]:
    """Estimate hero beanie/face prominence, eye region coords, and crimson danger mood from frame pixels."""
    try:
        with Image.open(path) as im:
            small = im.convert("RGB")
            small.thumbnail((160, 160), Image.Resampling.BILINEAR)
            arr = np.asarray(small, dtype=np.float32)
    except Exception:
        return {"face_score": 0.0, "threat_score": 0.0, "cx": 0.5, "cy": 0.38}

    h, w, _ = arr.shape
    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    # Hero pale face highlights + signature orange beanie warmth
    orange = (r > 155) & (g > 45) & (g < 145) & (b < 85) & ((r - g) > 35)
    pale_face = (r > 175) & (g > 165) & (b > 165) & (np.abs(r - g) < 28) & (np.abs(g - b) < 28)
    crimson = (r > 110) & (r > g * 1.65) & (r > b * 1.65)
    subject = orange | pale_face

    face_ratio = float(subject.mean())
    orange_ratio = float(orange.mean())
    crimson_ratio = float(crimson.mean())
    dark_ratio = float((arr.max(axis=2) < 42).mean())

    cy = 0.38
    cx = 0.50
    if subject.sum() > 12:
        ys, xs = np.where(subject)
        cy = float(ys.mean() / max(1, h))
        cx = float(xs.mean() / max(1, w))

    # Face closeups occupy roughly 8%-45% of the frame with vivid orange + pale contrast
    face_score = min(1.0, face_ratio * 2.6 + orange_ratio * 3.5)
    threat_score = min(1.0, crimson_ratio * 3.2 + dark_ratio * 0.55)
    return {"face_score": face_score, "threat_score": threat_score, "cx": cx, "cy": cy}


def _collect_episode_candidates(
    video_frames: list[Any] | None,
    twin_ref_path: Path | None,
    video_path: Path | None,
    tmp_dir: Path,
) -> list[tuple[int, Path]]:
    """Gather deduplicated (beat_idx, path) candidates strictly from the current video."""
    seen: set[str] = set()
    candidates: list[tuple[int, Path]] = []

    def _add(b_idx: int, raw_p: Any) -> None:
        if not raw_p:
            return
        p = Path(raw_p)
        if not p.exists():
            return
        try:
            key = str(p.resolve())
        except Exception:
            key = str(p)
        if key not in seen:
            seen.add(key)
            candidates.append((b_idx, p))

    if video_frames:
        import re as _re
        for b_idx, item in enumerate(video_frames):
            paths = item if isinstance(item, (list, tuple)) else [item]
            # Prefer generated AI art frames inside a beat list over bare procedural fallback
            ordered = sorted(paths, key=lambda q: (0 if "_ai" in Path(q).stem else 1))
            for q in ordered:
                eff_idx = b_idx
                if not isinstance(item, (list, tuple)):
                    m = _re.search(r"beat_(\d+)", Path(q).stem)
                    if m:
                        eff_idx = int(m.group(1))
                _add(eff_idx, q)
                break

    if twin_ref_path:
        _add(max(0, len(candidates)), twin_ref_path)

    if not candidates and video_path:
        extracted = _extract_keyframes_from_video(video_path, tmp_dir / "vextract", count=6)
        for idx, ep in enumerate(extracted):
            _add(idx, ep)

    return candidates


def _pick_hero_and_climax_frames(
    candidates: list[tuple[int, Path]],
    beats: list[dict[str, Any]] | None = None,
) -> tuple[Path | None, Path | None]:
    """Select (threat_or_mystery_frame, hero_reaction_frame) from the video's own frames."""
    if not candidates:
        return None, None
    if len(candidates) == 1:
        return candidates[0][1], candidates[0][1]

    beats = beats or []
    scored: list[tuple[float, float, float, int, Path]] = []
    n_cands = max(1, len(candidates))

    for idx, (b_idx, path) in enumerate(candidates):
        sal = _analyze_frame_saliency(path)
        react_score = sal["face_score"] * 45.0
        threat_score = sal["threat_score"] * 42.0

        # Reward climax timing near middle/late beats (avoid opening fade darkness)
        pos_frac = idx / max(1, n_cands - 1)
        if 0.60 <= pos_frac <= 0.96:
            react_score += 8.0
            threat_score += 10.0

        if "_ai" in path.stem:
            react_score += 10.0
            threat_score += 10.0

        if 0 <= b_idx < len(beats):
            b = beats[b_idx]
            scene_name = str(b.get("scene", ""))
            expr = str((b.get("protagonist") or {}).get("expr", ""))
            prompt_l = str(b.get("prompt", "")).lower()
            if scene_name in _REACTION_SCENES:
                react_score += 18.0
            if expr in {"terrified", "shocked"}:
                react_score += 14.0
            if any(k in prompt_l for k in ("closeup", "face", "shocked", "wide eyes", "scream")):
                react_score += 16.0
                threat_score -= 32.0
            if scene_name == "face_closeup_fear":
                threat_score -= 28.0
            if b.get("threat"):
                threat_score += 22.0
            if scene_name in _THREAT_SCENES:
                threat_score += 12.0
            if any(k in prompt_l for k in ("shadow", "silhouette", "monster", "creature", "figure", "mirror", "blood")):
                threat_score += 14.0

        scored.append((react_score, threat_score, sal["face_score"], b_idx, path))

    best_react = max(scored, key=lambda x: x[0])
    # Pick distinct environment/threat frame (avoid putting two identical closeup hero faces side-by-side)
    other_cands = [s for s in scored if s[4] != best_react[4]]
    best_threat = max(other_cands, key=lambda x: x[1] - x[2] * 55.0) if other_cands else best_react
    return best_threat[4], best_react[4]


def _smart_crop_panel(
    path: Path,
    target_w: int,
    target_h: int,
    role: str = "react",
) -> Image.Image:
    """Crop cleanly to exact target dimensions without slicing off faces or wide eyes."""
    sal = _analyze_frame_saliency(path)
    with Image.open(path) as im:
        rgb = im.convert("RGB")
        bw, bh = rgb.size
        src_ratio = bw / max(1, bh)
        dst_ratio = target_w / max(1, target_h)

        if src_ratio < dst_ratio:
            # Portrait source (e.g. 9:16 video frame -> 640x720 or 1280x720): slide window vertically around subject head/eyes
            crop_w = bw
            crop_h = max(1, min(bh, int(round(bw / dst_ratio))))
            # Offset upward slightly so hat + eyes + mouth stay safely inside center/upper third
            focus_y = sal["cy"] if role == "react" else min(0.52, max(0.32, sal["cy"]))
            # Place subject around 44% vertical height of crop window
            y0 = int(round(focus_y * bh - crop_h * 0.44))
            y0 = max(0, min(bh - crop_h, y0))
            crop_box = (0, y0, crop_w, y0 + crop_h)
        else:
            # Landscape or square source: center horizontally on subject center
            crop_h = bh
            crop_w = max(1, min(bw, int(round(bh * dst_ratio))))
            x0 = int(round(sal["cx"] * bw - crop_w * 0.50))
            x0 = max(0, min(bw - crop_w, x0))
            crop_box = (x0, 0, x0 + crop_w, crop_h)

        panel = rgb.crop(crop_box).resize((target_w, target_h), Image.Resampling.LANCZOS)
        return panel


def _compose_split_high_ctr(
    threat_path: Path,
    react_path: Path,
    w: int = 1280,
    h: int = 720,
) -> Image.Image:
    """Compose a high-CTR Left-Threat vs Right-Reaction split thumbnail from two frames of the same video."""
    # Single-frame video fallback uses dramatic 16:9 face-safe crop instead of duplicating panels side by side
    if threat_path.resolve() == react_path.resolve():
        single = _smart_crop_panel(react_path, w, h, role="react")
        single = ImageEnhance.Sharpness(single).enhance(1.22)
        return single

    half_w = w // 2
    overlap = 28
    left_panel = _smart_crop_panel(threat_path, half_w + overlap, h, role="threat")
    right_panel = _smart_crop_panel(react_path, half_w + overlap, h, role="react")

    # Color grade Left (Crimson Danger) vs Right (Cold Flashlight Cyan) for instant feed pop
    left_tint = Image.new("RGBA", left_panel.size, (165, 14, 24, 34))
    left_rgba = Image.alpha_composite(left_panel.convert("RGBA"), left_tint)
    right_tint = Image.new("RGBA", right_panel.size, (22, 118, 195, 22))
    right_rgba = Image.alpha_composite(right_panel.convert("RGBA"), right_tint)

    canvas = Image.new("RGBA", (w, h), (8, 10, 14, 255))
    canvas.paste(left_rgba, (0, 0))

    # Diagonal jagged split seam down the middle for kinetic manga/comic tension
    seam_pts = [
        (int(w * 0.50), 0),
        (int(w * 0.48), int(h * 0.22)),
        (int(w * 0.52), int(h * 0.44)),
        (int(w * 0.47), int(h * 0.68)),
        (int(w * 0.51), h),
    ]
    right_mask = Image.new("L", (w, h), 0)
    md = ImageDraw.Draw(right_mask)
    md.polygon(seam_pts + [(w, h), (w, 0)], fill=255)

    right_full = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    right_full.paste(right_rgba, (half_w - overlap, 0))
    canvas = Image.composite(right_full, canvas, right_mask)

    # Crimson + crisp white torn divider glow along split seam
    seam_glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sgd = ImageDraw.Draw(seam_glow)
    sgd.line(seam_pts, fill=(235, 22, 34, 215), width=18)
    seam_glow = seam_glow.filter(ImageFilter.GaussianBlur(radius=9))
    canvas = Image.alpha_composite(canvas, seam_glow)

    sd = ImageDraw.Draw(canvas, "RGBA")
    sd.line(seam_pts, fill=(10, 10, 12, 255), width=9)
    sd.line(seam_pts, fill=(255, 232, 232, 235), width=3)

    out = ImageEnhance.Sharpness(canvas.convert("RGB")).enhance(1.18)
    return out


def _detect_subject_region(img: Image.Image) -> tuple[float, float]:
    """Return normalized (cx, cy) of brightest cartoon face / orange beanie focal area on 1280x720 canvas."""
    small = img.convert("RGB")
    small.thumbnail((160, 90), Image.Resampling.BILINEAR)
    arr = np.asarray(small, dtype=np.float32)
    h, w, _ = arr.shape
    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    orange = (r > 155) & (g > 45) & (g < 145) & (b < 85) & ((r - g) > 35)
    pale_face = (r > 175) & (g > 165) & (b > 165) & (np.abs(r - g) < 28) & (np.abs(g - b) < 28)
    mask = orange | pale_face
    if mask.sum() < 10:
        return (0.68, 0.42)
    ys, xs = np.where(mask)
    return (float(xs.mean() / max(1, w)), float(ys.mean() / max(1, h)))


def _enhance_horror_contrast(img: Image.Image) -> Image.Image:
    """Boost clarity, crimson/cyan color separation, and mobile-feed pop without murking faces."""
    img = ImageEnhance.Contrast(img).enhance(1.16)
    img = ImageEnhance.Color(img).enhance(1.14)
    w, h = img.size

    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay, "RGBA")
    # Dark bottom gradient scrim so typography pops at 160x90 mobile feed
    for y in range(int(h * 0.66), h):
        frac = max(0.0, (y - h * 0.66) / (h * 0.34))
        od.line([(0, y), (w, y)], fill=(6, 8, 12, int(210 * (frac ** 1.35))))
    # Subtle red threat glow on left/right edges + cold blue rim
    od.ellipse([-140, int(h * 0.05), int(w * 0.42), int(h * 0.92)], fill=(210, 18, 28, 38))
    od.ellipse([int(w * 0.62), int(h * 0.08), int(w * 1.15), int(h * 0.92)], fill=(45, 160, 255, 28))
    overlay = overlay.filter(ImageFilter.GaussianBlur(radius=16))

    composed = Image.alpha_composite(img.convert("RGBA"), overlay)
    return composed.convert("RGB")


def _stamp_thumb_text(
    img: Image.Image,
    text: str,
    episode_badge: str | None = None,
) -> None:
    """Place punchy <=3-word headline in clean negative space away from eyes/faces."""
    w, h = img.size
    subj_cx, subj_cy = _detect_subject_region(img)
    draw = ImageDraw.Draw(img, "RGBA")

    # Small series pill in top corner opposite main face concentration
    if episode_badge:
        bf = _load_font(26, bold=True)
        b_txt = episode_badge.strip().upper()[:16]
        bb = draw.textbbox((0, 0), b_txt, font=bf)
        bw, bh = bb[2] - bb[0], bb[3] - bb[1]
        box_w, box_h = bw + 36, bh + 22
        bx = (w - box_w - 32) if subj_cx < 0.35 else 32
        by = 28
        draw.rounded_rectangle(
            [bx, by, bx + box_w, by + box_h],
            radius=12,
            fill=(208, 22, 32, 240),
            outline=(255, 240, 240, 230),
            width=3,
        )
        draw.text((bx + 18 - bb[0], by + 11 - bb[1]), b_txt, fill=(255, 255, 255, 255), font=bf)

    # Choose horizontal anchor opposite face mass so eyes/mouth stay unobstructed
    words = [wd for wd in text.strip().upper().split() if wd][:3]
    headline = " ".join(words) or "DON'T LOOK"
    # Fit inside left or right half when split composition has bright face on one side, otherwise bottom strip
    prefer_left = subj_cx >= 0.56
    prefer_right = subj_cx <= 0.42
    max_text_w = int(w * 0.46) if (prefer_left or prefer_right) else (w - 120)

    font_size = 86 if (prefer_left or prefer_right) else 94
    font = _load_font(font_size, bold=True)
    bbox = draw.textbbox((0, 0), headline, font=font)
    tw = bbox[2] - bbox[0]
    while tw > max_text_w and font_size > 48:
        font_size -= 4
        font = _load_font(font_size, bold=True)
        bbox = draw.textbbox((0, 0), headline, font=font)
        tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]

    if prefer_left:
        tx = max(36, int((w * 0.47 - tw) / 2) - bbox[0])
    elif prefer_right:
        tx = min(w - tw - 36, int(w * 0.53 + (w * 0.44 - tw) / 2)) - bbox[0]
    else:
        tx = max(48, (w - tw) // 2 - bbox[0])
    ty = h - bbox[3] - 42

    # Crisp dark contrast badge behind headline so mobile 160x90 preview reads effortlessly
    pad_x, pad_y = 20, 12
    rect_x0 = max(16, tx + bbox[0] - pad_x)
    rect_y0 = max(16, ty + bbox[1] - pad_y)
    rect_x1 = min(w - 16, tx + bbox[2] + pad_x)
    rect_y1 = min(h - 16, ty + bbox[3] + pad_y + 10)
    draw.rounded_rectangle([rect_x0, rect_y0, rect_x1, rect_y1], radius=14, fill=(6, 8, 12, 205))
    draw.rounded_rectangle(
        [rect_x0 + 6, ty + bbox[3] + 10, rect_x1 - 6, ty + bbox[3] + 18],
        radius=4,
        fill=(235, 34, 42, 245),
    )
    draw.text(
        (tx, ty),
        headline,
        fill=(255, 234, 62, 255),
        font=font,
        stroke_width=8,
        stroke_fill=(8, 8, 10, 255),
    )


def generate_thumbnail(
    thumb_text: str,
    scene: str,
    out_path: Path,
    use_ai: bool = True,
    episode_badge: str | None = None,
    thumb_prompt: str | None = None,
    twin_ref_path: Path | None = None,
    beats: list[dict[str, Any]] | None = None,
    video_frames: list[Any] | None = None,
    video_path: Path | None = None,
    topic: str | None = None,
) -> Path:
    """Create a 1280x720 High-CTR horror thumbnail conditioned strictly on the current video's own frames."""
    w, h = 1280, 720
    out_path.parent.mkdir(parents=True, exist_ok=True)
    words_3 = " ".join(thumb_text.strip().split()[:3]).rstrip("/").strip().upper()

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        candidates = _collect_episode_candidates(video_frames, twin_ref_path, video_path, tmp_dir)
        threat_ref, react_ref = _pick_hero_and_climax_frames(candidates, beats=beats)

        base_prompt = thumb_prompt or (
            f"high CTR YouTube 16:9 widescreen 2d thick-ink horror cartoon comic thumbnail for '{topic or scene}', "
            "same round pale cartoon hero wearing olive hoodie and orange knit beanie on RIGHT side with huge terrified wide eyes, "
            "ominous dark threat/mystery silhouette looming on LEFT side under crimson warning rim light, "
            "clear dark negative space in bottom-left corner, crisp cel shading, bold ink lines, zero anime, no text"
        )
        if threat_ref and react_ref:
            base_prompt = (
                f"{base_prompt}. MATCH the exact 2D thick-ink cartoon character design, colors, and eerie setting from these reference video frames "
                "recomposed into a punchy 16:9 widescreen high-CTR split-curiosity YouTube thumbnail with wide uncropped terrified eyes and clean dark lower-left space for typography. NO text or letters."
            )

        ref_list = [p for p in (react_ref, threat_ref) if p and p.exists()]
        unique_refs: list[Path] = []
        for p in ref_list:
            if p not in unique_refs:
                unique_refs.append(p)

        # 1. Try Gemini multimodal recomposition conditioned directly on THIS video's key frames
        if use_ai and os.getenv("GEMINI_API_KEY", "").strip():
            if _try_gemini_frame(base_prompt, out_path, w, h, ref_images=unique_refs or None):
                with Image.open(out_path) as base:
                    img = _enhance_horror_contrast(base.convert("RGB"))
                    _stamp_thumb_text(img, words_3, episode_badge=episode_badge)
                    img.save(out_path)
                return out_path

        # 2. High-CTR Respective-Video Dual-Frame Split Compositor (strictly from THIS video's frames)
        if threat_ref and react_ref and threat_ref.exists() and react_ref.exists():
            split_img = _compose_split_high_ctr(threat_ref, react_ref, w=w, h=h)
            img = _enhance_horror_contrast(split_img)
            _stamp_thumb_text(img, words_3, episode_badge=episode_badge)
            img.save(out_path)
            return out_path

        # 3. Cloud AI (Cloudflare FLUX.2 / Pollinations) or Local SD fallback if zero split frames existed
        if use_ai:
            cfg = load_config().get("production", {})
            hero_rel = cfg.get("hero_ref_image")
            hero_ref = (ROOT_DIR / str(hero_rel)) if hero_rel else (ROOT_DIR / "config" / "hero_ref.png")
            thumb_refs = unique_refs or ([hero_ref] if hero_ref.exists() else None)
            if _try_cloudflare_flux_frame(
                base_prompt, out_path, w, h, seed=9104, ref_images=thumb_refs
            ) or _try_pollinations_frame(base_prompt, out_path, w, h, seed=9104):
                with Image.open(out_path) as base:
                    img = _enhance_horror_contrast(base.convert("RGB"))
                    _stamp_thumb_text(img, words_3, episode_badge=episode_badge)
                    img.save(out_path)
                return out_path
            eff_vb = os.getenv("YT_VISUAL_BACKEND", "").strip() or cfg.get("visual_backend")
            if eff_vb == "local_sd":
                local_pipe = _LocalComicPipeline(
                    model_id=str(cfg.get("local_sd_model", "Lykon/dreamshaper-8")),
                    lcm_lora_id=str(cfg.get("local_sd_lcm_lora", "latent-consistency/lcm-lora-sdv1-5")),
                    steps=int(cfg.get("local_sd_steps", 8)),
                    ip_adapter_id=cfg.get("local_sd_ip_adapter", "h94/IP-Adapter"),
                    hero_ref_path=(ROOT_DIR / str(cfg.get("hero_ref_image"))) if cfg.get("hero_ref_image") else None,
                )
                try:
                    if local_pipe.generate(base_prompt, out_path, w, h, seed=9104):
                        with Image.open(out_path) as base:
                            img = _enhance_horror_contrast(base.convert("RGB"))
                            _stamp_thumb_text(img, words_3, episode_badge=episode_badge)
                            img.save(out_path)
                        return out_path
                finally:
                    local_pipe.close()

    # 4. Deterministic procedural scene fallback framed specifically for the requested scene (hero on right, clue/threat on left)
    if scene == "metro_train":
        img = _build_metro_bg(w, h)
    elif scene in ("mountain_road", "highway_dark"):
        img = _build_mountain_bg(w, h)
    else:
        img = _build_corridor_bg(w, h, kind=scene if scene == "bunker_room" else "hospital_corridor")

    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([-60, int(h * 0.05), int(w * 0.52), int(h * 0.92)], fill=(205, 24, 28, 92))
    img = Image.alpha_composite(img.convert("RGBA"), glow)
    draw = ImageDraw.Draw(img, "RGBA")

    _draw_animated_threat(draw, int(w * 0.62), h, {"kind": "entity_close"}, t_norm=0.8)
    _draw_animated_character(draw, cx=int(w * 0.76), cy=int(h * 0.56), scale=2.25, pose="looking_back", expr="terrified", t_norm=0.2)
    img = _enhance_horror_contrast(img.convert("RGB"))
    _stamp_thumb_text(img, words_3, episode_badge=episode_badge)
    img.save(out_path)
    return out_path


def rebuild_thumbnail_for_episode(episode_dir: Path, use_ai: bool = True) -> dict[str, Any]:
    """Regenerate thumbnail.png inside an existing episode directory strictly from its own frames/video."""
    from .story_engine import generate_story_package

    report_path = episode_dir / "episode_report.json"
    report: dict[str, Any] = {}
    if report_path.exists():
        report = json.loads(report_path.read_text(encoding="utf-8"))

    seo = report.get("seo") or {}
    thumb_text = str(seo.get("thumbnail_text") or (report.get("top_three_titles") or [{}])[0].get("thumb") or "MAT KHOLNA")
    episode_badge = report.get("episode_badge")
    story_id = report.get("story_id")
    fmt = report.get("format", "short")

    beats: list[dict[str, Any]] = []
    thumb_prompt: str | None = None
    topic: str | None = seo.get("title")
    if story_id:
        try:
            pkg = generate_story_package(fmt=fmt, series_id=story_id, use_llm=False)
            if pkg.get("id") == story_id:
                beats = pkg.get("beats", [])
                thumb_prompt = pkg.get("thumb_prompt")
                topic = pkg.get("topic") or topic
        except Exception:
            pass

    frames_dir = episode_dir / "frames"
    video_frames: list[Path] = []
    if frames_dir.exists():
        video_frames = sorted(
            [p for p in frames_dir.iterdir() if p.suffix.lower() in (".png", ".jpg", ".jpeg")],
            key=lambda p: p.name,
        )

    mp4_candidates = list(episode_dir.glob("*.mp4"))
    video_path = Path(report["video_path"]) if report.get("video_path") and Path(report["video_path"]).exists() else (mp4_candidates[0] if mp4_candidates else None)

    scene = str((beats[0] if beats else {}).get("scene", "hospital_corridor"))
    out_thumb = episode_dir / "thumbnail.png"
    generate_thumbnail(
        thumb_text=thumb_text,
        scene=scene,
        out_path=out_thumb,
        use_ai=use_ai,
        episode_badge=episode_badge,
        thumb_prompt=thumb_prompt,
        beats=beats or None,
        video_frames=video_frames or None,
        video_path=video_path,
        topic=topic,
    )
    return {
        "episode_dir": str(episode_dir),
        "thumbnail_path": str(out_thumb),
        "frames_used": len(video_frames),
        "video_path": str(video_path) if video_path else None,
        "thumb_text": thumb_text,
    }
