"""24fps ffmpeg streaming 2D video composer with crossfades, camera motion, and Shorts extractor."""
import math
import subprocess
from pathlib import Path
from typing import Any

# pyrefly: ignore[missing-import]
import cv2
# pyrefly: ignore[missing-import]
import numpy as np

from .config import get_ffmpeg_exe
from .visual_generator import SceneAnimationRenderer, _draw_hud_and_caption
# pyrefly: ignore[missing-import]
from PIL import Image, ImageDraw


def _blend_crossfade(prev_frame: np.ndarray, cur_frame: np.ndarray, alpha: float) -> np.ndarray:
    return cv2.addWeighted(prev_frame, 1.0 - alpha, cur_frame, alpha, 0.0)


def _load_clip_frames(clip_path: Path, width: int, height: int, max_frames: int) -> list[np.ndarray]:
    """Read MP4/WebM clip frames scaled cleanly to (width, height), looping smoothly if shorter."""
    cap = cv2.VideoCapture(str(clip_path))
    raw: list[np.ndarray] = []
    try:
        while len(raw) < max_frames:
            ok, bgr = cap.read()
            if not ok:
                break
            rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
            if rgb.shape[1] != width or rgb.shape[0] != height:
                rgb = cv2.resize(rgb, (width, height), interpolation=cv2.INTER_LANCZOS4)
            raw.append(rgb)
    finally:
        cap.release()
    if not raw:
        return []
    out = [raw[i % len(raw)] for i in range(max_frames)]
    return out


def _resolve_custom_clip(clips_dir: Path | None, idx: int) -> Path | None:
    if not clips_dir or not clips_dir.exists():
        return None
    exts = (".mp4", ".mov", ".webm", ".mkv")
    for pat in (f"clip_{idx:02d}*", f"beat_{idx:02d}*", f"{idx:02d}*"):
        hits = sorted(p for p in clips_dir.glob(pat) if p.suffix.lower() in exts)
        if hits:
            return hits[0]
    all_vids = sorted(p for p in clips_dir.iterdir() if p.is_file() and p.suffix.lower() in exts)
    if idx < len(all_vids):
        return all_vids[idx]
    return None


def compose_video(
    beats: list[dict[str, Any]],
    beat_frames: list[list[Path]],
    audio_info: dict[str, Any],
    work_dir: Path,
    out_mp4: Path,
    width: int,
    height: int,
    fps: int = 24,
    captions_enabled: bool = True,
    custom_clips_dir: Path | None = None,
) -> Path:
    """Stream continuous 24fps animated frames directly into ffmpeg and mux with mastered audio."""
    ffmpeg = get_ffmpeg_exe()
    clips_dir = work_dir / "clips"
    clips_dir.mkdir(parents=True, exist_ok=True)
    video_only = clips_dir / "video_24fps.mp4"

    # Use 24fps smooth pipe (override 30fps if higher for fast crisp animation)
    anim_fps = min(24, max(20, int(fps)))
    timings = audio_info["beat_timings"]
    if len(beats) != len(timings):
        raise ValueError(
            f"Cannot compose episode: {len(beats)} story beats but {len(timings)} audio timings."
        )
    if beat_frames and len(beat_frames) != len(beats):
        raise ValueError(
            f"Cannot compose episode: {len(beats)} story beats but {len(beat_frames)} visual frame groups."
        )
    renderer = SceneAnimationRenderer(width, height)
    is_short = height > width

    # Load AI-illustrated beat images when generated (beat_XX_ai.png), else use procedural 2D animation
    ai_imgs: list[np.ndarray | None] = []
    for frames in beat_frames:
        ai_arr: np.ndarray | None = None
        if frames and frames[0].stem.endswith("_ai") and frames[0].exists():
            with Image.open(frames[0]) as im:
                rgb_im = im.convert("RGB")
                if rgb_im.size != (width, height):
                    rgb_im = rgb_im.resize((width, height), Image.Resampling.LANCZOS)
                ai_arr = np.asarray(rgb_im, dtype=np.uint8)
        ai_imgs.append(ai_arr)

    cmd = [
        ffmpeg, "-y",
        "-f", "rawvideo",
        "-vcodec", "rawvideo",
        "-pix_fmt", "rgb24",
        "-s", f"{width}x{height}",
        "-r", str(anim_fps),
        "-i", "-",
        "-c:v", "libx264",
        "-preset", "medium",
        "-crf", "20",
        "-pix_fmt", "yuv420p",
        str(video_only),
    ]

    ffmpeg_log = clips_dir / "ffmpeg_24fps.log"
    with open(ffmpeg_log, "wb") as log_fh:
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=log_fh)
        assert proc.stdin is not None

        written_sec = 0.0

        try:
            for idx, (beat, timing) in enumerate(zip(beats, timings)):
                target_end = float(timing["end"]) + (0.25 if idx == len(beats) - 1 else 0.0)
                n_frames = max(2, int(math.ceil((target_end - written_sec) * anim_fps)))
                written_sec += n_frames / float(anim_fps)
                sub_text = (beat.get("subtitle") or beat["vo"]) if captions_enabled else None

                ai_img = ai_imgs[idx] if idx < len(ai_imgs) else None
                clip_src = _resolve_custom_clip(custom_clips_dir, idx)
                clip_seq = _load_clip_frames(clip_src, width, height, n_frames) if clip_src else []
                for f_i in range(n_frames):
                    t_norm = f_i / max(1, n_frames - 1)
                    if clip_seq:
                        frame = renderer._postprocess_motion_and_hud(clip_seq[f_i], beat, t_norm=t_norm, subtitle=sub_text)
                    elif ai_img is not None:
                        frame = renderer.render_ai_frame(ai_img, beat, t_norm=t_norm, subtitle=sub_text)
                    else:
                        frame = renderer.render_frame(beat, t_norm=t_norm, subtitle=sub_text)
                    proc.stdin.write(frame.tobytes())
        finally:
            proc.stdin.close()

        rc = proc.wait()
    if rc != 0:
        stderr_out = ffmpeg_log.read_text(encoding="utf-8", errors="replace")
        raise RuntimeError(f"ffmpeg 24fps encode failed ({rc}): {stderr_out[-500:]}")

    # Mux 24fps video with mastered stereo audio
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            ffmpeg, "-y",
            "-i", str(video_only),
            "-i", str(audio_info["master_audio"]),
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest",
            str(out_mp4),
        ],
        capture_output=True, check=True,
    )
    return out_mp4


def extract_short_from_long(
    long_mp4: Path,
    start_sec: float,
    end_sec: float,
    out_short_mp4: Path,
) -> Path:
    """Crop a 16:9 Long episode segment into a 9:16 vertical Short."""
    ffmpeg = get_ffmpeg_exe()
    out_short_mp4.parent.mkdir(parents=True, exist_ok=True)
    dur = max(12.0, end_sec - start_sec)
    subprocess.run(
        [
            ffmpeg, "-y",
            "-ss", f"{start_sec:.2f}",
            "-t", f"{dur:.2f}",
            "-i", str(long_mp4),
            "-vf", "crop=ih*9/16:ih:(iw-ih*9/16)/2:0,scale=1080:1920:flags=lanczos",
            "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-c:a", "aac", "-b:a", "192k",
            str(out_short_mp4),
        ],
        capture_output=True, check=True,
    )
    return out_short_mp4
