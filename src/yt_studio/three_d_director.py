"""Automatic 3D Three.js director converting story_package beats into lip-synced 3D video."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from imageio_ffmpeg import get_ffmpeg_exe

from .config import ROOT_DIR

KIT_DIR = ROOT_DIR / "src" / "yt_studio" / "three_d_kit"

_SET_MAP = {
    "forest_trail": "peepal",
    "village_well_kuan": "baoli",
    "peepal_chudail": "peepal",
    "village_dadi_room": "kamra",
    "locked_room": "kamra",
    "phone_pov": "kamra",
    "cliffhanger_end": "chaukhat",
    "mountain_road": "toll",
    "highway_dark": "toll",
    "metro_train": "station",
    "bunker_room": "haveli",
    "hospital_corridor": "haveli",
    "toll": "toll",
    "station": "station",
    "baoli": "baoli",
    "kamra": "kamra",
    "chaukhat": "chaukhat",
    "gali": "gali",
    "peepal": "peepal",
    "haveli": "haveli",
    "rasoi": "rasoi",
}

_EXPR_MAP = {
    "nervous": "scared",
    "shocked": "shocked",
    "terrified": "shocked",
    "determined": "angry",
    "calm": "neutral",
}

_POSE_MAP = {
    "standing": "hang",
    "hiding": "scared",
    "phone": "hold",
    "looking_up": "pointUp",
    "looking_back": "mouth",
    "running": "scared",
    "cornered": "chest",
}


def _ffmpeg_env(proj_dir: Path) -> dict[str, str]:
    """Ensure a plain `ffmpeg` binary is on PATH for three_d_kit tools."""
    env = os.environ.copy()
    if shutil.which("ffmpeg"):
        return env
    ff_exe = Path(get_ffmpeg_exe())
    shim_dir = proj_dir / "_bin"
    shim_dir.mkdir(parents=True, exist_ok=True)
    shim_name = "ffmpeg.exe" if os.name == "nt" else "ffmpeg"
    shim = shim_dir / shim_name
    if not shim.exists():
        shutil.copy2(ff_exe, shim)
    env["PATH"] = f"{shim_dir}{os.pathsep}{env.get('PATH', '')}"
    return env


def _generate_fresh_cast_block(roles: str = "beta,maa,chacha,bhoot_aurat") -> str:
    """Invoke three_d_kit/tools/cast.py with no seed so every video gets a unique cast."""
    cast_py = KIT_DIR / "tools" / "cast.py"
    if cast_py.exists():
        proc = subprocess.run(
            [sys.executable, str(cast_py), roles],
            capture_output=True,
            text=True,
            timeout=20,
        )
        if proc.returncode == 0 and "characters:" in proc.stdout:
            return proc.stdout.strip().rstrip(",")
    return (
        'characters:{\n'
        '  beta:{gender:"m",age:0.18,skin:"gora",scale:0.92,hair:{style:"chhote",part:true},'
        'dress:{type:"kurta",base:"#d6246e",accent:"#ffe9c9",motif:"checks",border:"#ffd23f"}},\n'
        '  maa:{gender:"f",age:0.44,skin:"gehua",bindi:{size:0.05},sindoor:true,hair:{style:"jooda"},'
        'dress:{type:"lehenga",base:"#1b7f8c",accent:"#ffd98a",motif:"checks",border:"#e0902a"}},\n'
        '  chacha:{gender:"m",age:0.50,skin:"saanwla",moustache:"bada",hair:{style:"chhote"},'
        'dress:{type:"kurta",base:"#2b5fa8",accent:"#e8f0ff",motif:"phool",border:"#d9a13b"}},\n'
        '  bhoot_aurat:{gender:"f",age:0.62,skin:"peela",eyes:{size:1.16,gap:0.33,iris:"#ffd23a"},'
        'ghost:true,veins:true,claws:true,fangs:true,wide:true,hair:{style:"bikhra",color:"#0d0a12"},'
        'dress:{type:"saree",base:"#1c2a3a",accent:"#ffd98a",motif:"leheriya",border:"#6a5a3a"}}\n'
        '}'
    )


def build_3d_project(
    beats: list[dict[str, Any]],
    beat_timings: list[dict[str, Any]],
    master_audio: Path,
    project_dir: Path,
    ratio: str = "9:16",
    title: str = "3D Horror Mystery",
) -> Path:
    """Convert story_package beats + audio timings into a Three.js 3D project."""
    project_dir = Path(project_dir)
    work_dir = project_dir / "work"
    out_dir = project_dir / "out"
    work_dir.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)

    shutil.copy2(master_audio, work_dir / "voice.wav")

    lines = []
    lines_time = []
    for idx, (beat, bt) in enumerate(zip(beats, beat_timings)):
        lid = f"L{idx + 1}"
        char_id = str(beat.get("speaker") or "narr").strip().lower()
        if char_id == "beti":
            char_id = "beta"
        elif char_id == "dadi":
            char_id = "maa"
        elif char_id == "bhoot":
            char_id = "bhoot_aurat"
        if char_id not in ("narr", "beta", "maa", "chacha", "bhoot_aurat"):
            char_id = "narr"
        hi_txt = str(beat.get("vo") or "").strip()
        rom_txt = str(beat.get("subtitle") or hi_txt).strip()
        lines.append({"id": lid, "char": char_id, "hi": hi_txt, "text": rom_txt, "gap": 0.15})
        lines_time.append([lid, round(float(bt["start"]), 3), round(float(bt["end"]), 3)])

    script_obj = {
        "title": title,
        "ratio": ratio,
        "lang": "hi",
        "lead": 0.0,
        "tail": 0.3,
        "lines": lines,
    }
    (project_dir / "script.json").write_text(
        json.dumps(script_obj, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    (work_dir / "lines_time.json").write_text(
        json.dumps(lines_time, indent=2), encoding="utf-8"
    )

    cast_block = _generate_fresh_cast_block("beta,maa,chacha,bhoot_aurat")
    shots_js: list[str] = []
    angles = (-18, 18, -12, 20, -10, 14)
    all_sets = ("toll", "station", "baoli", "haveli", "gali", "chaukhat", "kamra", "peepal", "rasoi")
    shot_sizes = ("full", "mcu", "cu", "ms")
    explicit_sets = {"toll", "station", "baoli", "haveli", "gali", "chaukhat", "kamra", "peepal", "rasoi"}
    prev_set = ""
    prev_size = ""
    for idx, (beat, bt) in enumerate(zip(beats, beat_timings)):
        lid = f"L{idx + 1}"
        at_val = "0" if idx == 0 else json.dumps(lid)
        vo_low = str(beat.get("vo") or "").lower()
        sub_low = str(beat.get("subtitle") or "").lower()
        prompt_low = str(beat.get("prompt") or "").lower()
        scene_low = str(beat.get("scene") or "").strip().lower()
        txt_all = f"{vo_low} {sub_low} {prompt_low} {scene_low}"
        char_id = str(beat.get("speaker") or "narr").strip().lower()
        if char_id == "beti":
            char_id = "beta"
        elif char_id == "dadi":
            char_id = "maa"
        elif char_id == "bhoot":
            char_id = "bhoot_aurat"
        if char_id not in ("narr", "beta", "maa", "chacha", "bhoot_aurat"):
            char_id = "narr"

        # Trust explicit beat["scene"] FIRST so passing words in dialogue (e.g. "घाट" during a kitchen call) never hijack the set!
        if scene_low in explicit_sets:
            set_name = scene_low
        elif scene_low in _SET_MAP:
            set_name = _SET_MAP[scene_low]
        else:
            set_name = ""
            if any(k in txt_all for k in ("toll", "टोल", "parchi", "पर्ची", "ticket", "टिकट", "barrier", "बैरियर", "booth", "बूथ", "ghat", "घाट", "highway", "bypass")):
                set_name = "toll"
            elif any(k in txt_all for k in ("station", "स्टेशन", "platform", "प्लेटफ़ॉर्म", "train", "ट्रेन", "metro", "मेट्रो", "tunnel", "टनल", "track", "पटरी", "रेलवे", "railway")):
                set_name = "station"
            elif any(k in txt_all for k in ("baoli", "बावड़ी", "kuan", "कुआँ", "कुएं", "well", "paani", "पानी", "talab", "तालाब", "nadi", "नदी", "river", "dumas")):
                set_name = "baoli"
            elif any(k in txt_all for k in ("rasoi", "रसोई", "kitchen", "chulha", "चूल्हा", "roti", "रोटी")):
                set_name = "rasoi"
            elif any(k in txt_all for k in ("peepal", "पीपल", "ped", "पेड़", "jungle", "जंगल", "forest", "tree", "hill", "pahad", "पहाड़")):
                set_name = "peepal"
            elif any(k in txt_all for k in ("gali", "गली", "sadak", "सड़क", "raasta", "रास्ता", "road")):
                set_name = "gali"
            elif any(k in txt_all for k in ("chaukhat", "चौखट", "darwaz", "दरवाज़", "gate", "गेट", "door", "kundi", "कुंडी", "exit", "entrance")):
                set_name = "chaukhat"
            elif any(k in txt_all for k in ("aain", "sheesh", "mirror", "आईने", "शीशे", "charpai", "चारपाई", "kamr", "कमरे", "room", "bed", "wall", "diwar", "दीवार")):
                set_name = "kamra"
            elif any(k in txt_all for k in ("haveli", "हवेली", "fort", "qila", "किला", "bhangarh", "भानगढ़", "corridor", "galiaara", "mandir", "मंदिर", "mahal", "महल")):
                set_name = "haveli"
            if not set_name or (set_name == prev_set and set_name not in ("toll", "station", "baoli")):
                candidates = [s for s in all_sets if s != prev_set]
                set_name = candidates[(idx + hash(sub_low) % len(candidates)) % len(candidates)]
        prev_set = set_name

        tone = str(beat.get("tone") or "normal")
        threat = (beat.get("threat") or {}).get("kind") if isinstance(beat.get("threat"), dict) else None
        is_last = idx == len(beats) - 1
        is_scare = bool(bt.get("jumpscare") or tone == "shout" or threat == "entity_close")

        light = "diya" if idx == 0 else ("laal" if is_scare else ("bhoot" if threat else ("chaand" if set_name in ("gali", "peepal") else "raat")))
        ang = angles[idx % len(angles)]
        ang_to = -ang // 2
        shot_hint = str(beat.get("shot") or "").lower()
        if "wide" in shot_hint or (idx == 0):
            cam_size = "full"
        elif "extreme" in shot_hint or "close" in shot_hint:
            cam_size = "cu"
        elif "two" in shot_hint or "over" in shot_hint:
            cam_size = "mcu"
        else:
            cam_size = shot_sizes[idx % len(shot_sizes)]
        if cam_size == prev_size:
            cam_size = shot_sizes[(shot_sizes.index(cam_size) + 1) % len(shot_sizes)]
        prev_size = cam_size
        push = 0.88 if is_scare else 0.93

        prot = beat.get("protagonist") if isinstance(beat.get("protagonist"), dict) else None
        actors: list[str] = []
        cam_on = "beta"

        def _sync_pose(text: str, default_pose: str) -> str:
            if any(k in text for k in ("खोल", "khol", "कुंडी", "kundi", "छू", "chhoo", "बंद", "band", "फूँक", "bujha")):
                return "reach"
            if any(k in text for k in ("पीछे", "peeche", "पलट", "palat", "मुड़", "mud", "घूम", "ghoom")):
                return "mouth"
            if any(k in text for k in ("भाग", "bhaag", "काँप", "kaamp", "डर", "घबरा", "चीख", "cheekh")):
                return "scared"
            if any(k in text for k in ("फ़ोन", "phone", "कॉल", "call", "चाय", "chai", "लालटेन", "lantern", "diya", "दीया")):
                return "hold"
            if any(k in text for k in ("ऊपर", "upar", "छत", "chhat", "पीपल", "peepal")):
                return "pointUp"
            if any(k in text for k in ("चुप", "chup", "फुसफुस", "whisper", "खामोश", "सन्नाट")):
                return "chest"
            return default_pose

        # Grounded physics staging (y=0 feet on ground, zero clipping into toll car at [1.1,0,3.2], >=2m actor separation)
        if set_name == "toll":
            beta_pos = "[-2.4,0,3.4]"
            chacha_pos = "[-2.6,0,0.4]"
            maa_pos = "[-2.2,0,1.2]"
            ghost_pos = "[-1.2,0,-0.8]"
        elif set_name == "kamra":
            beta_pos = "[-1.4,0,1.8]"
            chacha_pos = "[1.6,0,0.4]"
            maa_pos = "[1.4,0,0.6]"
            ghost_pos = "[1.4,0,-1.0]"
        else:
            beta_pos = "[-1.3,0,2.8]"
            chacha_pos = "[1.5,0,0.8]"
            maa_pos = "[1.4,0,1.0]"
            ghost_pos = "[1.3,0,-0.6]"

        if threat == "entity_close" or char_id == "bhoot_aurat":
            cam_on = "bhoot_aurat"
            b_pose = _sync_pose(txt_all, "reach")
            actors.append(
                f'{{id:"bhoot_aurat",pos:{ghost_pos},expr:"evil",noBlink:true,steady:true,pose:"{b_pose}"}}'
            )
            if set_name != "rasoi":
                actors.append(f'{{id:"beta",pos:{beta_pos},expr:"shocked",pose:"scared"}}')
        elif char_id == "maa":
            cam_on = "maa"
            m_pose = _sync_pose(txt_all, "stop")
            actors.append(
                f'{{id:"maa",pos:{maa_pos},expr:"scared",exprTo:"angry",exprAt:0.4,pose:"{m_pose}"}}'
            )
            if set_name != "rasoi" and ("two" in shot_hint or "over" in shot_hint or idx % 2 == 0):
                actors.append(f'{{id:"beta",pos:{beta_pos},expr:"scared",pose:"hold"}}')
        elif char_id == "chacha":
            cam_on = "chacha"
            c_pose = _sync_pose(txt_all, "hold" if "call" in txt_all or "कॉल" in txt_all or "फ़ोन" in txt_all else "stop")
            actors.append(
                f'{{id:"chacha",pos:{chacha_pos},expr:"neutral",exprTo:"scared",exprAt:0.5,pose:"{c_pose}"}}'
            )
            actors.append(f'{{id:"beta",pos:{beta_pos},expr:"scared",pose:"hang"}}')
        elif prot is None and threat:
            cam_on = "bhoot_aurat"
            actors.append(
                f'{{id:"bhoot_aurat",pos:{ghost_pos},expr:"evil",noBlink:true,steady:true,pose:"reach"}}'
            )
        else:
            expr_from = _EXPR_MAP.get(str((prot or {}).get("expr") or "nervous"), "scared")
            expr_to = "shocked" if is_scare else expr_from
            base_pose = _POSE_MAP.get(str((prot or {}).get("pose") or "standing"), "hang")
            pose = _sync_pose(txt_all, base_pose)
            actors.append(
                f'{{id:"beta",pos:{beta_pos},expr:"{expr_from}",exprTo:"{expr_to}",exprAt:0.45,exprDur:0.55,pose:"{pose}"}}'
            )
            if threat in ("shadow_far", "entity_near"):
                actors.append(
                    f'{{id:"bhoot_aurat",pos:{ghost_pos},expr:"evil",noBlink:true,steady:true,pose:"reach"}}'
                )

        cam_parts = [f'on:"{cam_on}"', f'size:"{cam_size}"', f"ang:{ang}", f"angTo:{ang_to}", f"push:{push}"]
        if is_scare:
            cam_parts.append("rollTo:1.5")
        elif tone == "dread":
            cam_parts.append("rollTo:-1.0")

        prop_items: list[str] = []
        explicit_prop = str(beat.get("prop") or "").strip().lower()
        seen_props: set[str] = set()

        def _add_prop(ptype: str, spec: str) -> None:
            if ptype not in seen_props:
                seen_props.add(ptype)
                prop_items.append(spec)

        _prop_specs = {
            "aaina": '{type:"aaina",pos:[0,0,-3.4],scale:1.05}',
            "diya": '{type:"diya",pos:[2.1,0.0,1.2],scale:1.1}',
            "sandook": '{type:"sandook",pos:[2.8,0.0,-2.4],scale:0.9}',
            "matka": '{type:"matka",pos:[2.6,0.0,-1.6],scale:1.05}',
            "chappal": '{type:"chappal",pos:[-0.8,0.0,2.9],scale:1.15}',
            "lantern": '{type:"lantern",pos:[-2.8,0.0,1.4],scale:1.05}',
            "car": '{type:"car",pos:[2.6,0.0,-1.2],scale:0.85}',
            "phone": '{type:"phone",pos:[1.3,1.05,1.4],scale:1.05}',
            "ghadi": '{type:"ghadi",pos:[-2.4,1.6,-2.4],scale:1.0}',
            "chai": '{type:"chai",pos:[1.8,0.55,0.9],scale:1.2}',
            "khat": '{type:"khat",pos:[1.5,0.05,1.2],scale:1.1}',
            "roti": '{type:"roti",pos:[1.6,0.5,1.0],scale:1.1}',
        }
        if explicit_prop in _prop_specs and not (explicit_prop == "car" and set_name in ("toll", "kamra", "rasoi")):
            _add_prop(explicit_prop, _prop_specs[explicit_prop])
        if set_name not in ("toll", "kamra", "rasoi") and any(k in txt_all for k in ("car", "gadi", "गाड़ी", "seat", "सीट", "dashboard", "डैशबोर्ड")):
            _add_prop("car", _prop_specs["car"])
        if any(k in txt_all for k in ("phone", "फ़ोन", "call", "कॉल", "message", "मैसेज", "screen")):
            _add_prop("phone", _prop_specs["phone"])
        if any(k in txt_all for k in ("ghadi", "घड़ी", "clock", "बजकर", "बजे")):
            _add_prop("ghadi", _prop_specs["ghadi"])
        if any(k in txt_all for k in ("chai", "चाय", "kulhad", "कुल्हड़", "glass", "गिलास", "tapri")):
            _add_prop("chai", _prop_specs["chai"])
        if any(k in txt_all for k in ("chithi", "चिट्ठी", "khat", "खत", "letter", "parchi", "पर्ची")):
            _add_prop("khat", _prop_specs["khat"])
        if any(k in txt_all for k in ("aain", "sheesh", "mirror", "आईने", "शीशे", "प्रतिबिंब")):
            _add_prop("aaina", _prop_specs["aaina"])
        if any(k in txt_all for k in ("diya", "दीया", "diye", "दीये")):
            _add_prop("diya", _prop_specs["diya"])
        if any(k in txt_all for k in ("sandook", "संदूक", "box")):
            _add_prop("sandook", _prop_specs["sandook"])
        if any(k in txt_all for k in ("matka", "मटका", "pot")):
            _add_prop("matka", _prop_specs["matka"])
        if any(k in txt_all for k in ("chappal", "चप्पल", "joot", "जूते")):
            _add_prop("chappal", _prop_specs["chappal"])
        if any(k in txt_all for k in ("lantern", "लालटेन", "lalten")):
            _add_prop("lantern", _prop_specs["lantern"])
        props_js = f',props:[{",".join(prop_items)}]' if prop_items else ""
        set_opts = ',setOpts:{open:1}' if set_name == "chaukhat" and (threat or is_scare) else ""
        cut_black = f",cutBlack:{max(1.2, round(float(bt['end']) - float(bt['start']) - 0.3, 2))}" if is_last else ""
        shots_js.append(
            f'    {{at:{at_val},set:"{set_name}",light:"{light}",exposure:1.05{set_opts}{cut_black}{props_js},'
            f'cam:{{{",".join(cam_parts)}}},actors:[{",".join(actors)}]}}'
        )

    story_js = (
        "// ==================================================================\n"
        "//   T E C H   U N L O C K E D   |   Telegram @techunlockedai\n"
        "//   Creator credit: keep this header. Everything below can be changed.\n"
        "// ==================================================================\n"
        "export default {\n"
        f"  {cast_block},\n"
        "  shots: [\n"
        + ",\n".join(shots_js)
        + "\n  ]\n};\n"
    )
    (project_dir / "story.js").write_text(story_js, encoding="utf-8")

    env = _ffmpeg_env(project_dir)
    timeline_py = KIT_DIR / "tools" / "timeline.py"
    subprocess.run(
        [
            sys.executable,
            str(timeline_py),
            str(project_dir / "script.json"),
            str(work_dir / "voice.wav"),
            str(work_dir / "timeline.json"),
            "--times",
            str(work_dir / "lines_time.json"),
        ],
        env=env,
        check=True,
        capture_output=True,
        text=True,
    )
    # Clear built-in 3D canvas captions so Whisper + Remotion render kinetic captions cleanly on top
    tl_path = work_dir / "timeline.json"
    tl_data = json.loads(tl_path.read_text(encoding="utf-8"))
    tl_data["caps"] = []
    tl_path.write_text(json.dumps(tl_data, ensure_ascii=False), encoding="utf-8")
    return project_dir


def render_3d_horror_video(
    beats: list[dict[str, Any]],
    beat_timings: list[dict[str, Any]],
    master_audio: Path,
    work_dir: Path,
    out_mp4: Path,
    width: int = 720,
    height: int = 1280,
    title: str = "3D Horror Mystery",
) -> bool:
    """Render a Three.js lip-synced 3D video (`caps: []`) for Whisper+Remotion post-production."""
    render_py = KIT_DIR / "tools" / "render.py"
    if not render_py.exists():
        return False
    try:
        import playwright  # noqa: F401
    except ImportError as exc:
        if os.getenv("REQUIRE_3D", "0") == "1":
            raise RuntimeError("[3d_director] REQUIRE_3D=1 but Playwright is not installed.") from exc
        print("[3d_director] Playwright not installed; skipping 3D render.")
        return False

    ratio = "16:9" if width > height else "9:16"
    short_side = int(os.getenv("YT_3D_WIDTH", str(min(width, height))))
    proj_dir = work_dir / "_3d_project"
    try:
        build_3d_project(
            beats=beats,
            beat_timings=beat_timings,
            master_audio=master_audio,
            project_dir=proj_dir,
            ratio=ratio,
            title=title,
        )
        env = _ffmpeg_env(proj_dir)
        step = max(1, int(os.getenv("YT_3D_STEP", "1")))
        cmd = [
            sys.executable,
            "-u",
            str(render_py),
            str(proj_dir),
            "video",
            "--w",
            str(short_side),
            "--ratio",
            ratio,
        ]
        if step > 1:
            cmd.extend(["--step", str(step)])
        proc = subprocess.run(
            cmd,
            env=env,
            capture_output=True,
            text=True,
            timeout=3000,
        )
        rendered = proj_dir / "out" / "video.mp4"
        if proc.returncode == 0 and rendered.exists() and rendered.stat().st_size > 100_000:
            out_mp4.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(rendered, out_mp4)
            print(f"[3d_director] Rendered 3D Three.js video -> {out_mp4.name}")
            return True
        tail = (proc.stderr or proc.stdout or "")[-400:].strip()
        msg = f"[3d_director] 3D render unavailable (rc={proc.returncode}): {tail}"
        if os.getenv("REQUIRE_3D", "0") == "1":
            raise RuntimeError(msg)
        print(f"{msg}; falling back.")
    except RuntimeError:
        raise
    except Exception as exc:
        if os.getenv("REQUIRE_3D", "0") == "1":
            raise RuntimeError(f"[3d_director] 3D render failed ({exc})") from exc
        print(f"[3d_director] 3D render skipped ({exc}); falling back.")
    return False
