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

export const HorrorShort: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const currentMs = (frame / fps) * 1000;
  const words = data.words as WordItem[];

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
    <AbsoluteFill style={{ backgroundColor: "#040507" }}>
      {data.baseVideoSrc ? (
        <Video
          src={staticFile(data.baseVideoSrc)}
          muted
          style={{ width: "100%", height: "100%", objectFit: "cover" }}
        />
      ) : (
        (data.beats as BeatItem[]).map((beat) => (
          <Sequence
            key={beat.index}
            from={beat.startFrame}
            durationInFrames={beat.durationFrames}
          >
            <BeatLayer beat={beat} />
          </Sequence>
        ))
      )}

      {/* Atmospheric horror vignette */}
      <AbsoluteFill
        style={{
          background:
            "radial-gradient(circle at 50% 42%, rgba(0,0,0,0) 42%, rgba(2,4,8,0.72) 100%)",
          pointerEvents: "none",
        }}
      />

      {/* Whisper-aligned kinetic Hinglish captions */}
      {data.includeCaptions && chunk.length > 0 ? (
        <AbsoluteFill
          style={{
            justifyContent: "flex-end",
            alignItems: "center",
            paddingBottom: "19%",
            pointerEvents: "none",
          }}
        >
          <div
            style={{
              display: "flex",
              flexWrap: "wrap",
              justifyContent: "center",
              gap: "12px",
              padding: "12px 26px",
              borderRadius: "14px",
              backgroundColor: "rgba(5, 7, 11, 0.72)",
              boxShadow: "0 10px 28px rgba(0, 0, 0, 0.55)",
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
                    fontSize: isActive ? 54 : 48,
                    letterSpacing: "0.5px",
                    textTransform: "uppercase",
                    color: isActive ? "#FFE066" : "#F8FAFC",
                    textShadow: "0 4px 14px rgba(0,0,0,0.95)",
                    transform: isActive ? "scale(1.06)" : "scale(1)",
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
        frame_src = frame_paths[min(idx, len(frame_paths) - 1)]
        frame_dest = public_frames / f"beat_{idx:02d}{frame_src.suffix or '.png'}"
        shutil.copy2(frame_src, frame_dest)

        start_s = float(bt["start"])
        end_s = float(bt["end"])
        start_frame = int(round(start_s * fps))
        end_frame = max(start_frame + 1, int(round(end_s * fps)))
        dur_frames = end_frame - start_frame
        total_frames = max(total_frames, end_frame)
        beat_items.append(
            {
                "index": idx,
                "src": f"frames/{frame_dest.name}",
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
            timeout=420,
        )
        if proc.returncode == 0 and out_abs.exists() and out_abs.stat().st_size > 100_000:
            print(f"[remotion] Rendered layered animation -> {out_abs.name}")
            return True
        err_tail = (proc.stderr or proc.stdout or "")[-260:].strip()
        print(f"[remotion] Render unavailable (rc={proc.returncode}): {err_tail}; falling back.")
    except Exception as exc:
        print(f"[remotion] Render skipped ({exc}); falling back.")
    return False
