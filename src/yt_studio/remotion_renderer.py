"""Remotion React + Whisper-aligned kinetic caption renderer for horror Shorts."""
from __future__ import annotations

import json
import math
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

from .config import ROOT_DIR
from .hyperframes_renderer import extract_whisper_word_timestamps


_INDEX_TS = """import { registerRoot } from "remotion";
import { RemotionRoot } from "./Root";

registerRoot(RemotionRoot);
"""

_ROOT_TSX = """import React from "react";
import { Composition } from "remotion";
import { HorrorShort } from "./HorrorShort";
import data from "./data.json";

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="HorrorShort"
      component={HorrorShort}
      durationInFrames={data.durationInFrames}
      fps={data.fps}
      width={data.width}
      height={data.height}
    />
  );
};
"""

_HORROR_SHORT_TSX = """import React from "react";
import {
  AbsoluteFill,
  Audio,
  Img,
  Sequence,
  Video,
  interpolate,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import data from "./data.json";

type BeatItem = {
  index: number;
  src: string;
  startFrame: number;
  durationFrames: number;
  camera: string;
  tone: string;
  sfx: string | null;
};

type WordItem = {
  text: string;
  startMs: number;
  endMs: number;
};

const BeatLayer: React.FC<{ beat: BeatItem }> = ({ beat }) => {
  const frame = useCurrentFrame();
  const dur = Math.max(1, beat.durationFrames);
  const p = Math.min(1, Math.max(0, frame / dur));

  let scale = interpolate(p, [0, 1], [1.0, 1.08]);
  let tx = 0;
  let ty = 0;

  if (beat.camera === "zoom_out") {
    scale = interpolate(p, [0, 1], [1.1, 1.01]);
  } else if (beat.camera === "pan_left") {
    scale = 1.08;
    tx = interpolate(p, [0, 1], [18, -18]);
  } else if (beat.camera === "pan_right") {
    scale = 1.08;
    tx = interpolate(p, [0, 1], [-18, 18]);
  } else if (beat.camera === "shake" || beat.camera === "pulse") {
    scale = interpolate(p, [0, 0.25, 1], [1.12, 1.06, 1.09]);
    tx = Math.sin(frame * 1.4) * (beat.camera === "shake" ? 6 : 2);
    ty = Math.cos(frame * 1.1) * (beat.camera === "shake" ? 4 : 1.5);
  }

  const opacity =
    beat.index === 0
      ? 1
      : interpolate(frame, [0, 4], [0.2, 1], { extrapolateRight: "clamp" });

  const isScare = beat.tone === "shout" || beat.sfx === "shriek" || beat.sfx === "slam";
  const flashOpacity = isScare
    ? interpolate(frame, [0, 3, 10], [0.32, 0.14, 0], { extrapolateRight: "clamp" })
    : 0;

  return (
    <AbsoluteFill style={{ opacity }}>
      <Img
        src={staticFile(beat.src)}
        style={{
          width: "100%",
          height: "100%",
          objectFit: "cover",
          transform: `translate(${tx}px, ${ty}px) scale(${scale})`,
          filter: "contrast(1.06) saturate(0.92)",
        }}
      />
      {flashOpacity > 0 ? (
        <AbsoluteFill
          style={{
            backgroundColor: `rgba(190, 18, 18, ${flashOpacity})`,
          }}
        />
      ) : null}
    </AbsoluteFill>
  );
};

const PARTICLES = Array.from({ length: 18 }, (_, i) => ({
  x: (i * 53 + 17) % 100,
  speed: 0.35 + (i % 5) * 0.14,
  size: 2.5 + (i % 4) * 1.6,
  phase: i * 1.7,
}));

export const HorrorShort: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const currentMs = t * 1000;
  const words = data.words as WordItem[];
  const beats = data.beats as BeatItem[];

  let inScare = false;
  let shock = 0;
  for (const b of beats) {
    const isScareBeat = b.tone === "shout" || b.sfx === "shriek" || b.sfx === "sting" || b.sfx === "slam";
    if (isScareBeat && frame >= b.startFrame && frame <= b.startFrame + b.durationFrames) {
      inScare = true;
      const dt = (frame - b.startFrame) / fps;
      if (dt >= 0 && dt < 0.38) {
        shock = Math.max(shock, interpolate(dt, [0, 0.05, 0.38], [1, 0.65, 0]));
      }
    }
  }
  const shakeX = shock > 0 ? Math.sin(frame * 2.8) * 10 * shock : 0;
  const shakeY = shock > 0 ? Math.cos(frame * 2.3) * 6 * shock : 0;
  const zoom = 1 + shock * 0.04;
  const flicker = 0.97 + 0.025 * Math.sin(t * 17.3) * Math.sin(t * 6.7) - (shock > 0.3 ? 0.06 : 0);
  const vigAlpha = 0.42 + 0.08 * Math.sin(t * 1.8) + (inScare ? 0.08 : 0);
  const mistX = Math.sin(t * 0.25) * 60;
  const recBlink = Math.floor(t * 2) % 2 === 0;

  let activeIdx = -1;
  for (let i = 0; i < words.length; i++) {
    if (currentMs >= words[i].startMs && currentMs <= words[i].endMs + 120) {
      activeIdx = i;
      break;
    }
  }
  const chunkStart = activeIdx >= 0 ? Math.floor(activeIdx / 3) * 3 : -1;
  const chunk = chunkStart >= 0 ? words.slice(chunkStart, chunkStart + 3) : [];

  return (
    <AbsoluteFill style={{ backgroundColor: "#020306", overflow: "hidden" }}>
      <AbsoluteFill style={{ transform: `translate(${shakeX}px, ${shakeY}px) scale(${zoom})`, opacity: flicker }}>
        {data.baseVideoSrc ? (
          <Video
            src={staticFile(data.baseVideoSrc)}
            muted
            style={{ width: "100%", height: "100%", objectFit: "cover", filter: "contrast(1.06) brightness(1.00) saturate(0.96)" }}
          />
        ) : (
          beats.map((beat) => (
            <Sequence
              key={beat.index}
              from={beat.startFrame}
              durationInFrames={beat.durationFrames}
            >
              <BeatLayer beat={beat} />
            </Sequence>
          ))
        )}
      </AbsoluteFill>

      {/* Crimson shock ghosting on scare beats */}
      {shock > 0.15 ? (
        <AbsoluteFill
          style={{
            background: "radial-gradient(circle at 50% 45%, rgba(220,20,20,0.08), rgba(180,0,0,0.42))",
            mixBlendMode: "screen",
            opacity: shock * 0.85,
            pointerEvents: "none",
          }}
        />
      ) : null}

      {/* Drifting bottom mist / fog */}
      <AbsoluteFill style={{ pointerEvents: "none", justifyContent: "flex-end" }}>
        <div
          style={{
            width: "140%",
            height: "36%",
            marginLeft: "-20%",
            transform: `translateX(${mistX}px)`,
            background:
              "radial-gradient(ellipse at 35% 80%, rgba(130,155,195,0.22) 0%, rgba(20,28,45,0) 65%), radial-gradient(ellipse at 70% 85%, rgba(120,140,180,0.18) 0%, rgba(10,14,26,0) 62%)",
          }}
        />
      </AbsoluteFill>

      {/* Floating dust / ember particles */}
      <AbsoluteFill style={{ pointerEvents: "none" }}>
        {PARTICLES.map((p, idx) => {
          const py = 100 - ((t * p.speed * 14 + p.phase * 12) % 115);
          const px = p.x + Math.sin(t * 0.9 + p.phase) * 2.5;
          const op = 0.25 + 0.25 * Math.sin(t * 2.1 + p.phase);
          return (
            <div
              key={idx}
              style={{
                position: "absolute",
                left: `${px}%`,
                top: `${py}%`,
                width: p.size,
                height: p.size,
                borderRadius: "50%",
                backgroundColor: inScare ? "#ff6b4a" : "#d8e6ff",
                opacity: op,
                boxShadow: inScare ? "0 0 8px rgba(255,60,30,0.8)" : "0 0 6px rgba(200,220,255,0.6)",
              }}
            />
          );
        })}
      </AbsoluteFill>

      {/* Deep breathing horror vignette */}
      <AbsoluteFill
        style={{
          background: `radial-gradient(circle at 50% 42%, rgba(0,0,0,0) 48%, rgba(2,3,8,${vigAlpha}) 100%)`,
          pointerEvents: "none",
        }}
      />

      {/* Subtle VHS scanlines & minimal horror REC HUD */}
      <AbsoluteFill
        style={{
          backgroundImage: "repeating-linear-gradient(to bottom, rgba(255,255,255,0.025) 0px, rgba(255,255,255,0.025) 1px, transparent 1px, transparent 4px)",
          pointerEvents: "none",
        }}
      />
      <AbsoluteFill style={{ pointerEvents: "none", padding: `${Math.round(data.width * 0.05)}px ${Math.round(data.width * 0.044)}px` }}>
        <div style={{ display: "flex", alignItems: "center", gap: 10, fontFamily: "monospace", fontSize: Math.round(data.width * 0.025), color: "rgba(235,240,255,0.70)", textShadow: "0 2px 8px rgba(0,0,0,0.9)" }}>
          <span style={{ width: Math.round(data.width * 0.014), height: Math.round(data.width * 0.014), borderRadius: "50%", backgroundColor: recBlink ? "#ff2a2a" : "rgba(255,42,42,0.25)", boxShadow: recBlink ? "0 0 10px #ff2a2a" : "none" }} />
          <span>REC</span>
        </div>
      </AbsoluteFill>

      {/* Whisper-aligned kinetic Hinglish captions */}
      {data.includeCaptions && chunk.length > 0 ? (
        <AbsoluteFill
          style={{
            justifyContent: "flex-end",
            alignItems: "center",
            paddingBottom: "18%",
            pointerEvents: "none",
          }}
        >
          <div
            style={{
              display: "flex",
              flexWrap: "wrap",
              justifyContent: "center",
              gap: `${Math.round(data.width * 0.014)}px`,
              padding: `${Math.round(data.width * 0.014)}px ${Math.round(data.width * 0.03)}px`,
              borderRadius: "14px",
              backgroundColor: "rgba(3, 5, 10, 0.78)",
              boxShadow: inScare ? "0 0 26px rgba(220,25,25,0.45)" : "0 10px 26px rgba(0, 0, 0, 0.7)",
              border: inScare ? "1px solid rgba(255,60,60,0.35)" : "1px solid rgba(255,255,255,0.08)",
              maxWidth: "88%",
            }}
          >
            {chunk.map((w, idx) => {
              const globalIdx = chunkStart + idx;
              const isActive = globalIdx === activeIdx;
              return (
                <span
                  key={`${globalIdx}-${w.text}`}
                  style={{
                    fontFamily: "DejaVu Sans, Arial Black, sans-serif",
                    fontWeight: 900,
                    fontSize: isActive ? Math.round(data.width * 0.052) : Math.round(data.width * 0.045),
                    letterSpacing: "0.4px",
                    textTransform: "uppercase",
                    color: isActive ? (inScare ? "#FF4B4B" : "#FFE066") : "#F5F7FF",
                    textShadow: isActive && inScare ? "0 0 18px rgba(255,40,40,0.9)" : "0 4px 12px rgba(0,0,0,0.95)",
                    transform: isActive ? "scale(1.07)" : "scale(1)",
                  }}
                >
                  {w.text}
                </span>
              );
            })}
          </div>
        </AbsoluteFill>
      ) : null}

      <Audio src={staticFile(data.audioSrc)} />
    </AbsoluteFill>
  );
};
"""


