"""HyperFrames + GSAP + Whisper-aligned kinetic caption renderer for horror Shorts."""
from __future__ import annotations

import base64
import html
import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

import requests
from imageio_ffmpeg import get_ffmpeg_exe


def extract_whisper_word_timestamps(
    audio_path: Path,
    beats: list[dict[str, Any]],
    beat_timings: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Align Hinglish subtitles to Whisper word/segment timestamps (with safe timing fallback)."""
    whisper_words: list[dict[str, Any]] = []
    if audio_path.exists() and audio_path.stat().st_size <= 20 * 1024 * 1024:
        cf_accounts: list[tuple[str, str]] = []
        for sfx in ("", "_2", "_3", "_4", "_BACKUP"):
            aid = os.getenv(f"CLOUDFLARE_ACCOUNT_ID{sfx}", "").strip()
            tok = os.getenv(f"CLOUDFLARE_API_TOKEN{sfx}", "").strip()
            if aid and tok:
                cf_accounts.append((aid, tok))
        if cf_accounts:
            audio_b64 = base64.b64encode(audio_path.read_bytes()).decode("ascii")
            for aid, tok in cf_accounts:
                try:
                    resp = requests.post(
                        f"https://api.cloudflare.com/client/v4/accounts/{aid}/ai/run/@cf/openai/whisper-large-v3-turbo",
                        headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json"},
                        json={"audio": audio_b64, "task": "transcribe", "language": "hi"},
                        timeout=45,
                    )
                    if resp.status_code == 200:
                        res = (resp.json() or {}).get("result") or {}
                        if res.get("words"):
                            whisper_words = list(res["words"])
                        else:
                            for seg in res.get("segments") or []:
                                ws = str(seg.get("text") or "").split()
                                if not ws:
                                    continue
                                s0 = float(seg.get("start", 0))
                                s1 = float(seg.get("end", 0))
                                dt = max(0.08, (s1 - s0) / len(ws))
                                for k, w in enumerate(ws):
                                    whisper_words.append(
                                        {"word": w, "start": round(s0 + k * dt, 3), "end": round(s0 + (k + 1) * dt, 3)}
                                    )
                        if whisper_words:
                            break
                except Exception:
                    continue

    captions: list[dict[str, Any]] = []
    for i, bt in enumerate(beat_timings):
        meta = beats[i] if i < len(beats) else {}
        sub = str(meta.get("subtitle") or bt.get("vo") or "").strip()
        words = sub.split()
        if not words:
            continue
        t0 = float(bt["start"])
        t1 = float(bt.get("speech_end") or bt["end"])
        in_win = [w for w in whisper_words if t0 - 0.15 <= float(w.get("start", -1)) <= t1 + 0.15]
        if len(in_win) >= 2:
            w0 = max(t0, float(in_win[0]["start"]))
            w1 = min(t1, float(in_win[-1]["end"]))
            if w1 > w0 + 0.25:
                t0, t1 = w0, w1
        total_chars = sum(max(1, len(w)) for w in words)
        cur = t0
        span = max(0.3, t1 - t0)
        for w in words:
            dur = span * (max(1, len(w)) / total_chars)
            captions.append(
                {
                    "text": w,
                    "startMs": int(round(cur * 1000)),
                    "endMs": int(round((cur + dur) * 1000)),
                }
            )
            cur += dur
    return captions


def build_hyperframes_project(
    project_dir: Path,
    beats: list[dict[str, Any]],
    beat_timings: list[dict[str, Any]],
    master_audio: Path,
    frame_paths: list[Path],
    captions: list[dict[str, Any]],
    width: int = 1080,
    height: int = 1920,
    fps: int = 30,
    base_video: Path | None = None,
    include_captions: bool = True,
) -> Path:
    """Write a self-contained HyperFrames HTML+GSAP composition project."""
    assets = project_dir / "assets"
    frames_out = assets / "frames"
    frames_out.mkdir(parents=True, exist_ok=True)
    shutil.copy2(master_audio, assets / master_audio.name)
    copied_base_video = ""
    if base_video and Path(base_video).exists():
        dst_vid = assets / "remotion_base.mp4"
        shutil.copy2(base_video, dst_vid)
        copied_base_video = "assets/remotion_base.mp4"
    copied_frames: list[str] = []
    for idx, fp in enumerate(frame_paths):
        dst_name = f"beat_{idx:02d}{fp.suffix}"
        shutil.copy2(fp, frames_out / dst_name)
        copied_frames.append(f"assets/frames/{dst_name}")

    total_dur = round(float(beat_timings[-1]["end"]), 3)
    (project_dir / "hyperframes.json").write_text(
        json.dumps({"format": "mp4", "fps": int(fps), "quality": "looks"}, indent=2),
        encoding="utf-8",
    )

    pages: list[list[dict[str, Any]]] = []
    cur: list[dict[str, Any]] = []
    for tok in captions:
        cur.append(tok)
        if len(cur) >= 4 or (cur and tok["endMs"] - cur[0]["startMs"] >= 1150):
            pages.append(cur)
            cur = []
    if cur:
        pages.append(cur)

    beat_divs: list[str] = []
    beat_js: list[str] = []
    if copied_base_video:
        beat_divs.append(
            f'      <div id="remotion-base" class="clip beat-clip" data-start="0" data-duration="{total_dur}" data-track-index="0">\n'
            f'        <video class="beat-img" src="{copied_base_video}" muted playsinline preload="auto"></video>\n'
            f'      </div>'
        )
    for idx, (bt, meta) in enumerate(zip(beat_timings, beats)):
        t0 = round(float(bt["start"]), 3)
        dur = round(max(0.1, float(bt["end"]) - t0), 3)
        cam = str(meta.get("camera") or ("shake" if bt.get("jumpscare") else "push_in"))
        is_shock = bool(bt.get("jumpscare") or bt.get("sfx") in ("sting", "shriek", "clang") or cam == "shake")
        if not copied_base_video:
            beat_divs.append(
                f'      <div id="beat-{idx}" class="clip beat-clip" data-start="{t0}" data-duration="{dur}" data-track-index="0">\n'
                f'        <img id="beat-img-{idx}" class="beat-img" src="{copied_frames[idx]}" alt="" />\n'
                f'      </div>'
            )
            if idx == 0:
                beat_js.append(f'      tl.fromTo("#beat-img-{idx}", {{ scale: 1.14, y: 10, rotationY: -1.0 }}, {{ scale: 1.05, y: -10, rotationY: 0.8, duration: {dur}, ease: "power1.out" }}, {t0});')
            elif cam == "pan_left":
                beat_js.append(f'      tl.fromTo("#beat-img-{idx}", {{ scale: 1.10, x: 24, rotationY: 0.9 }}, {{ scale: 1.10, x: -24, rotationY: -0.9, duration: {dur}, ease: "sine.inOut" }}, {t0});')
            elif cam == "pan_right":
                beat_js.append(f'      tl.fromTo("#beat-img-{idx}", {{ scale: 1.10, x: -24, rotationY: -0.9 }}, {{ scale: 1.10, x: 24, rotationY: 0.9, duration: {dur}, ease: "sine.inOut" }}, {t0});')
            elif idx % 2 == 1:
                beat_js.append(f'      tl.fromTo("#beat-img-{idx}", {{ scale: 1.05, y: 10, rotationX: 0.7 }}, {{ scale: 1.13, y: -14, rotationX: -0.7, duration: {dur}, ease: "sine.inOut" }}, {t0});')
            else:
                beat_js.append(f'      tl.fromTo("#beat-img-{idx}", {{ scale: 1.12, rotationY: -0.7 }}, {{ scale: 1.04, rotationY: 0.7, duration: {dur}, ease: "power1.out" }}, {t0});')
        if is_shock:
            flash_id = "#red-flash" if bt.get("jumpscare") else "#lightning"
            beat_js.append(f'      tl.fromTo("{flash_id}", {{ opacity: 0.50 }}, {{ opacity: 0, duration: 0.28, immediateRender: false }}, {t0});')
            if not copied_base_video:
                beat_js.append(f'      tl.to("#beat-{idx}", {{ x: -9, rotation: 0.7, duration: 0.06, repeat: 5, yoyo: true }}, {t0});')

    cap_divs: list[str] = []
    cap_js: list[str] = []
    cap_bottom = int(round(height * 0.224))
    for pi, page in enumerate(pages if include_captions else []):
        p0 = round(page[0]["startMs"] / 1000.0, 3)
        p1 = round(page[-1]["endMs"] / 1000.0 + 0.12, 3)
        pdur = round(max(0.2, p1 - p0), 3)
        spans: list[str] = []
        for wi, w in enumerate(page):
            w_txt = html.escape(w["text"].strip())
            w0 = round(w["startMs"] / 1000.0, 3)
            wdur = round(max(0.08, (w["endMs"] - w["startMs"]) / 1000.0), 3)
            spans.append(f'<span id="cap-{pi}-{wi}" class="cap-word">{w_txt}</span>')
            cap_js.append(f'      tl.fromTo("#cap-{pi}-{wi}", {{ color: "#ffffff", scale: 1 }}, {{ color: "#FFD447", scale: 1.16, duration: 0.08, ease: "back.out(2)", immediateRender: false }}, {w0});')
            cap_js.append(f'      tl.to("#cap-{pi}-{wi}", {{ color: "#ffffff", scale: 1, duration: 0.08 }}, {round(w0 + wdur, 3)});')
        cap_divs.append(
            f'      <div id="cap-page-{pi}" class="clip cap-page" data-start="{p0}" data-duration="{pdur}" data-track-index="6" data-track-kind="captions">\n'
            f'        <div class="cap-inner">{" ".join(spans)}</div>\n'
            f'      </div>'
        )

    particles = "\n".join(
        f'          <circle id="dust-{i}" cx="{(i * 97) % width}" cy="{(i * 173) % height}" r="{2 + (i % 4)}" fill="{"#ff7b54" if i % 5 == 0 else "#e2e8f0"}" opacity="{0.16 + (i % 4) * 0.08:.2f}" />'
        for i in range(28)
    )
    sweep_start = round(float(beat_timings[min(2, len(beat_timings) - 1)]["start"]), 3)
    sweep_dur = round(max(1.0, total_dur - sweep_start - 1.5), 3)
    res_attr = "portrait" if height >= width else "landscape"

    doc = f"""<!doctype html>
<html lang="en" data-resolution="{res_attr}">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width={width}, height={height}" />
    <script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
    <style>
      * {{ margin: 0; padding: 0; box-sizing: border-box; }}
      html, body {{
        width: {width}px; height: {height}px; overflow: hidden;
        background: #040507; font-family: Arial, Helvetica, sans-serif;
      }}
      #root {{ position: relative; width: {width}px; height: {height}px; overflow: hidden; background: #040507; }}
      .beat-clip {{ position: absolute; inset: 0; overflow: hidden; perspective: 1200px; }}
      .beat-img {{ width: 100%; height: 100%; object-fit: cover; display: block; filter: contrast(1.07) saturate(0.88) brightness(0.94); }}
      .fx-layer {{ position: absolute; inset: 0; pointer-events: none; z-index: 15; }}
      .scanlines {{
        position: absolute; inset: 0; pointer-events: none; z-index: 18; opacity: 0.28;
        background: repeating-linear-gradient(0deg, rgba(0,0,0,0.12) 0px, rgba(0,0,0,0.12) 2px, transparent 2px, transparent 6px);
      }}
      .fog-band {{
        position: absolute; left: -200px; right: -200px; bottom: 0; height: 600px;
        background: radial-gradient(ellipse at 50% 85%, rgba(15, 23, 42, 0.78) 0%, rgba(4, 5, 7, 0) 75%);
        z-index: 16; pointer-events: none;
      }}
      .vignette {{
        position: absolute; inset: 0; pointer-events: none; z-index: 20;
        background: radial-gradient(circle at 50% 45%, rgba(0,0,0,0.02) 28%, rgba(0,0,0,0.84) 100%);
      }}
      #lightning {{ position: absolute; inset: 0; background: #e0f2fe; opacity: 0; pointer-events: none; z-index: 26; }}
      #red-flash {{ position: absolute; inset: 0; background: #dc2626; opacity: 0; mix-blend-mode: screen; pointer-events: none; z-index: 27; }}
      .hud {{
        position: absolute; top: 54px; left: 48px; right: 48px;
        display: flex; justify-content: space-between; align-items: center;
        color: #f8fafc; font-size: 28px; font-weight: 800; letter-spacing: 2px;
        text-shadow: 0 2px 10px rgba(0,0,0,0.95); z-index: 30;
      }}
      .rec-wrap {{ display: flex; align-items: center; gap: 12px; }}
      .rec-dot {{ width: 16px; height: 16px; border-radius: 50%; background: #ff2e2e; box-shadow: 0 0 14px #ff2e2e; }}
      .cap-page {{ position: absolute; left: 54px; right: 54px; bottom: {cap_bottom}px; z-index: 40; pointer-events: none; display: flex; justify-content: center; }}
      .cap-inner {{
        display: inline-flex; flex-wrap: wrap; justify-content: center; align-items: center; gap: 10px 15px; text-align: center;
        background: rgba(6, 8, 14, 0.58); border: 1px solid rgba(255, 255, 255, 0.14);
        border-radius: 18px; padding: 12px 24px; box-shadow: 0 10px 28px rgba(0,0,0,0.65);
      }}
      .cap-word {{
        display: inline-block; font-size: 56px; font-weight: 900; line-height: 1.15;
        text-transform: uppercase; color: #ffffff;
        text-shadow: 0 4px 0 #000, -3px -3px 0 #000, 3px -3px 0 #000, -3px 3px 0 #000, 3px 3px 0 #000, 0 8px 20px rgba(0,0,0,0.95);
      }}
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{total_dur}" data-width="{width}" data-height="{height}">
      <audio id="master-vo" class="clip" data-start="0" data-duration="{total_dur}" src="assets/{html.escape(master_audio.name)}"></audio>

{chr(10).join(beat_divs)}

      <svg class="fx-layer clip" data-start="0" data-duration="{total_dur}" data-track-index="1" viewBox="0 0 {width} {height}" xmlns="http://www.w3.org/2000/svg">
        <defs>
          <radialGradient id="sweepCone" cx="15%" cy="65%" r="85%">
            <stop offset="0%" stop-color="rgba(254, 240, 138, 0.20)" />
            <stop offset="55%" stop-color="rgba(253, 224, 71, 0.06)" />
            <stop offset="100%" stop-color="rgba(253, 224, 71, 0)" />
          </radialGradient>
        </defs>
        <g id="torch-sweep" opacity="0" transform-origin="260 1200">
          <polygon points="260,1200 {width},480 {width},1450" fill="url(#sweepCone)" />
        </g>
        <g id="particles-layer">
{particles}
        </g>
      </svg>

      <div id="fog-band" class="fog-band clip" data-start="0" data-duration="{total_dur}" data-track-index="2"></div>
      <div class="scanlines clip" data-start="0" data-duration="{total_dur}" data-track-index="3"></div>
      <div id="vignette" class="vignette clip" data-start="0" data-duration="{total_dur}" data-track-index="3"></div>
      <div id="lightning" class="clip" data-start="0" data-duration="{total_dur}" data-track-index="4"></div>
      <div id="red-flash" class="clip" data-start="0" data-duration="{total_dur}" data-track-index="4"></div>

      <div class="hud clip" data-start="0" data-duration="{total_dur}" data-track-index="5">
        <div class="rec-wrap"><div id="rec-dot" class="rec-dot"></div><span>REC</span></div>
        <span>LATENIGHT SCARES</span>
      </div>

{chr(10).join(cap_divs)}
    </div>

    <script>
      window.__timelines = window.__timelines || {{}};
      const tl = gsap.timeline({{ paused: true }});

      tl.set("#lightning", {{ opacity: 0 }}, 0);
      tl.set("#red-flash", {{ opacity: 0 }}, 0);
      tl.to("#rec-dot", {{ opacity: 0.2, duration: 0.5, repeat: {int(total_dur * 2)}, yoyo: true, ease: "steps(1)" }}, 0);
      tl.fromTo("#vignette", {{ opacity: 0.85 }}, {{ opacity: 1, duration: 1.6, repeat: {max(1, int(total_dur / 1.6))}, yoyo: true, ease: "sine.inOut" }}, 0);
      tl.fromTo("#fog-band", {{ x: -90 }}, {{ x: 90, duration: {total_dur}, ease: "sine.inOut" }}, 0);
      for (let i = 0; i < 28; i++) {{
        tl.to(`#dust-${{i}}`, {{
          y: -260 - (i % 5) * 60,
          x: (i % 2 === 0 ? 45 : -45),
          duration: {total_dur},
          ease: "none"
        }}, 0);
      }}
      tl.to("#torch-sweep", {{ opacity: 1, duration: 0.3, immediateRender: false }}, {sweep_start});
      tl.fromTo("#torch-sweep", {{ rotation: -16 }}, {{ rotation: 14, duration: {sweep_dur}, ease: "sine.inOut", immediateRender: false }}, {sweep_start});
      tl.to("#torch-sweep", {{ opacity: 0, duration: 0.2, immediateRender: false }}, {round(sweep_start + sweep_dur, 3)});

{chr(10).join(beat_js)}
{chr(10).join(cap_js)}

      window.__timelines["main"] = tl;
      tl.seek(0);
    </script>
  </body>
</html>
"""
    index_path = project_dir / "index.html"
    index_path.write_text(doc, encoding="utf-8")
    return index_path


def render_hyperframes_horror_video(
    beats: list[dict[str, Any]],
    beat_timings: list[dict[str, Any]],
    master_audio: Path,
    frame_paths: list[Path],
    work_dir: Path,
    out_mp4: Path,
    width: int = 1080,
    height: int = 1920,
    fps: int = 30,
    base_video: Path | None = None,
    include_captions: bool = True,
) -> bool:
    """Render a layered HyperFrames+GSAP+Whisper MP4; return False to allow FFmpeg fallback."""
    hf_bin = shutil.which("hyperframes")
    npx_bin = shutil.which("npx")
    if not hf_bin and not npx_bin:
        return False

    project_dir = work_dir / "_hyperframes"
    captions = extract_whisper_word_timestamps(master_audio, beats, beat_timings) if include_captions else []
    build_hyperframes_project(
        project_dir=project_dir,
        beats=beats,
        beat_timings=beat_timings,
        master_audio=master_audio,
        frame_paths=frame_paths,
        captions=captions,
        width=width,
        height=height,
        fps=fps,
        base_video=base_video,
        include_captions=include_captions,
    )

    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env.setdefault("HYPERFRAMES_FFMPEG_PATH", get_ffmpeg_exe())
    ffprobe = shutil.which("ffprobe")
    if ffprobe:
        env.setdefault("HYPERFRAMES_FFPROBE_PATH", ffprobe)

    cmd = (
        [hf_bin, "render", "-o", str(out_mp4.resolve())]
        if hf_bin
        else [npx_bin, "--yes", "hyperframes@0.10.62", "render", "-o", str(out_mp4.resolve())]
    )
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(project_dir),
            env=env,
            capture_output=True,
            text=True,
            timeout=600,
        )
        if proc.returncode == 0 and out_mp4.exists() and out_mp4.stat().st_size > 10_000:
            print(f"[hyperframes] Rendered layered animation -> {out_mp4.name}")
            return True
        print(f"[hyperframes] Render unavailable (rc={proc.returncode}); falling back to FFmpeg compositor.")
    except Exception as exc:
        print(f"[hyperframes] Render skipped ({exc}); falling back to FFmpeg compositor.")
    return False
