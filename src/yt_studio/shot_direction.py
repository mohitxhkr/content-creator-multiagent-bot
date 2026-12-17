"""Turn one narrated moment into one self-contained illustration request."""
import hashlib
import re
from typing import Any


def _clean(value: Any) -> str:
    if isinstance(value, dict):
        value = ", ".join(str(v) for v in value.values() if v)
    return " ".join(str(value or "").split()).rstrip(". ")


def prepare_shots(beats: list[dict], cast: dict, setting: str, story_id: str) -> list[dict]:
    """Keep offscreen characters out of image requests, including on retries."""
    designs = {str(k).casefold(): _clean(v) for k, v in cast.items()} if isinstance(cast, dict) else {}
    result = []
    for raw in beats:
        beat = dict(raw, story_id=story_id)
        action = _clean(beat.get("prompt"))
        if not action:
            action = _clean(beat.get("vo") or beat.get("subtitle"))
        if not action:
            raise ValueError("A shot needs a visual action or narration.")
        names = beat.get("characters")
        if not isinstance(names, list):
            names = [key for key in designs if re.search(rf"\b{re.escape(key)}\b", action, re.I)]
            if "hero" in designs and beat.get("cast") in ("hero", "hero_and_other") and "hero" not in names:
                names.append("hero")
        visible = {}
        if beat.get("cast") != "scene_only":
            for name in names:
                if isinstance(name, dict):
                    name = name.get("role") or name.get("name")
                if name:
                    key = str(name).strip()
                    visible[key] = designs.get(key.casefold(), "")
        beat["visible_cast"] = visible
        beat["prompt"] = action
        beat["location"] = _clean(beat.get("location") or setting or str(beat.get("scene", "")).replace("_", " "))
        result.append(beat)
    return result


def shot_seed(beat: dict, idx: int) -> int:
    key = f"{beat.get('story_id', '')}|{idx}|{beat.get('prompt')}|{beat.get('location')}"
    return int.from_bytes(hashlib.sha256(key.encode()).digest()[:4], "big") & 0x7fffffff


def shows_mascot(beat: dict) -> bool:
    """The channel mascot is an identity reference only for his own appearances."""
    if beat.get("cast") in ("scene_only", "other_character") or beat.get("characters") == []:
        return False
    visible = beat.get("visible_cast") or {}
    design = " ".join(visible.values()).strip() or str(beat.get("prompt") or "")
    return bool(re.search(r"orange(?: knit)? beanie", design, re.I)) and "olive" in design.lower()


def illustration_prompt(beat: dict) -> str:
    action = _clean(beat["prompt"])
    shot = _clean(beat.get("shot")).replace("_", " ")
    parts = [f"{shot.capitalize()}. {action}" if shot else action]
    visible = beat.get("visible_cast") or {}
    if visible:
        profiles = []
        for name, design in visible.items():
            # Soften bare young-age digits (e.g. "Chintu, 6,") so FLUX safety filters don't false-trigger 3030 in horror scenes
            safe_design = re.sub(r",\s*(?:[1-9]|1[0-2])\s*,", ", young child,", design)
            if safe_design and not safe_design.lower().startswith(name.lower()):
                safe_design = f"{name}: {safe_design}"
            profiles.append(safe_design or name)
        parts.append("Visible cast only (respect crop): " + ". ".join(profiles))
        if len(visible) >= 2:
            parts.append("Keep every visible person clearly separated in distinct space with clear gap between bodies and faces, zero overlapping or merged bodies")
    elif beat.get("cast") == "scene_only" or beat.get("characters") == []:
        parts.append("Detail only. No extra figures")
    location = _clean(beat.get("location"))
    if location and location.casefold() not in action.casefold():
        parts.append(location)
    tone = str(beat.get("tone") or "").lower().strip()
    if beat.get("jumpscare") or tone in ("panic", "shout"):
        parts.append("intense horror shock atmosphere, stark crimson-and-cyan rim lighting, terrified trembling emotion, deep pitch-black shadows")
    elif tone in ("dread", "whisper"):
        parts.append("eerie haunted midnight horror atmosphere, cold cyan-slate shadows, tense uneasy mood")
    parts.append("physically coherent staging matching the exact location; keep floor clues flat on the ground and never float detached objects or limbs")
    # Never infer an outbreak from the episode genre or inject it into the flashback.
    subject = " ".join(parts[:2] if visible else parts[:1])
    if re.search(r"\b(zombies?|undead|infected)\b", subject, re.I) and not re.search(
        r"\b(no|before|without) (?:the )?(?:zombie|infected|undead)", subject, re.I
    ):
        parts.append("Only zombies have pale grey-green round heads, huge blank white circle eyes, charcoal eye bags, crooked black mouths, ragged clothes and stiff tilted poses. No wounds")
    parts.append(CARTOON_STYLE)
    return ". ".join(parts)


CARTOON_STYLE = (
    "Same 2D cartoon proportions on EVERY character, including extras. Circular heads, two large "
    "black-outlined circle eyes, ink hatching below eyes, tiny ink mouth, no nose, slim limbs. "
    "Every visible person has strictly two arms and two hands in physically possible natural poses, zero extra limbs, zero overlapping or fused bodies, grounded gravity on solid surfaces, natural single-object grip, zero floating props or clipping limbs. "
    "Living people have paper-white faces and hands, tiny dot pupils. Distinguish by hair and wardrobe. "
    "Full bleed, scratchy ink contours, haunted midnight horror mood, deep chiaroscuro shadows, cold cyan-slate and eerie crimson rim lighting. No realism, lettering or gore."
)


def reference_direction(cast_mode: str) -> str:
    role = {
        "hero": "Draw the same boy.",
        "hero_and_other": "Only the boy wears the orange beanie. Other people have their own hair and clothes.",
        "scene_only": "Style only. Show just the specified detail, no added characters.",
        "other_character": "Style only. Draw only the listed cartoon characters. Omit the reference boy and his outfit.",
        "cast_portrait": "Keep the exact face, hair and clothes of the supplied cartoon portrait. Redraw the body in action.",
        "cover": "Use the first reference for cartoon style and the episode frames for cast and location.",
    }[cast_mode]
    if cast_mode in ("hero", "hero_and_other"):
        return (
            f"{role} Face reference only: preserve the white circular face, wispy white fringe, "
            "large black-rimmed eyes, tiny pupils, ribbed orange beanie and olive hoodie. "
            "Redraw gaze, expression, hands and body for this action. Follow the scene's framing."
        )
    return f"{role} Match the reference linework and proportions. Replace its background, props and pose."
