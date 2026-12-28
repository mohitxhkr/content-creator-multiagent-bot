"""24fps ffmpeg composer with narration-timed cuts, camera motion and Shorts extraction."""
import math
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

# pyrefly: ignore[missing-import]
import cv2
# pyrefly: ignore[missing-import]
import numpy as np
# pyrefly: ignore[missing-import]
from PIL import Image

from .audio_engine import _normalize_vo_for_hindi_tts
from .config import get_ffmpeg_exe
from .visual_generator import SceneAnimationRenderer, _matching_asset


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
    return _matching_asset(clips_dir, idx, exts, images=False)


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
    previous_end = 0.0
    for idx, (beat, timing) in enumerate(zip(beats, timings)):
        if timing.get("index", idx) != idx or (
            timing.get("vo") and timing["vo"] not in (beat["vo"], _normalize_vo_for_hindi_tts(beat["vo"]))
        ):
            raise ValueError(f"Audio narration does not match visual beat {idx + 1}.")
        if abs(float(timing.get("start", previous_end)) - previous_end) > 0.002 or float(timing["end"]) <= previous_end:
            raise ValueError(f"Invalid audio timeline at visual beat {idx + 1}.")
        previous_end = float(timing["end"])
    require_3d = os.getenv("REQUIRE_3D", "0") == "1"
    use_3d = require_3d or (captions_enabled and os.getenv("YT_3D_RENDER", "0") == "1")
    use_hf = captions_enabled and os.getenv("YT_HYPERFRAMES_RENDER", "0") == "1"
    use_remotion = captions_enabled and os.getenv("YT_REMOTION_RENDER", "0") == "1"
    has_flat_frames = bool(beat_frames and all(frames and frames[0].exists() for frames in beat_frames))
    if use_3d or ((use_hf or use_remotion) and has_flat_frames):
        flat_frames = [frames[0] for frames in beat_frames] if has_flat_frames else []
        raw_3d_mp4: Path | None = None
        hf_scenes_mp4: Path | None = None
        if use_3d:
            from .three_d_director import render_3d_horror_video

            raw_3d = work_dir / "_3d_raw.mp4"
            if render_3d_horror_video(
                beats=beats,
                beat_timings=timings,
                master_audio=Path(audio_info["master_audio"]),
                work_dir=work_dir,
                out_mp4=raw_3d,
                width=width,
                height=height,
            ) and raw_3d.exists():
                raw_3d_mp4 = raw_3d
                hf_scenes_mp4 = raw_3d
                if not use_hf and not use_remotion:
                    shutil.copy2(raw_3d, out_mp4)
                    return out_mp4
            elif require_3d:
                raise RuntimeError("REQUIRE_3D=1: 3D rendering failed; 2D fallback is disabled.")
        # 1) HyperFrames generates standalone visual scenes & GSAP motion graphics (or layers over 3D)
        if use_hf and (hf_scenes_mp4 is not None or flat_frames):
            from .hyperframes_renderer import render_hyperframes_horror_video

            hf_target = work_dir / "_hyperframes_scenes.mp4" if use_remotion else out_mp4
            if render_hyperframes_horror_video(
                beats=beats,
                beat_timings=timings,
                master_audio=Path(audio_info["master_audio"]),
                frame_paths=flat_frames,
                work_dir=work_dir,
                out_mp4=hf_target,
                width=width,
                height=height,
                fps=max(24, int(fps)),
                base_video=hf_scenes_mp4,
                include_captions=not use_remotion,
            ):
                if not use_remotion:
                    return out_mp4
                hf_scenes_mp4 = hf_target
        # 2) Remotion assembles master timeline, syncs Whisper word-level dynamic captions, and renders final MP4
        if use_remotion and (hf_scenes_mp4 is not None or flat_frames):
            from .remotion_renderer import render_remotion_horror_video

            if render_remotion_horror_video(
                beats=beats,
                beat_timings=timings,
                master_audio=Path(audio_info["master_audio"]),
                frame_paths=flat_frames,
                work_dir=work_dir,
                out_mp4=out_mp4,
                width=width,
                height=height,
                fps=max(24, int(fps)),
                include_captions=True,
                base_video=hf_scenes_mp4,
            ):
                return out_mp4
        # 3) If Remotion was unavailable after HyperFrames/3D rendered scenes, re-render HyperFrames with captions
        #    while preserving base_video so the 3D render is NEVER discarded in favor of 2D flat_frames.
        if use_hf and hf_scenes_mp4 is not None:
            from .hyperframes_renderer import render_hyperframes_horror_video

            if render_hyperframes_horror_video(
                beats=beats,
                beat_timings=timings,
                master_audio=Path(audio_info["master_audio"]),
                frame_paths=flat_frames,
                work_dir=work_dir,
                out_mp4=out_mp4,
                width=width,
                height=height,
                fps=max(24, int(fps)),
                base_video=raw_3d_mp4 or hf_scenes_mp4,
                include_captions=True,
            ):
                return out_mp4
        # 4) Hard guard: never fall through to 2D FFmpeg compositor if 3D was already rendered.
        if raw_3d_mp4 is not None and raw_3d_mp4.exists():
            src_3d = hf_scenes_mp4 or raw_3d_mp4
            print("[video_composer] Keeping rendered 3D video instead of falling back to 2D frames.")
            # Guarantee final MP4 matches target resolution & fps (e.g. 1080x1920 Full HD @ 60fps)
            cap = cv2.VideoCapture(str(src_3d))
            sw = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
            sh = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
            sfps = float(cap.get(cv2.CAP_PROP_FPS) or 0)
            cap.release()
            target_fps = max(24, int(fps))
            if (sw, sh) != (width, height) or abs(sfps - target_fps) > 0.5:
                subprocess.run(
                    [
                        ffmpeg, "-y", "-i", str(src_3d),
                        "-vf", f"scale={width}:{height}:flags=lanczos",
                        "-r", str(target_fps),
                        "-c:v", "libx264", "-preset", "medium", "-crf", "18",
                        "-pix_fmt", "yuv420p", "-c:a", "copy",
                        str(out_mp4),
                    ],
                    capture_output=True, check=True,
                )
            else:
                shutil.copy2(src_3d, out_mp4)
            return out_mp4
    if require_3d:
        raise RuntimeError("REQUIRE_3D=1: 2D FFmpeg compositor is disabled.")
    renderer = SceneAnimationRenderer(width, height)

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

        written_frames = 0

        try:
            for idx, (beat, timing) in enumerate(zip(beats, timings)):
                target_end = float(timing["end"])
                # Round each absolute cut once. Fractional frame lengths cannot accumulate drift.
                n_frames = max(1, math.ceil(target_end * anim_fps) - written_frames)
                written_frames += n_frames
                sub_text = (beat.get("subtitle") or beat["vo"]) if captions_enabled else None
                beat_start = float(timing.get("start", 0.0))
                speech_end = float(timing.get("speech_end", target_end))
                total_dur = max(0.05, target_end - beat_start)
                speech_dur = max(0.05, speech_end - beat_start)
                speech_ratio = min(1.0, speech_dur / total_dur)

                ai_img = ai_imgs[idx] if idx < len(ai_imgs) else None
                clip_src = _resolve_custom_clip(custom_clips_dir, idx)
                clip_seq = _load_clip_frames(clip_src, width, height, n_frames) if clip_src else []
                for f_i in range(n_frames):
                    t_norm = f_i / max(1, n_frames - 1)
                    t_caption = min(1.0, t_norm / max(0.05, speech_ratio))
                    if clip_seq:
                        frame = renderer._postprocess_motion_and_hud(clip_seq[f_i], beat, t_norm=t_norm, subtitle=sub_text, t_caption=t_caption, beat_idx=idx)
                    elif ai_img is not None:
                        frame = renderer.render_ai_frame(ai_img, beat, t_norm=t_norm, subtitle=sub_text, t_caption=t_caption, beat_idx=idx)
                    else:
                        frame = renderer.render_frame(beat, t_norm=t_norm, subtitle=sub_text, t_caption=t_caption, beat_idx=idx)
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
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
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