def build_remotion_project(
    project_dir: Path,
    beats: list[dict[str, Any]],
    beat_timings: list[dict[str, Any]],
    master_audio: Path,
    frame_paths: list[Path],
    width: int,
    height: int,
    fps: int = 30,
    include_captions: bool = True,
    base_video: Path | None = None,
) -> Path:
    """Write a self-contained Remotion composition project into `project_dir`."""
    project_dir = Path(project_dir)
    src_dir = project_dir / "src"
    public_frames = project_dir / "public" / "frames"
    public_audio = project_dir / "public" / "audio"
    public_video = project_dir / "public" / "video"
    src_dir.mkdir(parents=True, exist_ok=True)
    public_frames.mkdir(parents=True, exist_ok=True)
    public_audio.mkdir(parents=True, exist_ok=True)

    audio_dest = public_audio / "master_audio.wav"
    shutil.copy2(master_audio, audio_dest)
    base_video_src = ""
    if base_video and Path(base_video).exists():
        public_video.mkdir(parents=True, exist_ok=True)
        vid_dest = public_video / "hyperframes_scenes.mp4"
        shutil.copy2(base_video, vid_dest)
        base_video_src = "video/hyperframes_scenes.mp4"

    words = extract_whisper_word_timestamps(master_audio, beats, beat_timings)
    beat_items: list[dict[str, Any]] = []
    total_frames = 0
    for idx, bt in enumerate(beat_timings):
        meta = beats[idx] if idx < len(beats) else {}
        frame_src_rel = ""
        if frame_paths and not base_video_src:
            frame_src = frame_paths[min(idx, len(frame_paths) - 1)]
            frame_dest = public_frames / f"beat_{idx:02d}{frame_src.suffix or '.png'}"
            shutil.copy2(frame_src, frame_dest)
            frame_src_rel = f"frames/{frame_dest.name}"

        start_s = float(bt["start"])
        end_s = float(bt["end"])
        start_frame = int(round(start_s * fps))
        end_frame = max(start_frame + 1, int(round(end_s * fps)))
        dur_frames = end_frame - start_frame
        total_frames = max(total_frames, end_frame)
        beat_items.append(
            {
                "index": idx,
                "src": frame_src_rel,
                "startFrame": start_frame,
                "durationFrames": dur_frames,
                "camera": str(meta.get("camera") or "zoom_in"),
                "tone": str(meta.get("tone") or "normal"),
                "sfx": meta.get("sfx"),
            }
        )

    data_payload = {
        "width": int(width),
        "height": int(height),
        "fps": int(fps),
        "durationInFrames": max(1, int(math.ceil(total_frames))),
        "audioSrc": "audio/master_audio.wav",
        "baseVideoSrc": base_video_src,
        "includeCaptions": bool(include_captions),
        "beats": beat_items,
        "words": words if include_captions else [],
    }
    (src_dir / "data.json").write_text(
        json.dumps(data_payload, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    (src_dir / "index.ts").write_text(_INDEX_TS, encoding="utf-8")
    (src_dir / "Root.tsx").write_text(_ROOT_TSX, encoding="utf-8")
    (src_dir / "HorrorShort.tsx").write_text(_HORROR_SHORT_TSX, encoding="utf-8")
    return project_dir


def _remotion_cli_bin() -> Path | None:
    """Locate local remotion CLI installed in `remotion/node_modules/.bin`."""
    bin_dir = ROOT_DIR / "remotion" / "node_modules" / ".bin"
    for name in ("remotion.cmd", "remotion"):
        cand = bin_dir / name
        if cand.exists():
            return cand
    found = shutil.which("remotion")
    return Path(found) if found else None


def render_remotion_horror_video(
    beats: list[dict[str, Any]],
    beat_timings: list[dict[str, Any]],
    master_audio: Path,
    frame_paths: list[Path],
    work_dir: Path,
    out_mp4: Path,
    width: int,
    height: int,
    fps: int = 30,
    include_captions: bool = True,
    base_video: Path | None = None,
) -> bool:
    """Render a Remotion React + Whisper MP4; return False to allow HyperFrames/FFmpeg fallback."""
    cli_bin = _remotion_cli_bin()
    if cli_bin is None:
        return False
    project_dir = work_dir / "_remotion"
    try:
        build_remotion_project(
            project_dir=project_dir,
            beats=beats,
            beat_timings=beat_timings,
            master_audio=master_audio,
            frame_paths=frame_paths,
            width=width,
            height=height,
            fps=fps,
            include_captions=include_captions,
            base_video=base_video,
        )
        entry_file = (project_dir / "src" / "index.ts").resolve()
        out_abs = Path(out_mp4).resolve()
        env = os.environ.copy()
        remotion_nm = str((ROOT_DIR / "remotion" / "node_modules").resolve())
        env["NODE_PATH"] = (
            f"{remotion_nm}{os.pathsep}{env['NODE_PATH']}" if env.get("NODE_PATH") else remotion_nm
        )
        cmd = [
            str(cli_bin),
            "render",
            str(entry_file),
            "HorrorShort",
            str(out_abs),
            "--codec=h264",
            "--crf=18",
            "--overwrite",
        ]
        proc = subprocess.run(
            cmd,
            cwd=str(project_dir.resolve()),
            env=env,
            capture_output=True,
            text=True,
            timeout=900,
        )
        if proc.returncode == 0 and out_abs.exists() and out_abs.stat().st_size > 100_000:
            print(f"[remotion] Rendered layered animation -> {out_abs.name}")
            return True
        err_tail = (proc.stderr or proc.stdout or "")[-260:].strip()
        print(f"[remotion] Render unavailable (rc={proc.returncode}): {err_tail}; falling back.")
    except Exception as exc:
        print(f"[remotion] Render skipped ({exc}); falling back.")
    return False
