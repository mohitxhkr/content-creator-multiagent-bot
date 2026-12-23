"""Automated portrait continuity and per-line retakes for cloud episodes."""
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import re

from PIL import Image

from .config import ROOT_DIR
from .shot_direction import CARTOON_STYLE, shot_seed, shows_mascot
from .visual_review import review_batch


def enabled() -> bool:
    return os.getenv("YT_AUTO_ART_DIRECTION") == "1"


def identity(role: str, design: str) -> str:
    # A named wardrobe variant (ChintuSocks) keeps the same face as Chintu.
    name = design.split(",", 1)[0].strip()
    if name and role.casefold().startswith(name.casefold()):
        return name.casefold()
    return role.casefold()


def portrait_path(series: str, person: str) -> Path:
    scope = sha256(series.casefold().encode()).hexdigest()[:24]
    key = sha256(person.encode()).hexdigest()[:24]
    return ROOT_DIR / "output" / "series" / "portraits" / scope / f"{key}.png"


_ANATOMY_RE = re.compile(
    r"\b(anatomy error|three hands?|3 hands?|third hand|extra hands?|extra arms?|extra limbs?|"
    r"three arms?|3 arms?|broken anatomy|impossible pose|detached hand|mutated|"
    r"overlap(?:ping)?\s+(?:people|person|bod(?:y|ies)|figures?|heads?|silhouettes?)|"
    r"merged\s+(?:bod(?:y|ies)|figures?|silhouettes?)|fused\s+(?:heads?|faces?|bod(?:y|ies))|"
    r"double\s+head|conjoined|clipping|floating\s+(?:in\s+mid[- ]?air|object|prop|person|body)|"
    r"backwards?\s+(?:head|arm|leg|hand|knee|elbow|body)|twisted\s+neck|physically\s+impossible|"
    r"impossible\s+physics|defies?\s+gravity)\b",
    re.I,
)


def _render_checked(items, references, hero, draw, log, phase, allow_partial: bool = False):
    """Batch adjacent shots. Carry the previous image across batch boundaries."""
    seen = set()
    previous = None
    unapproved: set[int] = set()
    ids = list(items)
    for start in range(0, len(ids), 6):
        chunk = ids[start:start + 6]
        fixes = {i: "" for i in chunk}
        critical_fail: set[int] = set()
        for attempt in range(5):
            targets = {}
            refs = {"channel cartoon style (mascot only where specified)": hero}
            retry = {}
            critical_fail = set()
            for i, instruction in fixes.items():
                beat, path = items[i]
                if not draw(i, beat, path, attempt, instruction) or not path.is_file():
                    retry[i] = "Generation failed. Redraw this exact moment."
                    critical_fail.add(i)
                    continue
                with Image.open(path) as art:
                    digest = sha256(art.convert("RGB").tobytes()).digest()
                if digest in seen:
                    retry[i] = "Duplicate drawing. Change the staging to the requested action."
                    critical_fail.add(i)
                    continue
                seen.add(digest)
                targets[i] = beat, path
                refs.update(references(beat))
            if targets:
                context = previous
                if phase == "frames" and min(targets) > chunk[0]:
                    context = items[chunk[chunk.index(min(targets)) - 1]][1]
                verdicts = review_batch(targets, refs, context if context and context.exists() else None)
                for i, fix in verdicts.items():
                    if fix:
                        retry[i] = fix
                        if _ANATOMY_RE.search(fix):
                            critical_fail.add(i)
            with log.open("a", encoding="utf8") as out:
                out.write(json.dumps(dict(phase=phase, attempt=attempt + 1, checked=list(fixes),
                                          retry=retry), ensure_ascii=False) + "\n")
            if not retry:
                break
            fixes = retry
        else:
            failed = ", ".join(str(i + 1) for i in fixes)
            if allow_partial:
                print(f"[cartoon_direction] Skipping unapproved {phase} {failed} after retries; continuing.")
                unapproved.update(fixes)
            elif not critical_fail:
                print(f"[cartoon_direction] Accepting unique rendered {phase} {failed} after 4 review attempts.")
            else:
                raise RuntimeError(f"Cartoon review failed for {phase} {failed}. Upload stopped. See {log.name}.")
        if phase == "frames":
            previous = items[chunk[-1]][1]
    return unapproved


def _face_study_design(design: str) -> str:
    """Keep face, age, hair, glasses and collar/top garment; drop wrist/lower-body/prop clauses."""
    parts = [
        p.strip()
        for p in re.split(r",|\band\b|\bwith\b", str(design or ""), flags=re.I)
        if p.strip()
    ]
    kept = [
        p for p in parts
        if not re.search(
            r"\b(wristband|band|bracelet|watch|cuff|sleeve|trousers|pants|jeans|dungarees|shorts|skirt|"
            r"shoes|sneakers|boots|chappal|sandals|socks|torch|flashlight|bag|backpack|ribbon?s?)\b",
            p, re.I,
        )
    ]
    return ", ".join(kept) or str(design or "")


def _make_portraits(beats, series, hero, folder, log):
    from .visual_generator import _select_beat_character_refs, _try_cloud_ai_frame

    people = {}
    counts = Counter()
    portraits = {}
    for beat in beats:
        for role, design in beat.get("visible_cast", {}).items():
            key = identity(role, design)
            solo = dict(beat, visible_cast={role: design}, characters=[role], cast="hero")
            if shows_mascot(solo):
                portraits[key] = hero
                continue
            refs, _ = _select_beat_character_refs(solo, hero)
            if refs and refs[0] != hero:
                portraits[key] = refs[0]
                continue
            if not design or re.search(
                r"\b(crowd|horde|mob|visitors|extras|zombies|commuters|fairgoers|passengers|villagers|group)\b",
                role + " " + design, re.I
            ):
                continue
            counts[key] += 1
            people.setdefault(key, (role, design))

    studies = {}
    keys = {}
    for key, count in counts.most_common():
        cache = portrait_path(series, key)
        if key in portraits:
            continue
        if cache.exists():
            portraits[key] = cache
            continue
        if count < 2 or len(studies) >= 6:
            continue
        role, design = people[key]
        head_design = _face_study_design(design)
        idx = len(studies)
        keys[idx] = key
        study = dict(story_id=series, shot="face study", visible_cast={role: head_design},
                     prompt=f"Single cartoon face study of {role}: {head_design}. Close crop from top of hair to collar, "
                            "front three-quarter view on plain slate background. Head and shoulders only, no hands or props.")
        studies[idx] = study, folder / f"portrait_{idx}.png"

    def draw(i, beat, path, attempt, fix):
        prefix = f"Apply this fix: {fix}. " if fix else ""
        return _try_cloud_ai_frame(
            f"{prefix}{beat['prompt']} {CARTOON_STYLE}", path, 576, 768,
            seed=shot_seed(beat, i) + attempt, ref_images=[hero], cast_mode="other_character",
            shot_type="portrait", retake=attempt,
        )

    unapproved = _render_checked(studies, lambda b: {}, hero, draw, log, "portraits", allow_partial=True)
    for i, (_, path) in studies.items():
        if i in unapproved or not path.is_file():
            continue
        cache = portrait_path(series, keys[i])
        cache.parent.mkdir(exist_ok=True, parents=True)
        cache.write_bytes(path.read_bytes())
        portraits[keys[i]] = cache
    return portraits


def direct_frames(beats, frames_dir, width, height, hero, series):
    from .visual_generator import (
        _build_scene_prompt, _infer_beat_cast_and_shot, _text_insert, _try_cloud_ai_frame,
    )

    if not hero or not hero.is_file() or not beats:
        raise RuntimeError("Automatic art direction requires a story and a cartoon model.")
    if not os.getenv("GEMINI_API_KEY", "").strip():
        raise RuntimeError("Missing Gemini key for cartoon review. Upload stopped.")
    folder = frames_dir.parent / "art-direction"
    frames_dir.mkdir(parents=True, exist_ok=True)
    folder.mkdir(parents=True, exist_ok=True)
    log = folder / "review.jsonl"
    log.write_text("", encoding="utf8")
    series = series or re.sub(r"-part-\d+$", "", beats[0]["story_id"])
    portraits = _make_portraits(beats, series, hero, folder, log)

    def references(beat):
        refs = {}
        for role, design in beat.get("visible_cast", {}).items():
            portrait = portraits.get(identity(role, design))
            if portrait:
                refs[role] = portrait
        return dict(sorted(refs.items(), key=lambda item: item[1] != hero))

    def draw(i, beat, path, attempt, fix):
        mode, shot = _infer_beat_cast_and_shot(beat, i)
        refs = references(beat)
        prompt = _build_scene_prompt(beat, idx=i)
        if refs:
            if mode == "other_character":
                mode = "cast_portrait"
            labels = ", ".join(f"{n + 1} = {role}" for n, role in enumerate(list(refs)[:2]))
            prompt = f"{prompt}. Character appearance reference ({labels}) for face, hair and clothes only; stage the exact action and camera angle above, never copy portrait pose."
        if fix:
            if fix.startswith("Generation failed") and attempt >= 1:
                loc = str(beat.get("location") or beat.get("scene") or "quiet dark corridor").replace("_", " ")
                shot = "wide_establishing" if attempt >= 2 else "medium"
                mode = "scene_only" if attempt >= 2 else "hero"
                prompt = (
                    f"clean 2D thick-ink cartoon mystery illustration of {loc} at night with soft lantern glow, "
                    "calm atmospheric framing, simple safe composition, zero violence or distorted figures"
                )
            elif _ANATOMY_RE.search(fix) or any(w in fix.lower() for w in ("finger", "digit", "hand")):
                if attempt >= 2:
                    if shot in ("extreme_closeup", "closeup"):
                        shot = "medium"
                    prompt = (
                        "SAFE FRAMING: pull back to medium atmospheric cartoon shot from behind or side, "
                        "hands hidden in hoodie pockets or out of frame, zero close-up fingers or bare hands, "
                        f"strictly two arms and clearly separated single silhouette. Scene: {prompt}"
                    )
                else:
                    prompt = (
                        f"Redraw with normal human anatomy — strictly two arms and two hands per person, five fingers per hand, clearly separated bodies with space between characters, natural pose. {fix} Scene: {prompt}"
                    )
            else:
                prompt = f"Redraw priority: {fix} Scene: {prompt}"
        ref_list = list(refs.values())[:2]
        if ref_list and hero not in ref_list and len(ref_list) == 1:
            ref_list = [ref_list[0], hero]
        ref_list = ref_list or [hero]
        return _try_cloud_ai_frame(
            prompt, path, width, height, seed=shot_seed(beat, i) + attempt * 101,
            ref_images=ref_list, cast_mode=mode, shot_type=shot,
            retake=attempt,
        )

    items = {i: (beat, frames_dir / f"beat_{i:02d}_ai.png")
             for i, beat in enumerate(beats) if not _text_insert(beat)}
    _render_checked(items, references, hero, draw, log, "frames")
    return {i: path for i, (_, path) in items.items()}
