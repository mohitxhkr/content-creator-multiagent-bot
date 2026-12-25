"""Multi-scene 24fps 2D horror/survival comic animation engine conditioned on hero_ref.png via Cloud AI."""
import base64
import hashlib
from functools import lru_cache
import io
import math
import os
from pathlib import Path
import re
from typing import Any
from urllib.parse import quote

# pyrefly: ignore[missing-import]
import cv2
# pyrefly: ignore[missing-import]
import numpy as np
# pyrefly: ignore[missing-import]
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps
import requests

from . import cartoon_direction
from .config import ROOT_DIR, load_config
from .shot_direction import CARTOON_STYLE, illustration_prompt, reference_direction, shot_seed, shows_mascot


def _strict_visuals() -> bool:
    return cartoon_direction.enabled() or os.getenv("REQUIRE_AI_VISUALS", "").strip().lower() in ("1", "true", "yes")

_SD_STYLE_PREFIX = (
    "2d dark horror cartoon comic panel, thick bold black ink outlines, flat muted cel shading, "
    "round cartoon proportions, grim midnight cyan-slate shadows, zero anime shine, fully clothed"
)
_SD_QUALITY_DIRECTIVE = (
    "cinematic readable composition with one dominant story action, distinct foreground/midground/background, "
    "clean silhouette separation, motivated cyan and restrained crimson practical lighting, "
    "strictly two arms and two hands per person in physically possible natural poses, grounded gravity, natural grip on held props, zero floating items or wall clipping, "
    "mobile-feed contrast, coherent perspective, no lettering or decorative clutter"
)
_SD_HERO_ANCHOR = "2d thick-ink cartoon boy with round pale face, wide expressive cartoon eyes, olive hoodie, orange knit beanie"
_SD_NEGATIVE_PROMPT = (
    "nsfw, nude, cleavage, lingerie, bikini, shirtless, suggestive, sexy, waifu, swimsuit, anime, bishonen, spiky hair, "
    "photorealistic, photo, 3d render, cgi, painterly, oil painting, smooth airbrush, glowing aura, cyberpunk, text, watermark, "
    "signature, logo, speech bubble, blurry, extra limbs, extra hands, extra arms, three hands, third hand, deformed hands, fused fingers, impossible pose, "
    "overlapping people, merged bodies, fused faces, double head, floating object, clipping limbs, backwards joint, impossible physics"
)

_SHOT_FRAMING_RULES: dict[str, str] = {
    "wide_establishing": "wide cinematic establishing shot showing full environment architecture and tiny atmospheric scale",
    "over_shoulder": "tense over-the-shoulder perspective looking past foreground silhouette into dark space ahead",
    "low_angle": "dramatic low-angle upward shot making doorway, trees, or looming figure feel towering and menacing",
    "extreme_closeup": "intense tight close-up focusing on wide eyes, trembling object, or eerie detail with shallow darkness",
    "top_down": "steep high-angle bird's-eye comic panel looking straight down at floor, stairs, or well opening",
    "two_shot": "dramatic two-shot framing two clearly separated characters on left and right with open background gap between silhouettes in moody rim light",
}

_SCENE_PROMPTS: dict[str, str] = {
    "aisle_shelves": "over-shoulder view inside cramped dark pharmacy aisle with dusty medicine racks, flashlight beam, eerie shadows",
    "wide_exterior_crowd": "wide shot outside chained iron gate in dense night fog, dark silhouettes pressing fence under flickering crimson lamp",
    "whisper_two_shot": "two-shot behind scratched wooden security desk under green monitor glow, two characters whispering urgently",
    "shutter_peek_low": "low-angle close peek under half-open rusted steel shutter, twin glowing red eyes staring from pitch-black gap",
    "shutter_breach_hand": "dark floor-level corridor shot, rusted shutter bent upward, gaunt clawed pale monster hand reaching underneath, no boy",
    "phone_drop_impact": "top-down view of cracked glowing smartphone falling toward wet dark floor beside muddy boot, pure tension, no face",
    "elevator_doors": "dark basement hallway facing dented steel lift doors with glowing crimson -2 indicator and creeping cold floor mist",
    "pillar_ambush": "boy crouching behind cracked concrete pillar holding breath while gaunt tall shadow stalks past in background",
    "face_closeup_fear": "extreme close-up on wide terrified cartoon eyes dripping cold sweat bathed in harsh crimson warning light",
    "hospital_corridor": "tilted dark hospital ward hallway with overturned metal gurney, flickering tube light, long distorted shadows",
    "metro_train": "empty midnight underground metro coach with sickly green ceiling flicker and tall pale shadow standing at far sliding door",
    "mountain_road": "winding foggy pine mountain road at 2 AM under one lonely amber lamppost beside a rusted stone milestone",
    "bunker_room": "underground concrete bunker interior, single bare swinging bulb, heavy bolted steel blast door, sparking radio desk",
    "lighthouse_tower": "cyclone-battered coastal cliff stone lighthouse in driving rain, bright beam sweeping black sea, wet spiral iron steps",
    "apartment_peephole": "narrow midnight apartment hallway seen through distorted brass door peephole with tall trench-coat shadow outside",
    "forest_watchtower": "wooden forest ranger watchtower interior perched above misty pine canopy at night, warm desk lamp beside glowing CCTV monitor",
    "hydro_dam_tunnel": "echoing wet concrete hydro-dam service tunnel, warning yellow stripe walls, heavy iron floodgate wheel dripping water",
    "cold_storage_lock": "frosted industrial cold-storage meat locker racks swirling with icy mist beside frozen red emergency release handle",
    "offshore_boat": "rocking iron trawler boat deck on black midnight waves with swaying storm lantern and bolted wet hatchway",
    "parking_garage": "empty underground concrete parking deck B3, flickering sodium tubes, oil puddle beside silent white car",
    "village_well_kuan": "wide shot of an ancient moss-covered stone village well (kuan) under a gnarled peepal tree in silver-teal moonlight mist, earthen pot & broken bangles nearby",
    "village_dadi_room": "warm dim mud-brick village verandah at midnight with hurricane lantern, wooden charpai cot, trembling elderly Indian grandmother whispering warning",
    "peepal_chudail": "low-angle shot under giant twisted peepal tree branches hung with red temple threads at moonlit village crossroads, backwards-footed pale witch silhouette in torn saree",
    "forest_cabin_cctv": "interior of isolated timber forest checkpost cabin at night, glowing monochrome 4-grid CCTV monitor showing movement outside foggy glass window",
    "haunted_mall": "wide eerie shot inside shuttered shopping mall atrium after midnight, stopped dark escalators, glowing exit signs, empty mannequin silhouettes",
    "mountain_fog_trail": "steep rocky Himalayan trail shrouded in midnight mist beside a rusted warning board and stone shrine fluttering with faded red flags",
    "kala_jadu_chowk": "top-down eerie shot of a silent midnight village dirt four-way intersection (chauraha) with lemon, red sindoor circle, clay diya flame & black cloth bundle in mist",
    "zombie_mall_glass": "dramatic shot facing reinforced glass storefront inside locked midnight mall, pale sunken-eyed infected crowd pressing hands against fogged glass",
    "option_choice": "dramatic split-composition choice shot between blood-red stairwell on left and rusted cellar hatch on right",
    "cliffhanger_end": "wide shot as heavy iron doors grind open in crimson siren glare revealing an unexpected ominous silhouette holding an ID badge",
}


@lru_cache(maxsize=32)
def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        [
            "C:/Windows/Fonts/segoeuib.ttf",
            "C:/Windows/Fonts/arialbd.ttf",
            "C:/Windows/Fonts/calibrib.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        ]
        if bold
        else [
            "C:/Windows/Fonts/segoeui.ttf",
            "C:/Windows/Fonts/arial.ttf",
            "C:/Windows/Fonts/calibri.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        ]
    )
    for p in candidates:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size=size)
            except OSError:
                pass
    return ImageFont.load_default()


def _reference_rgb(path: Path, max_side: int) -> Image.Image:
    """Encode identity independently of the staging in the channel's full-body artwork."""
    with Image.open(path) as source:
        # This box belongs only to the bundled 768 x 1376 artwork. Do not crop
        # episode frames, or apply its coordinates to a replacement character.
        if (source.size == (768, 1376)
                and path.resolve() == (ROOT_DIR / "config" / "hero_ref.png").resolve()
                and hashlib.sha256(path.read_bytes()).hexdigest() ==
                "6d2922a7c790136f8d4ad0e5ac0362f951188801e855a417fa3e660b06b0a7de"):
            # Hat, white fringe, face and hoodie collar. Excludes arms, flashlight and legs.
            ref = source.crop((352, 380, 624, 671)).convert("RGB")
        else:
            ref = source.convert("RGB")
    ref.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    return ref


def _try_gemini_frame(
    prompt: str,
    out_path: Path,
    width: int,
    height: int,
    ref_images: list[Path] | None = None,
) -> bool:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key or getattr(_try_gemini_frame, "_disabled", False):
        return False
    opened_refs: list[Image.Image] = []
    try:
        # pyrefly: ignore[missing-import]
        from google import genai
        # pyrefly: ignore[missing-import]
        from google.genai import types
        client = genai.Client(api_key=api_key)
        aspect = "9:16" if height > width else "16:9"
        contents: Any = prompt
        if ref_images:
            parts_payload: list[Any] = [prompt]
            for rp in ref_images[:4]:
                if rp and Path(rp).exists():
                    copy_im = _reference_rgb(Path(rp), 768)
                    opened_refs.append(copy_im)
                    parts_payload.append(copy_im)
            if opened_refs:
                contents = parts_payload
        disabled_models: set[str] = getattr(_try_gemini_frame, "_disabled_models", set())
        models_to_try = [
            m for m in ("gemini-3.1-flash-lite-image", "gemini-2.5-flash-image", "gemini-3.1-flash-image")
            if m not in disabled_models
        ]
        if not models_to_try:
            _try_gemini_frame._disabled = True
            return False
        last_exc: Exception | None = None
        for model_name in models_to_try:
            try:
                resp = client.models.generate_content(
                    model=model_name,
                    contents=contents,
                    config=types.GenerateContentConfig(
                        response_modalities=["IMAGE"],
                        image_config=types.ImageConfig(aspect_ratio=aspect),
                    ),
                )
                parts = [p for p in resp.candidates[0].content.parts if getattr(p, "inline_data", None)]
                if parts:
                    out_path.write_bytes(parts[0].inline_data.data)
                    with Image.open(out_path) as im:
                        im.convert("RGB").resize((width, height), Image.Resampling.LANCZOS).save(out_path)
                    return True
            except Exception as model_exc:
                last_exc = model_exc
                if any(code in str(model_exc) for code in ("429", "RESOURCE_EXHAUSTED", "NOT_FOUND")):
                    disabled_models.add(model_name)
                    _try_gemini_frame._disabled_models = disabled_models
                    print(f"[visual_generator] Gemini image {model_name} unavailable: {str(model_exc)[:140]}")
                    continue
                raise
        if last_exc is not None and len(disabled_models) >= 3:
            _try_gemini_frame._disabled = True
            print(f"[visual_generator] Gemini image disabled for run: {str(last_exc)[:180]}")
        return False
    except Exception as exc:
        if any(code in str(exc) for code in ("429", "RESOURCE_EXHAUSTED", "NOT_FOUND")):
            _try_gemini_frame._disabled = True
            print(f"[visual_generator] Gemini image disabled for run: {str(exc)[:180]}")
        return False
    finally:
        for im in opened_refs:
            try:
                im.close()
            except Exception:
                pass
    return False


def _fit_image_to_canvas(raw_bytes: bytes, out_path: Path, width: int, height: int) -> None:
    """Decode generated image bytes and cleanly center-fit to exact target canvas dimensions."""
    with Image.open(io.BytesIO(raw_bytes)) as im:
        fitted = ImageOps.fit(im.convert("RGB"), (width, height), method=Image.Resampling.LANCZOS, centering=(0.5, 0.45))
        fitted.save(out_path)


def _prepare_ref_jpeg(ref_path: Path, max_side: int = 512) -> bytes:
    """Resize reference character image cleanly to <=max_side JPEG bytes for Cloud AI inputs."""
    with _reference_rgb(ref_path, max_side) as copy_im:
        buf = io.BytesIO()
        copy_im.save(buf, format="JPEG", quality=90)
        return buf.getvalue()


def _select_beat_character_refs(beat: dict[str, Any], hero_path: Path | None = None) -> tuple[list[Path], Path | None]:
    """Use only portraits of people in the shot. The hero also defines the default drawing style."""
    hero = next(
        (p for p in (hero_path, ROOT_DIR / "config" / "hero_ref.png") if p and p.exists()),
        None,
    )
    if hero is None:
        return [], None
    # Resolve only local artwork from the studio cast library, never model-supplied paths.
    story = str(beat.get("story_id") or "").lower()
    if beat.get("cast") != "scene_only" and re.fullmatch(r"[a-z0-9_-]+", story):
        folder = ROOT_DIR / "config" / "cast" / re.sub(r"-part-\d+$", "", story)
        portraits = [hero] if shows_mascot(beat) else []
        for role in beat.get("visible_cast") or {}:
            if not re.fullmatch(r"[a-zA-Z0-9_-]+", role):
                continue
            portrait = folder / (role.lower() + ".png")
            if portrait.is_file() and portrait.resolve().is_relative_to((ROOT_DIR / "config" / "cast").resolve()):
                portraits.append(portrait)
        if portraits:
            return portraits[:2], portraits[0]
    return [hero], hero


def _normalize_cloudflare_creds(raw_account_id: str, raw_api_token: str) -> tuple[str, str]:
    """Sanitize Cloudflare Account ID & API Token, extracting 32-hex ID from URLs and auto-fixing swaps."""
    acct = raw_account_id.strip().strip('"').strip("'")
    tok = raw_api_token.strip().strip('"').strip("'")
    m_acct = re.search(r"(?<![0-9a-fA-F])[0-9a-fA-F]{32}(?![0-9a-fA-F])", acct)
    m_tok_exact = re.fullmatch(r"[0-9a-fA-F]{32}", tok)
    # If token looks like a pure 32-hex ID while account_id does not, they were swapped in secrets
    if not m_acct and m_tok_exact and len(acct) >= 36:
        acct, tok = tok.lower(), acct
        m_acct = re.fullmatch(r"[0-9a-fA-F]{32}", acct)
    if m_acct:
        acct = m_acct.group(0).lower()
    return acct, tok


def _discover_cloudflare_account_id(api_token: str) -> str | None:
    """Query Cloudflare /accounts using the API token to resolve the true 32-char Account ID on 7003 routing errors."""
    try:
        resp = requests.get(
            "https://api.cloudflare.com/client/v4/accounts",
            headers={"Authorization": f"Bearer {api_token}"},
            timeout=20,
        )
        if resp.status_code == 200:
            rows = resp.json().get("result") or []
            for row in rows:
                aid = str((row or {}).get("id") or "").strip()
                if re.fullmatch(r"[0-9a-fA-F]{32}", aid):
                    return aid.lower()
        else:
            print(f"[visual_generator] Cloudflare /accounts lookup HTTP {resp.status_code}: {resp.text[:160]}")
    except Exception as exc:
        print(f"[visual_generator] Cloudflare /accounts lookup error: {exc}")
    return None


def _cloudflare_credential_pairs() -> list[tuple[str, str]]:
    """Return configured normalized Cloudflare (account_id, api_token) pairs (primary + optional backup secrets)."""
    candidates = [
        ("CLOUDFLARE_ACCOUNT_ID", "CLOUDFLARE_API_TOKEN"),
        ("CLOUDFLARE_BACKUP_ACCOUNT_ID", "CLOUDFLARE_BACKUP_API_TOKEN"),
        *[(f"CLOUDFLARE_ACCOUNT_ID_{n}", f"CLOUDFLARE_API_TOKEN_{n}") for n in range(2, 10)],
    ]
    out: list[tuple[str, str]] = []
    seen: set[str] = set()
    for a_env, t_env in candidates:
        ra = os.getenv(a_env, "").strip()
        rt = os.getenv(t_env, "").strip()
        if not ra or not rt:
            continue
        aid, tok = _normalize_cloudflare_creds(ra, rt)
        if aid and tok and aid not in seen:
            seen.add(aid)
            out.append((aid, tok))
    return out


def _try_cloudflare_flux_frame(
    prompt: str,
    out_path: Path,
    width: int,
    height: int,
    seed: int = 42,
    ref_images: list[Path] | None = None,
    cast_mode: str = "hero",
    shot_type: str = "",
    retake: int = 0,
) -> bool:
    """Generate a hero-universe consistent 2D comic panel via Cloudflare Workers AI (with multi-account failover)."""
    if getattr(_try_cloudflare_flux_frame, "_disabled", False):
        return False
    pairs = _cloudflare_credential_pairs()
    if not pairs:
        return False
    disabled_accts: set[str] = getattr(_try_cloudflare_flux_frame, "_disabled_accts", set())
    _try_cloudflare_flux_frame._disabled_accts = disabled_accts

    # Cap at 2 references in art-directed FLUX.2 to prevent limb/hand duplication across portraits.
    max_refs = 2 if cartoon_direction.enabled() else 4
    valid_refs = [Path(r) for r in (ref_images or []) if r and Path(r).exists()][:max_refs]
    framing = (
        "vertical 9:16 portrait comic framing"
        if height > width
        else "wide 16:9 horizontal cinematic comic framing"
    )
    gen_w, gen_h = (448, 768) if height > width else (768, 448)
    if cartoon_direction.enabled():
        gen_w, gen_h = (576, 1024) if height > width else (1024, 576)
        if shot_type == "portrait":
            gen_w, gen_h = 576, 768
            framing = "portrait, fill the frame with the head"
    ref_jpegs = [_prepare_ref_jpeg(r, max_side=384) for r in valid_refs]

    # Lead with the narrated moment so even shorter model contexts preserve the action.
    ref_prompt = f"{prompt}. {framing}. {reference_direction(cast_mode)}"

    pref = os.getenv("CLOUDFLARE_FLUX_MODEL", "").strip()
    flux2_models = [pref] if pref else []
    if cartoon_direction.enabled():
        variants = ("dev", "klein-9b", "klein-4b")
        choice = "@cf/black-forest-labs/flux-2-" + variants[retake % len(variants)]
        if choice not in flux2_models:
            flux2_models.insert(0, choice)
    for m in ("@cf/black-forest-labs/flux-2-klein-4b", "@cf/black-forest-labs/flux-2-dev"):
        if m not in flux2_models:
            flux2_models.append(m)

    for pair_idx, (acct_raw, api_token) in enumerate(pairs):
        account_id = (
            getattr(_try_cloudflare_flux_frame, "_resolved_account_id", "") or acct_raw
            if pair_idx == 0
            else acct_raw
        )
        if acct_raw in disabled_accts or account_id in disabled_accts:
            continue

        last_err_text = ""

        def _post_and_save(model_id: str, **req_kwargs: Any) -> tuple[bool, int]:
            nonlocal account_id, last_err_text
            for attempt in range(2):
                url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/{model_id}"
                resp = requests.post(url, headers={"Authorization": f"Bearer {api_token}"}, timeout=90, **req_kwargs)
                last_err_text = str(getattr(resp, "text", "") or "")
                if resp.status_code in (401, 403):
                    disabled_accts.add(acct_raw)
                    disabled_accts.add(account_id)
                    print(f"[visual_generator] Cloudflare account {account_id[:6]}... auth failed ({resp.status_code}); switching.")
                    return False, resp.status_code
                if resp.status_code == 404 and "7003" in resp.text and attempt == 0:
                    print(
                        f"[visual_generator] Cloudflare 7003 route error "
                        f"(id_len={len(account_id)}, is_32hex={bool(re.fullmatch(r'[0-9a-fA-F]{32}', account_id))}); "
                        "attempting /accounts auto-discovery..."
                    )
                    discovered = _discover_cloudflare_account_id(api_token)
                    if discovered and discovered != account_id:
                        account_id = discovered
                        if pair_idx == 0:
                            _try_cloudflare_flux_frame._resolved_account_id = discovered
                        print("[visual_generator] Auto-discovered valid Cloudflare Account ID from token; retrying.")
                        continue
                if resp.status_code != 200:
                    print(f"[visual_generator] Cloudflare {model_id} HTTP {resp.status_code}: {resp.text[:260]}")
                    return False, resp.status_code
                data = resp.json()
                b64_img = ((data.get("result") or {}).get("image") or "").strip()
                if not b64_img:
                    return False, 200
                raw = base64.b64decode(b64_img)
                _fit_image_to_canvas(raw, out_path, width, height)
                return out_path.exists(), 200
            return False, 404

        try:
            acct_exhausted = False
            if ref_jpegs:
                for model_id in flux2_models:
                    if "flux-2" not in model_id:
                        continue
                    form_data: dict[str, str] = {
                        "prompt": ref_prompt,
                        "width": str(gen_w),
                        "height": str(gen_h),
                    }
                    if cartoon_direction.enabled():
                        form_data["seed"] = str(seed)
                    if "flux-2-dev" in model_id:
                        form_data.update({"steps": "14", "guidance": "4.5", "seed": str(seed)})
                    files = [
                        (f"input_image_{i}", (f"ref_{i}.jpg", jb, "image/jpeg"))
                        for i, jb in enumerate(ref_jpegs)
                    ]
                    ok, code = _post_and_save(model_id, data=form_data, files=files)
                    if ok:
                        if not getattr(_try_cloudflare_flux_frame, "_logged_model", False):
                            _try_cloudflare_flux_frame._logged_model = True
                            print(f"[visual_generator] Cloudflare rendering via {model_id} (hero_ref_locked=True)")
                        return True
                    if code == 400 and ("3030" in last_err_text or "flagged" in last_err_text.lower()) and "flux-2" in model_id:
                        safe_form = dict(form_data)
                        safe_form["prompt"] = (
                            f"Family-friendly cartoon, indirect suspense, no injury. {ref_prompt}"
                        )
                        ok2, code2 = _post_and_save(model_id, data=safe_form, files=files)
                        if ok2:
                            return True
                        code = code2
                    if code == 429:
                        disabled_accts.add(acct_raw)
                        disabled_accts.add(account_id)
                        acct_exhausted = True
                        print(f"[visual_generator] Cloudflare {account_id[:6]}... hit 429 daily limit; failing over if backup configured.")
                        break
                    if code in (401, 403):
                        acct_exhausted = True
                        break
                if acct_exhausted:
                    continue

                if _strict_visuals():
                    # Pixel transforms can reproduce the reference pose and background.
                    continue
                # Local preview fallback only.
                img2img_payload = {
                    "prompt": ref_prompt,
                    "negative_prompt": _SD_NEGATIVE_PROMPT,
                    "image_b64": base64.b64encode(ref_jpegs[0]).decode("ascii"),
                    "strength": 0.72,
                    "num_steps": 20,
                    "guidance": 7.5,
                    "width": gen_w,
                    "height": gen_h,
                    "seed": seed,
                }
                ok, code = _post_and_save("@cf/runwayml/stable-diffusion-v1-5-img2img", json=img2img_payload)
                if ok:
                    if not getattr(_try_cloudflare_flux_frame, "_logged_model", False):
                        _try_cloudflare_flux_frame._logged_model = True
                        print("[visual_generator] Cloudflare rendering via sd-v1-5-img2img (hero_ref_locked=True)")
                    return True
                if code in (401, 403, 429):
                    disabled_accts.add(acct_raw)
                    disabled_accts.add(account_id)
                    continue

            if _strict_visuals():
                continue
            # Text-only fallback for non-production previews.
            schnell_payload = {
                "prompt": f"{prompt}, {framing}, dramatic high-contrast cartoon shadows, clean sharp ink art",
                "steps": 6,
            }
            ok, code = _post_and_save("@cf/black-forest-labs/flux-1-schnell", json=schnell_payload)
            if ok:
                return True
            if code in (401, 403, 429):
                disabled_accts.add(acct_raw)
                disabled_accts.add(account_id)
                continue
        except Exception as exc:
            print(f"[visual_generator] Cloudflare AI error ({account_id[:6]}...): {exc}")
    return False


def _try_pollinations_frame(
    prompt: str,
    out_path: Path,
    width: int,
    height: int,
    seed: int = 42,
) -> bool:
    """Generate a 2D comic panel via authenticated Pollinations API (gen.pollinations.ai)."""
    api_key = os.getenv("POLLINATIONS_API_KEY", "").strip()
    if not api_key or getattr(_try_pollinations_frame, "_disabled", False):
        return False
    gen_w, gen_h = (768, 1344) if height > width else (1344, 768)
    url = (
        f"https://gen.pollinations.ai/image/{quote(prompt, safe='')}"
        f"?model=flux&width={gen_w}&height={gen_h}&nologo=true&seed={seed}"
    )
    try:
        resp = requests.get(url, headers={"Authorization": f"Bearer {api_key}"}, timeout=90)
        if resp.status_code in (401, 402, 403):
            _try_pollinations_frame._disabled = True
            print(f"[visual_generator] Pollinations auth/quota failed ({resp.status_code}); disabling for run.")
            return False
        if resp.status_code == 200 and len(resp.content) > 4096:
            ctype = resp.headers.get("Content-Type", "image/jpeg").lower()
            if "image" in ctype or resp.content[:4] in (b"\x89PNG", b"\xff\xd8\xff\xe0", b"\xff\xd8\xff\xe1", b"RIFF"):
                _fit_image_to_canvas(resp.content, out_path, width, height)
                return out_path.exists()
        print(f"[visual_generator] Pollinations returned HTTP {resp.status_code}")
        return False
    except Exception as exc:
        print(f"[visual_generator] Pollinations error: {exc}")
        return False


def _try_huggingface_frame(
    prompt: str,
    out_path: Path,
    width: int,
    height: int,
    seed: int = 42,
) -> bool:
    """Optional free backup via Hugging Face Inference Router when HF_TOKEN is configured."""
    token = os.getenv("HF_TOKEN", "").strip()
    if not token or getattr(_try_huggingface_frame, "_disabled", False):
        return False
    gen_w, gen_h = (384, 672) if height > width else (672, 384)
    url = "https://router.huggingface.co/hf-inference/models/black-forest-labs/FLUX.1-schnell"
    try:
        resp = requests.post(
            url,
            headers={"Authorization": f"Bearer {token}"},
            json={
                "inputs": f"{prompt}, {_SD_STYLE_PREFIX}",
                "parameters": {"width": gen_w, "height": gen_h, "num_inference_steps": 4, "seed": seed},
            },
            timeout=90,
        )
        if resp.status_code in (401, 403):
            _try_huggingface_frame._disabled = True
            return False
        if resp.status_code == 200 and len(resp.content) > 4096:
            _fit_image_to_canvas(resp.content, out_path, width, height)
            return out_path.exists()
    except Exception as exc:
        print(f"[visual_generator] HuggingFace error: {exc}")
    return False


def _try_cloud_ai_frame(
    prompt: str,
    out_path: Path,
    width: int,
    height: int,
    seed: int = 42,
    ref_images: list[Path] | None = None,
    cast_mode: str = "hero",
    shot_type: str = "",
    retake: int = 0,
) -> bool:
    """Try free/configured cloud AI image generators: Gemini -> Cloudflare Flux -> Pollinations -> HuggingFace."""
    if _strict_visuals() and not ref_images:
        return False
    if os.getenv("GEMINI_API_KEY", "").strip():
        instruction = f"{prompt} {reference_direction(cast_mode)}"
        if _try_gemini_frame(instruction, out_path, width, height, ref_images=ref_images):
            return True
    if _cloudflare_credential_pairs():
        if _try_cloudflare_flux_frame(
            prompt,
            out_path,
            width,
            height,
            seed=seed,
            ref_images=ref_images,
            cast_mode=cast_mode,
            shot_type=shot_type,
            retake=retake,
        ):
            return True
    if os.getenv("POLLINATIONS_API_KEY", "").strip():
        if _try_pollinations_frame(f"{prompt}. {CARTOON_STYLE if cartoon_direction.enabled() else ''}".strip(), out_path, width, height, seed=seed):
            return True
    if os.getenv("HF_TOKEN", "").strip():
        if _try_huggingface_frame(f"{prompt}. {CARTOON_STYLE if cartoon_direction.enabled() else ''}".strip(), out_path, width, height, seed=seed):
            return True
    return False


_SHOT_CYCLE = (
    "wide_establishing",
    "over_shoulder",
    "low_angle",
    "two_shot",
    "extreme_closeup",
    "top_down",
)


def _infer_beat_cast_and_shot(beat: dict[str, Any], idx: int = 0) -> tuple[str, str]:
    """Determine (cast_mode, shot_type) so consecutive beats vary camera framing and characters in hero_ref style."""
    explicit_cast = str(beat.get("cast") or "").strip().lower()
    explicit_shot = str(beat.get("shot") or "").strip().lower()

    prompt_low = (beat.get("prompt") or "").lower()
    scene = str(beat.get("scene") or "").strip().lower()

    if "visible_cast" in beat or beat.get("directed"):
        # A viewpoint, a name in narration, or a shot number cannot add a character.
        if explicit_cast == "scene_only" or beat.get("characters") == []:
            return "scene_only", explicit_shot
        if shows_mascot(beat):
            shared = len(beat.get("visible_cast") or {}) > 1 or explicit_cast == "hero_and_other"
            return ("hero_and_other" if shared else "hero"), explicit_shot
        return "other_character", explicit_shot

    if explicit_cast in ("hero", "other_character", "hero_and_other", "scene_only"):
        cast_mode = explicit_cast
    else:
        has_hero_word = any(w in prompt_low for w in ("boy", "protagonist", "hero", "teen", "caretaker", "beanie", "arav", "kabir", "rohan"))
        has_other_word = any(
            w in prompt_low
            for w in (
                "dadi", "nani", "grandmother", "old woman", "elder", "chudail", "witch", "tantrik", "baba",
                "villager", "guard", "ranger", "doctor", "manager", "security", "zombie", "infected", "crowd",
                "horde", "silhouette", "figure", "shadow", "monster", "ghost", "bhoot", "stranger", "man in", "woman in",
            )
        )
        is_object_only = (
            scene in ("shutter_breach_hand", "phone_drop_impact", "bunker_room", "elevator_doors", "kala_jadu_chowk")
            or any(
                w in prompt_low
                for w in ("no people", "no human", "no boy", "empty ", "logbook", "diary", "peephole", "footprints", "cctv screen", "warning board")
            )
        )
        if is_object_only and not has_hero_word:
            cast_mode = "scene_only"
        elif has_hero_word and has_other_word:
            cast_mode = "hero_and_other"
        elif has_other_word and not has_hero_word:
            cast_mode = "other_character"
        elif not has_hero_word and idx % 4 == 1:
            cast_mode = "scene_only"
        else:
            cast_mode = "hero"

    if explicit_shot in _SHOT_FRAMING_RULES:
        shot_type = explicit_shot
    elif "extreme close" in prompt_low or "close-up" in prompt_low or "closeup" in prompt_low or scene == "face_closeup_fear":
        shot_type = "extreme_closeup"
    elif "top-down" in prompt_low or "bird" in prompt_low or scene in ("phone_drop_impact", "kala_jadu_chowk"):
        shot_type = "top_down"
    elif "low-angle" in prompt_low or "low angle" in prompt_low or scene in ("shutter_peek_low", "peepal_chudail"):
        shot_type = "low_angle"
    elif "over-shoulder" in prompt_low or "over the shoulder" in prompt_low or scene == "aisle_shelves":
        shot_type = "over_shoulder"
    elif cast_mode == "hero_and_other" or scene == "whisper_two_shot":
        shot_type = "two_shot"
    else:
        shot_type = _SHOT_CYCLE[idx % len(_SHOT_CYCLE)]
        if shot_type == "two_shot" and cast_mode != "hero_and_other":
            shot_type = "wide_establishing" if cast_mode == "scene_only" else "low_angle"

    return cast_mode, shot_type


_POSE_DIRECTIVES: dict[str, str] = {
    "crouch": "crouching low on bent knees holding breath in side-profile",
    "crouching": "crouching low near ground trembling in side-profile",
    "hiding": "pressed flat peeking cautiously with one eye around doorway edge",
    "hiding_peeking": "half-hidden behind cracked pillar or door frame peeking nervously",
    "looking_back": "turning torso sharply looking back over shoulder in sudden alarm",
    "walking": "striding forward cautiously in three-quarter view sweeping lantern ahead",
    "sprinting_away": "running desperately forward in panicked motion leaning ahead",
    "leaning_over": "leaning dangerously forward peering downward over ledge or well rim",
    "fallen_backward": "fallen backward onto ground bracing with hands in terror looking up",
    "reaching_out": "reaching trembling hand cautiously toward eerie cursed object",
    "phone": "holding cracked glowing phone screen close to chest illuminating face from below",
    "screaming_closeup": "clutching head with both hands leaning forward screaming wide-mouthed",
    "standing": "standing tense in three-quarter angled silhouette looking toward threat",
}

_POSE_ROTATION = (
    "walking",
    "leaning_over",
    "crouching",
    "looking_back",
    "hiding_peeking",
    "screaming_closeup",
    "sprinting_away",
    "fallen_backward",
)

_EXPR_DIRECTIVES: dict[str, str] = {
    "calm": "uneasy watchful furrowed brow",
    "uneasy": "tense worried widening cartoon eyes",
    "suspicious": "narrowed suspicious eyes staring hard",
    "nervous": "nervous trembling lip and sweating temple",
    "trembling": "shaking jaw wide-eyed dread and cold sweat drops",
    "shocked": "jaw-dropped gasping shock with huge bulging eyes",
    "terrified": "sheer terror screaming open mouth and pinpoint pupils",
    "screaming": "full-scream gaping mouth wide bulging panicked eyes",
    "sweat": "dripping cold sweat beads and rigid fear",
}

_EXPR_ROTATION = ("uneasy", "suspicious", "nervous", "trembling", "shocked", "terrified", "screaming", "terrified")


_CHARACTER_VISUAL_PROFILES: dict[str, tuple[tuple[str, ...], str]] = {
    "dadi": (
        ("dadi", "nani", "grandmother", "old woman", "budhiya", "elder woman"),
        "elderly Indian grandmother Dadi (paper-white round wrinkled cartoon face, huge worried black-outlined eyes, white hair bun, spectacles, faded cotton saree & woollen shawl)",
    ),
    "sarpanch": (
        ("sarpanch", "dada", "pujari", "pandit", "tantrik", "baba", "elder man", "villager"),
        "elderly Indian village elder/priest (paper-white round lined cartoon face, white mustache, forehead tilak or cloth cap, kurta-dhoti, lantern or prayer beads)",
    ),
    "station_master": (
        ("station master", "station_master", "ticket", "railway"),
        "older uniformed Indian railway station master (paper-white round cartoon face, thick mustache, peaked navy station cap, khaki coat with whistle, brass oil lamp)",
    ),
    "ranger": (
        ("ranger", "forest officer", "supervisor", "forester"),
        "weathered forest checkpost ranger (paper-white round cartoon face, olive-brown brimmed ranger hat, khaki jacket with radio on shoulder, stern worried eyes)",
    ),
    "guard": (
        ("guard", "chowkidar", "watchman", "security"),
        "older night security guard (paper-white round cartoon face, dark blue guard cap, navy uniform shirt with silver badge, heavy ring of keys & torch)",
    ),
    "doctor": (
        ("doctor", "nurse", "warden", "pharmacist", "patient"),
        "gaunt hospital doctor or nurse (paper-white round cartoon face, white medical lab coat, stethoscope around neck, dark tired under-eye circles)",
    ),
    "driver": (
        ("driver", "chaiwala", "tea vendor", "tapri", "passenger", "neighbor", "padosi"),
        "everyday Indian night worker/companion (paper-white round cartoon face, checkered muffler or sweater vest, messy dark cartoon ink hair, startled eyes)",
    ),
    "friend": (
        ("friend", "dost", "bhai", "sister", "behen", "girl", "student"),
        "young friend companion (paper-white round cartoon head, red varsity hoodie or denim jacket, zero orange beanie, terrified cartoon eyes)",
    ),
    "chudail": (
        ("chudail", "witch", "bhoot", "ghost", "lady in white", "safed saree", "stree", "entity", "monster"),
        "terrifying ghostly Chudail figure (pale chalk-white horror cartoon face, wild tangled black ink hair, glowing crimson eyes, tattered old saree, reversed feet in mist)",
    ),
    "zombie": (
        ("zombie", "infected", "horde", "crowd"),
        "snarling infected zombie figures (sunken chalk-white cartoon heads, jagged gaping ink jaws, tattered torn clothes, outstretched clawed hands)",
    ),
}


def _extract_character_cast_hints(beat: dict[str, Any]) -> str:
    """Resolve story-specific secondary character visual descriptions matching hero_ref's ink universe."""
    hints: list[str] = []
    explicit_chars = beat.get("characters") or []
    blob_parts = [str(c) for c in explicit_chars] + [
        str(beat.get("prompt") or ""),
        str(beat.get("subtitle") or ""),
        str(beat.get("vo") or ""),
    ]
    blob = " ".join(blob_parts).lower()

    for key, (kws, desc) in _CHARACTER_VISUAL_PROFILES.items():
        if key in blob or any(kw in blob for kw in kws):
            if desc not in hints:
                hints.append(desc)
    for c in explicit_chars:
        if isinstance(c, dict) and (c.get("visual") or c.get("appearance")):
            vis = str(c.get("visual") or c.get("appearance")).strip()
            if vis and vis not in hints:
                hints.append(f"{c.get('name', 'character')}: {vis} (in hero_ref thick-ink chalk-white cartoon head style)")
    return "; ".join(hints[:3])


def _build_scene_prompt(beat: dict[str, Any], idx: int = 0) -> str:
    if ("visible_cast" in beat or beat.get("directed")) and beat.get("prompt"):
        return illustration_prompt(beat)
    cast_mode, shot_type = _infer_beat_cast_and_shot(beat, idx=idx)
    shot_dir = _SHOT_FRAMING_RULES.get(shot_type, "")
    prot = beat.get("protagonist") or {}
    raw_pose = str(beat.get("pose") or prot.get("pose") or "").strip().lower()
    pose_key = raw_pose if (raw_pose and raw_pose != "standing") else _POSE_ROTATION[idx % len(_POSE_ROTATION)]
    if beat.get("jumpscare"):
        pose_key = "screaming_closeup" if cast_mode != "other_character" else pose_key
    pose_dir = _POSE_DIRECTIVES.get(pose_key, _POSE_ROTATION[idx % len(_POSE_ROTATION)])

    raw_expr = str(beat.get("expr") or prot.get("expr") or "").strip().lower()
    expr_key = "screaming" if beat.get("jumpscare") else (raw_expr if raw_expr else _EXPR_ROTATION[idx % len(_EXPR_ROTATION)])
    expr_dir = _EXPR_DIRECTIVES.get(expr_key, _EXPR_DIRECTIVES["terrified"])

    story_cue = str(beat.get("subtitle") or "").strip()
    cast_hints = _extract_character_cast_hints(beat)
    haunted_fx = "haunted midnight fog, gnarled dark shadows, glowing eerie horror eyes or spectral mist in darkness"
    if beat.get("jumpscare"):
        haunted_fx = "JUMPSCARE HORROR SHOCK: lunging monstrous pale shadow & blazing crimson-white strobe light, screaming panic"

    custom = (beat.get("prompt") or "").strip()
    if custom:
        low = custom.lower()
        parts = [shot_dir, custom]
        if cast_mode in ("hero", "hero_and_other"):
            if "beanie" not in low:
                parts.insert(1, _SD_HERO_ANCHOR)
            parts.append(f"ACTION POSE: {pose_dir}, EXPRESSION: {expr_dir}")
            if cast_mode == "hero_and_other":
                parts.append("keep both characters clearly separated left vs right with zero overlapping or merged bodies")
        elif cast_mode == "other_character":
            parts.append(f"EXPRESSION & ACTION: {expr_dir}, distinct story characters drawn in paper-white round cartoon head thick charcoal-ink comic style, NOT the orange-beanie boy")
        if cast_hints:
            parts.append(f"CAST DESIGNS: {cast_hints}")
        if story_cue:
            parts.append(f"story action moment: {story_cue}")
        parts.extend([haunted_fx, _SD_QUALITY_DIRECTIVE, _SD_STYLE_PREFIX])
        return ", ".join(p for p in parts if p)

    scene = beat.get("scene", "hospital_corridor")
    scene_desc = _SCENE_PROMPTS.get(
        scene,
        f"{_SD_HERO_ANCHOR} inside a dark tense horror survival scene ({scene})",
    )
    threat = beat.get("threat") or {}
    threat_hint = {
        "shadow_far": "eerie tall shadow figure lurking in thick mist",
        "entity_near": "pale gaunt horror monster creeping close with hollow glowing eyes",
        "entity_close": "snarling gaunt Chudail/zombie creature lunging suddenly close",
        "horde_door": "pale gaunt clawed zombie hands pounding cracked glass",
        "torch_far": "distant amber flashlight swinging through haunting forest fog",
    }.get(threat.get("kind", ""), "")
    parts = [shot_dir, scene_desc]
    if cast_mode in ("hero", "hero_and_other"):
        parts.append(f"ACTION POSE: {pose_dir}, EXPRESSION: {expr_dir}")
    if cast_hints:
        parts.append(f"CAST DESIGNS: {cast_hints}")
    if story_cue:
        parts.append(f"story beat: {story_cue}")
    if threat_hint:
        parts.insert(2, threat_hint)
    parts.extend([haunted_fx, _SD_QUALITY_DIRECTIVE, _SD_STYLE_PREFIX])
    return ", ".join(p for p in parts if p)


def _vertical_gradient(w: int, h: int, top: tuple[int, int, int], bot: tuple[int, int, int]) -> Image.Image:
    t = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None, None]
    c0 = np.array(top, dtype=np.float32)[None, None, :]
    c1 = np.array(bot, dtype=np.float32)[None, None, :]
    arr = np.broadcast_to(c0 + (c1 - c0) * t, (h, w, 3)).astype(np.uint8)
    return Image.fromarray(arr, mode="RGB")


def _add_noise_texture(img: Image.Image, strength: int = 5) -> Image.Image:
    rng = np.random.default_rng(17)
    arr = np.asarray(img, dtype=np.int16)
    noise = rng.integers(-strength, strength + 1, size=(arr.shape[0], arr.shape[1], 1), dtype=np.int16)
    return Image.fromarray(np.clip(arr + noise, 0, 255).astype(np.uint8), mode="RGB")


# ---------------------------------------------------------------------------
# Reusable 2D Comic Characters (Protagonist, Authority Guard, Threats)
# ---------------------------------------------------------------------------

def _draw_animated_character(
    draw: ImageDraw.ImageDraw,
    cx: int,
    cy: int,
    scale: float,
    pose: str,
    expr: str,
    t_norm: float,
    threat_on_right: bool = True,
) -> tuple[int, int]:
    s = scale
    phase = t_norm * 2.0 * math.pi
    breathe_y = int(round(3.5 * s * math.sin(phase * 1.5)))
    shiver_x = int(round(3.2 * s * math.sin(phase * 12.0))) if expr in ("terrified", "shocked") else 0
    cx += shiver_x
    cy += breathe_y

    foot_base_y = cy + int((98 if pose != "crouch" else 78) * s)
    draw.ellipse([cx - int(36 * s), foot_base_y - int(6 * s), cx + int(36 * s), foot_base_y + int(12 * s)], fill=(0, 0, 0, 125))

    hip_y = cy + int(42 * s)
    stride = int(16 * s * math.sin(phase * 3.0)) if pose == "walking" else 0
    crouch_dx = int(16 * s) if pose == "crouch" else 0
    lx, rx = cx - int(14 * s) - stride - crouch_dx, cx + int(14 * s) + stride + crouch_dx

    draw.line([(cx - int(11 * s), hip_y), (lx, foot_base_y)], fill=(12, 12, 14, 255), width=max(5, int(8 * s)))
    draw.line([(cx + int(11 * s), hip_y), (rx, foot_base_y)], fill=(12, 12, 14, 255), width=max(5, int(8 * s)))
    for bx in (lx, rx):
        draw.rounded_rectangle([bx - int(11 * s), foot_base_y - int(5 * s), bx + int(13 * s), foot_base_y + int(9 * s)], radius=int(5 * s), fill=(92, 58, 36, 255), outline=(14, 12, 10, 255), width=2)

    # Backpack
    draw.rounded_rectangle([cx - int(38 * s), cy - int(8 * s), cx - int(10 * s), cy + int(45 * s)], radius=int(9 * s), fill=(116, 98, 58, 255), outline=(14, 14, 16, 255), width=3)
    draw.rounded_rectangle([cx - int(35 * s), cy + int(12 * s), cx - int(15 * s), cy + int(36 * s)], radius=int(5 * s), fill=(94, 78, 44, 255), outline=(14, 14, 16, 255), width=2)

    # Olive hoodie
    draw.rounded_rectangle([cx - int(27 * s), cy - int(11 * s), cx + int(27 * s), hip_y + int(7 * s)], radius=int(13 * s), fill=(52, 86, 56, 255), outline=(12, 14, 12, 255), width=3)
    draw.chord([cx - int(24 * s), cy - int(9 * s), cx + int(24 * s), cy + int(22 * s)], start=195, end=345, fill=(74, 114, 78, 145))
    draw.line([(cx - int(5 * s), cy - int(6 * s)), (cx - int(7 * s), cy + int(12 * s))], fill=(210, 210, 200, 210), width=max(2, int(2.5 * s)))
    draw.line([(cx + int(5 * s), cy - int(6 * s)), (cx + int(7 * s), cy + int(12 * s))], fill=(210, 210, 200, 210), width=max(2, int(2.5 * s)))

    fx, fy = cx + int(48 * s), cy + int(16 * s)
    if pose == "phone":
        draw.line([(cx + int(18 * s), cy + int(4 * s)), (cx + int(42 * s), cy + int(15 * s))], fill=(12, 12, 14, 255), width=max(5, int(6.5 * s)))
        draw.rounded_rectangle([cx + int(36 * s), cy + int(1 * s), cx + int(53 * s), cy + int(27 * s)], radius=4, fill=(145, 205, 245, 255), outline=(16, 18, 22, 255), width=2)
    elif pose == "hiding":
        draw.line([(cx - int(20 * s), cy + int(5 * s)), (cx - int(4 * s), cy + int(24 * s))], fill=(12, 12, 14, 255), width=max(5, int(6.5 * s)))
        draw.line([(cx + int(20 * s), cy + int(5 * s)), (cx + int(4 * s), cy + int(24 * s))], fill=(12, 12, 14, 255), width=max(5, int(6.5 * s)))
    else:
        arm_swing = int(8 * s * math.sin(phase * 3.0)) if pose == "walking" else 0
        draw.line([(cx - int(22 * s), cy + int(4 * s)), (cx - int(35 * s), cy + int(34 * s) - arm_swing)], fill=(12, 12, 14, 255), width=max(5, int(6.5 * s)))
        sweep_dy = int(10 * s * math.sin(phase * 1.2))
        fy += sweep_dy
        draw.line([(cx + int(20 * s), cy + int(5 * s)), (fx - int(6 * s), fy)], fill=(12, 12, 14, 255), width=max(5, int(6.5 * s)))
        draw.rounded_rectangle([fx - int(12 * s), fy - int(6 * s), fx + int(6 * s), fy + int(6 * s)], radius=3, fill=(44, 48, 54, 255), outline=(12, 12, 14, 255), width=2)
        draw.ellipse([fx + int(2 * s), fy - int(7 * s), fx + int(10 * s), fy + int(7 * s)], fill=(255, 236, 165, 255))

    # Head + Beanie
    hr = int(34 * s)
    hy = cy - int(43 * s)
    draw.ellipse([cx - hr, hy - hr, cx + hr, hy + hr], fill=(238, 234, 228, 255), outline=(14, 14, 16, 255), width=4)
    draw.arc([cx - hr + 4, hy - hr + 4, cx + hr - 4, hy + hr - 4], start=110, end=250, fill=(205, 200, 195, 180), width=max(2, int(4 * s)))

    draw.chord([cx - hr - 2, hy - hr - int(12 * s), cx + hr + 2, hy + int(10 * s)], start=180, end=360, fill=(208, 102, 34, 255), outline=(14, 14, 16, 255), width=3)
    draw.line([(cx - int(12 * s), hy - hr - int(2 * s)), (cx - int(16 * s), hy - int(16 * s))], fill=(148, 66, 20, 190), width=2)
    draw.line([(cx + int(12 * s), hy - hr - int(2 * s)), (cx + int(16 * s), hy - int(16 * s))], fill=(148, 66, 20, 190), width=2)
    draw.rounded_rectangle([cx - hr - 4, hy - int(18 * s), cx + hr + 4, hy - int(2 * s)], radius=int(7 * s), fill=(226, 118, 44, 255), outline=(14, 14, 16, 255), width=3)

    blink = (0.42 < (t_norm % 1.0) < 0.47) or (0.86 < (t_norm % 1.0) < 0.90)
    look_x = int(5 * s * (1 if (threat_on_right and pose != "looking_back") else -1))
    pupil_dart = int(2.5 * s * math.sin(phase * 2.5)) if expr in ("nervous", "terrified") else 0
    for ex in (cx - int(11 * s) + look_x, cx + int(11 * s) + look_x):
        ey = hy + int(4 * s)
        if blink:
            draw.line([(ex - int(6 * s), ey), (ex + int(6 * s), ey)], fill=(14, 14, 16, 255), width=3)
        elif expr in ("shocked", "terrified", "nervous"):
            er = int(6.5 * s) if expr in ("shocked", "terrified") else int(5.0 * s)
            draw.ellipse([ex - er, ey - er, ex + er, ey + er], fill=(255, 255, 255, 255), outline=(14, 14, 16, 255), width=2)
            draw.ellipse([ex - int(2.2 * s) + pupil_dart, ey - int(2.2 * s), ex + int(2.2 * s) + pupil_dart, ey + int(2.2 * s)], fill=(14, 14, 16, 255))
        else:
            er = int(4.0 * s)
            draw.ellipse([ex - er, ey - er, ex + er, ey + er], fill=(14, 14, 16, 255))

    brow_y = hy - int(4 * s)
    if expr in ("terrified", "nervous", "shocked"):
        draw.line([(cx - int(18 * s) + look_x, brow_y + int(2 * s)), (cx - int(6 * s) + look_x, brow_y - int(3 * s))], fill=(14, 14, 16, 255), width=max(2, int(2.5 * s)))
        draw.line([(cx + int(6 * s) + look_x, brow_y - int(3 * s)), (cx + int(18 * s) + look_x, brow_y + int(2 * s))], fill=(14, 14, 16, 255), width=max(2, int(2.5 * s)))

    my = hy + int(19 * s)
    if expr == "terrified":
        draw.ellipse([cx - int(9 * s), my - int(5 * s), cx + int(9 * s), my + int(7 * s)], fill=(28, 16, 20, 255), outline=(14, 14, 16, 255), width=2)
    elif expr in ("nervous", "sweat"):
        draw.line([(cx - int(9 * s), my), (cx - int(3 * s), my + 3), (cx + int(3 * s), my - 2), (cx + int(9 * s), my + 2)], fill=(14, 14, 16, 255), width=3)
    else:
        draw.line([(cx - int(8 * s), my), (cx + int(8 * s), my)], fill=(14, 14, 16, 255), width=3)

    if expr in ("terrified", "sweat", "nervous"):
        drop_y = hy + int((2 + 16 * (t_norm % 1.0)) * s)
        sx = cx - hr + int(8 * s)
        draw.polygon([(sx, drop_y - int(7 * s)), (sx - int(4.5 * s), drop_y + int(3 * s)), (sx + int(4.5 * s), drop_y + int(3 * s))], fill=(145, 215, 250, int(230 * (1.0 - (t_norm % 1.0)))))

    return fx + int(8 * s), fy


def _draw_guard_character(draw: ImageDraw.ImageDraw, cx: int, cy: int, scale: float, leaning_right: bool = True) -> None:
    """Draw a security guard / officer in navy cap and uniform."""
    s = scale
    hip_y = cy + int(46 * s)
    foot_y = cy + int(102 * s)
    draw.line([(cx - int(11 * s), hip_y), (cx - int(15 * s), foot_y)], fill=(12, 12, 16, 255), width=max(5, int(7 * s)))
    draw.line([(cx + int(11 * s), hip_y), (cx + int(15 * s), foot_y)], fill=(12, 12, 16, 255), width=max(5, int(7 * s)))
    # Navy uniform
    draw.rounded_rectangle([cx - int(28 * s), cy - int(10 * s), cx + int(28 * s), hip_y + int(8 * s)], radius=int(10 * s), fill=(36, 48, 72, 255), outline=(12, 14, 18, 255), width=3)
    draw.rectangle([cx - int(28 * s), hip_y - int(8 * s), cx + int(28 * s), hip_y], fill=(22, 24, 28, 255))  # Belt
    draw.rectangle([cx + int(10 * s), cy - int(2 * s), cx + int(22 * s), cy + int(8 * s)], fill=(210, 175, 65, 255))  # Badge
    # Arms
    dx = int(34 * s) if leaning_right else -int(34 * s)
    draw.line([(cx + int(18 * s), cy + int(4 * s)), (cx + dx, cy + int(18 * s))], fill=(12, 12, 14, 255), width=max(4, int(6 * s)))
    # Head + peaked guard cap
    hr = int(32 * s)
    hy = cy - int(42 * s)
    draw.ellipse([cx - hr, hy - hr, cx + hr, hy + hr], fill=(235, 230, 224, 255), outline=(14, 14, 16, 255), width=4)
    draw.chord([cx - hr - 3, hy - hr - int(12 * s), cx + hr + 3, hy + int(4 * s)], start=180, end=360, fill=(32, 46, 78, 255), outline=(12, 14, 18, 255), width=3)
    draw.rectangle([cx - int(8 * s), hy - hr - int(2 * s), cx + int(36 * s), hy - int(10 * s)], fill=(22, 28, 42, 255))
    # Worried eyes
    for ex in (cx - int(8 * s), cx + int(12 * s)):
        draw.ellipse([ex - int(4 * s), hy + int(2 * s), ex + int(4 * s), hy + int(10 * s)], fill=(16, 16, 20, 255))
    draw.line([(cx - int(6 * s), hy + int(20 * s)), (cx + int(10 * s), hy + int(18 * s))], fill=(16, 16, 20, 255), width=3)


def _draw_animated_threat(draw: ImageDraw.ImageDraw, w: int, h: int, threat: dict | None, t_norm: float) -> None:
    if not threat:
        return
    kind = threat.get("kind", "shadow_far")
    sway = int(6 * math.sin(t_norm * 2.0 * math.pi))
    eye_pulse = 0.72 + 0.28 * math.sin(t_norm * 4.0 * math.pi)

    if kind == "shadow_far":
        ex, ey = int(w * (0.74 - 0.03 * t_norm)) + sway, int(h * 0.45)
        draw.ellipse([ex - 16, ey - 48, ex + 16, ey - 14], fill=(4, 5, 7, 240))
        draw.rounded_rectangle([ex - 16, ey - 16, ex + 16, ey + 72], radius=8, fill=(4, 5, 7, 235))
        a = int(255 * eye_pulse)
        draw.ellipse([ex - 9, ey - 35, ex - 3, ey - 29], fill=(235, 245, 255, a))
        draw.ellipse([ex + 3, ey - 35, ex + 9, ey - 29], fill=(235, 245, 255, a))
    elif kind == "torch_far":
        tx, ty = int(w * (0.68 - 0.08 * t_norm)), int(h * 0.52)
        draw.ellipse([tx - 11, ty - 30, tx + 11, ty - 8], fill=(5, 7, 10, 245))
        draw.polygon([(tx, ty), (tx - 160, ty + 75), (tx - 125, ty + 8)], fill=(255, 230, 145, int(110 * eye_pulse)))
    elif kind in ("entity_near", "entity_close"):
        s = (1.15 if kind == "entity_near" else 1.55) + 0.16 * t_norm
        ex, ey = int(w * (0.76 - 0.04 * t_norm)) + sway, int(h * 0.49)
        r = int(34 * s)
        draw.ellipse([ex - r, ey - r - int(55 * s), ex + r, ey + r - int(55 * s)], fill=(3, 4, 6, 250))
        draw.rounded_rectangle([ex - int(30 * s), ey - int(22 * s), ex + int(30 * s), ey + int(125 * s)], radius=16, fill=(3, 4, 6, 250))
        draw.line([(ex - int(26 * s), ey), (ex - int(66 * s), ey + int(22 * s))], fill=(3, 4, 6, 245), width=max(5, int(10 * s)))
        er = int(7.5 * s)
        col = (245, 250, 255, int(255 * eye_pulse)) if kind == "entity_near" else (255, 65, 65, int(255 * eye_pulse))
        draw.ellipse([ex - int(14 * s) - er, ey - int(58 * s) - er, ex - int(14 * s) + er, ey - int(58 * s) + er], fill=col)
        draw.ellipse([ex + int(14 * s) - er, ey - int(58 * s) - er, ex + int(14 * s) + er, ey - int(58 * s) + er], fill=col)
    elif kind == "horde_door":
        for i in range(6):
            hx = int(w * (0.34 + i * 0.064)) + int(4 * math.sin(t_norm * 8 + i))
            hy = int(h * 0.44) + (i % 2) * 14
            draw.ellipse([hx - 14, hy - 14, hx + 14, hy + 14], fill=(6, 7, 10, 245))
            draw.rectangle([hx - 12, hy + 12, hx + 12, hy + 76], fill=(6, 7, 10, 240))
            draw.ellipse([hx - 6, hy - 4, hx - 2, hy], fill=(245, 245, 250, 240))
            draw.ellipse([hx + 2, hy - 4, hx + 6, hy], fill=(245, 245, 250, 240))


# ---------------------------------------------------------------------------
# 14+ Distinct Cinematic Scene Builders (Zero Repeated Monotone Frames!)
# ---------------------------------------------------------------------------

def _build_corridor_bg(w: int, h: int, kind: str) -> Image.Image:
    is_bunker = kind == "bunker_room"
    img = _vertical_gradient(w, h, (14, 18, 24) if not is_bunker else (18, 17, 15), (8, 10, 13))
    draw = ImageDraw.Draw(img, "RGBA")
    cx, cy = w // 2, int(h * 0.45)
    bw, bh = int(w * 0.28), int(h * 0.28)
    x0, y0, x1, y1 = cx - bw // 2, cy - bh // 2, cx + bw // 2, cy + bh // 2
    draw.polygon([(0, 0), (w, 0), (x1, y0), (x0, y0)], fill=(14, 17, 22, 255))
    draw.polygon([(0, h), (w, h), (x1, y1), (x0, y1)], fill=(12, 15, 19, 255))
    draw.polygon([(0, 0), (x0, y0), (x0, y1), (0, h)], fill=(23, 28, 34, 255))
    draw.polygon([(w, 0), (x1, y0), (x1, y1), (w, h)], fill=(20, 25, 31, 255))
    for i in range(1, 6):
        t = (i / 6.0) ** 1.25
        lx, rx = int(x0 * t), int(w - (w - x1) * t)
        ly_top, ly_bot = int(y0 * t), int(h - (h - y1) * t)
        pw = max(6, int(22 * (1.0 - 0.65 * t)))
        draw.rectangle([lx - pw // 2, ly_top, lx + pw // 2, ly_bot], fill=(15, 18, 23, 220), outline=(36, 42, 50, 180))
        draw.rectangle([rx - pw // 2, ly_top, rx + pw // 2, ly_bot], fill=(13, 16, 21, 220), outline=(34, 40, 48, 180))
        draw.line([(0, ly_bot), (w, ly_bot)], fill=(38, 46, 54, 150), width=2)
    door_col = (44, 48, 54, 255) if not is_bunker else (54, 48, 42, 255)
    draw.rectangle([x0, y0, x1, y1], fill=door_col, outline=(8, 10, 12, 255), width=4)
    for sy in range(y0 + 14, y1 - 8, 18):
        draw.line([(x0 + 4, sy), (x1 - 4, sy)], fill=(24, 27, 31, 230), width=3)
    draw.rounded_rectangle([cx - 56, y0 - 34, cx + 56, y0 - 10], radius=5, fill=(140, 20, 24, 255), outline=(220, 60, 60, 255), width=2)
    return _add_noise_texture(img.convert("RGB"), strength=4)


def _build_aisle_shelves_bg(w: int, h: int) -> Image.Image:
    """Pharmacy / supermarket aisle lined with shelves, bottles, cans, and overhead fridge glow."""
    img = _vertical_gradient(w, h, (20, 26, 34), (10, 13, 17))
    draw = ImageDraw.Draw(img, "RGBA")
    # Perspective aisle shelves left & right
    for side in (-1, 1):
        for tier in range(5):
            ty0 = int(h * (0.20 + tier * 0.11))
            ty1 = ty0 + int(h * 0.085)
            x_outer = 0 if side == -1 else int(w * 0.66)
            x_inner = int(w * 0.34) if side == -1 else w
            draw.rectangle([x_outer, ty0, x_inner, ty1], fill=(28, 34, 42, 240), outline=(14, 18, 22, 255), width=3)
            # Colorful medicine/supply boxes & bottles on shelf
            colors = [(165, 58, 52), (56, 128, 155), (185, 145, 54), (72, 135, 82), (128, 92, 150)]
            for bx in range(x_outer + 14, x_inner - 24, 34):
                col = colors[(bx + tier * 7) % len(colors)]
                bh = 26 + ((bx * 3) % 24)
                draw.rounded_rectangle([bx, ty1 - bh - 4, bx + 22, ty1 - 4], radius=3, fill=(*col, 220), outline=(12, 14, 16, 230), width=2)
    # Central dark far exit door + tiled floor
    draw.rectangle([int(w * 0.36), int(h * 0.25), int(w * 0.64), int(h * 0.68)], fill=(12, 15, 19, 255), outline=(42, 48, 56, 255), width=4)
    draw.rectangle([0, int(h * 0.68), w, h], fill=(18, 22, 26, 255))
    for fy in range(int(h * 0.70), h, 42):
        draw.line([(0, fy), (w, fy)], fill=(38, 44, 52, 150), width=2)
    return _add_noise_texture(img.convert("RGB"), strength=4)


def _build_wide_exterior_crowd_bg(w: int, h: int) -> Image.Image:
    """Wide glass doors / gate looking out at night parking lot lit by warm streetlamps."""
    img = _vertical_gradient(w, h, (8, 11, 18), (18, 24, 34))
    draw = ImageDraw.Draw(img, "RGBA")
    # Night streetlamps outside
    for lx in (int(w * 0.22), int(w * 0.78)):
        draw.rectangle([lx - 4, int(h * 0.14), lx + 4, int(h * 0.56)], fill=(28, 32, 38, 255))
        draw.ellipse([lx - 90, int(h * 0.08), lx + 90, int(h * 0.28)], fill=(255, 195, 95, 48))
        draw.ellipse([lx - 18, int(h * 0.13), lx + 18, int(h * 0.18)], fill=(255, 225, 140, 245))
    # Asphalt parking lot outside + interior floor
    draw.rectangle([0, int(h * 0.56), w, int(h * 0.64)], fill=(22, 26, 32, 255))
    # Glass door frames
    draw.rectangle([int(w * 0.10), int(h * 0.20), int(w * 0.90), int(h * 0.66)], outline=(54, 62, 72, 255), width=10)
    draw.line([(w // 2, int(h * 0.20)), (w // 2, int(h * 0.66))], fill=(54, 62, 72, 255), width=10)
    # Interior foreground counters
    draw.rectangle([0, int(h * 0.66), w, h], fill=(14, 18, 22, 255))
    draw.rounded_rectangle([int(w * 0.04), int(h * 0.72), int(w * 0.38), int(h * 0.94)], radius=12, fill=(30, 36, 42, 255), outline=(10, 12, 14, 255), width=4)
    draw.rounded_rectangle([int(w * 0.62), int(h * 0.72), int(w * 0.96), int(h * 0.94)], radius=12, fill=(30, 36, 42, 255), outline=(10, 12, 14, 255), width=4)
    return _add_noise_texture(img.convert("RGB"), strength=4)


def _build_elevator_bg(w: int, h: int) -> Image.Image:
    """Close-up hospital/metro stainless steel elevator doors with glowing red floor LED indicator."""
    img = _vertical_gradient(w, h, (20, 24, 28), (12, 14, 18))
    draw = ImageDraw.Draw(img, "RGBA")
    ex0, ey0, ex1, ey1 = int(w * 0.16), int(h * 0.18), int(w * 0.84), int(h * 0.80)
    draw.rectangle([ex0 - 16, ey0 - 16, ex1 + 16, ey1], fill=(34, 38, 44, 255), outline=(12, 14, 16, 255), width=5)
    # Brushed steel left/right doors
    draw.rectangle([ex0, ey0, w // 2 - 3, ey1], fill=(64, 72, 82, 255), outline=(22, 26, 30, 255), width=3)
    draw.rectangle([w // 2 + 3, ey0, ex1, ey1], fill=(58, 66, 76, 255), outline=(22, 26, 30, 255), width=3)
    # Dark glass slit windows on elevator doors
    draw.rounded_rectangle([w // 2 - 110, ey0 + 48, w // 2 - 26, ey0 + 260], radius=10, fill=(8, 10, 14, 255), outline=(36, 40, 46, 255), width=4)
    draw.rounded_rectangle([w // 2 + 26, ey0 + 48, w // 2 + 110, ey0 + 260], radius=10, fill=(8, 10, 14, 255), outline=(36, 40, 46, 255), width=4)
    # Digital floor LED panel above doors
    draw.rounded_rectangle([w // 2 - 135, ey0 - 82, w // 2 + 135, ey0 - 24], radius=10, fill=(10, 12, 14, 255), outline=(66, 72, 78, 255), width=3)
    draw.text((w // 2 - 96, ey0 - 74), "B2 -> 03", fill=(245, 55, 55, 255), font=_load_font(40, bold=True))
    return _add_noise_texture(img.convert("RGB"), strength=4)


def _build_metro_bg(w: int, h: int) -> Image.Image:
    img = _vertical_gradient(w, h, (16, 21, 27), (9, 12, 16))
    draw = ImageDraw.Draw(img, "RGBA")
    draw.rectangle([0, 0, w, int(h * 0.18)], fill=(22, 28, 34, 255))
    win_y0, win_y1 = int(h * 0.21), int(h * 0.50)
    for i in range(4):
        wx0 = int(w * (0.05 + i * 0.235))
        wx1 = wx0 + int(w * 0.195)
        draw.rounded_rectangle([wx0 - 4, win_y0 - 4, wx1 + 4, win_y1 + 4], radius=16, fill=(44, 52, 60, 255))
        draw.rounded_rectangle([wx0, win_y0, wx1, win_y1], radius=14, fill=(6, 8, 12, 255))
    for i in range(5):
        hx = int(w * (0.11 + i * 0.195))
        draw.line([(hx, 0), (hx, int(h * 0.18))], fill=(92, 102, 112, 240), width=4)
        draw.ellipse([hx - 14, int(h * 0.175), hx + 14, int(h * 0.175) + 28], outline=(115, 125, 135, 240), width=4)
    seat_y0, seat_y1 = int(h * 0.54), int(h * 0.73)
    for i in range(3):
        sx0 = int(w * (0.06 + i * 0.305))
        draw.rounded_rectangle([sx0, seat_y0, sx0 + int(w * 0.26), seat_y1], radius=14, fill=(28, 66, 52, 255), outline=(14, 24, 20, 255), width=4)
    draw.rectangle([0, int(h * 0.73), w, h], fill=(16, 19, 22, 255))
    return _add_noise_texture(img.convert("RGB"), strength=4)


def _build_mountain_bg(w: int, h: int) -> Image.Image:
    img = _vertical_gradient(w, int(h * 0.62), (10, 16, 26), (36, 48, 62))
    full = Image.new("RGB", (w, h), (14, 18, 22))
    full.paste(img, (0, 0))
    draw = ImageDraw.Draw(full, "RGBA")
    mx, my = int(w * 0.76), int(h * 0.16)
    draw.ellipse([mx - 90, my - 90, mx + 90, my + 90], fill=(180, 205, 235, 22))
    draw.ellipse([mx - 28, my - 28, mx + 28, my + 28], fill=(238, 242, 228, 255))
    draw.ellipse([mx - 12, my - 32, mx + 36, my + 22], fill=(16, 24, 36, 255))
    draw.polygon([(0, int(h * 0.56)), (int(w * 0.24), int(h * 0.28)), (int(w * 0.48), int(h * 0.52)),
                  (int(w * 0.74), int(h * 0.24)), (w, int(h * 0.49)), (w, h), (0, h)], fill=(20, 27, 36, 255))
    for px in range(15, w, 46):
        ph = 65 + (px * 19) % 75
        by = int(h * 0.58)
        draw.polygon([(px, by - ph), (px - 22, by), (px + 22, by)], fill=(10, 15, 18, 245))
    draw.polygon([(int(w * 0.42), int(h * 0.58)), (int(w * 0.58), int(h * 0.58)),
                  (int(w * 0.96), h), (int(w * 0.04), h)], fill=(24, 27, 31, 255))
    for i in range(6):
        t0 = i / 6.0
        draw.line([(w // 2, int(h * (0.60 + 0.38 * t0))), (w // 2, int(h * (0.60 + 0.38 * (t0 + 0.075))))], fill=(195, 178, 108, 200), width=4)
    return _add_noise_texture(full, strength=4)


# ---------------------------------------------------------------------------
# Specialized Action & Close-Up Shot Renderers (Matching Reference Reels!)
# ---------------------------------------------------------------------------

def _render_pillar_ambush(w: int, h: int, t_norm: float, expr: str) -> Image.Image:
    """Over-the-shoulder close-up: protagonist beside dark pillar, breathing shadow directly behind it!"""
    img = _vertical_gradient(w, h, (12, 16, 22), (7, 9, 12)).convert("RGBA")
    draw = ImageDraw.Draw(img, "RGBA")
    # Dark store/corridor depth on left
    draw.rectangle([0, int(h * 0.22), int(w * 0.48), int(h * 0.76)], fill=(16, 20, 26, 255))
    # Huge concrete pillar dividing frame
    px0, px1 = int(w * 0.46), int(w * 0.68)
    draw.rectangle([px0, 0, px1, h], fill=(32, 37, 44, 255), outline=(10, 12, 15, 255), width=5)
    # Creeping shadow entity leaning out from behind pillar!
    lean = int(18 * math.sin(t_norm * math.pi))
    sx = px0 - 34 - lean
    sy = int(h * 0.38)
    draw.ellipse([sx - 44, sy - 64, sx + 44, sy + 24], fill=(4, 5, 7, 250))
    draw.rounded_rectangle([sx - 40, sy + 18, sx + 48, int(h * 0.85)], radius=18, fill=(4, 5, 7, 250))
    eye_a = int(180 + 75 * math.sin(t_norm * 4 * math.pi))
    draw.ellipse([sx - 20, sy - 28, sx - 8, sy - 16], fill=(245, 250, 255, eye_a))
    draw.ellipse([sx + 6, sy - 28, sx + 18, sy - 16], fill=(245, 250, 255, eye_a))
    # Protagonist large on right foreground looking forward/unaware or terrified!
    _draw_animated_character(draw, cx=int(w * 0.72), cy=int(h * 0.56), scale=2.2 if h > w else 1.8, pose="hiding", expr=expr, t_norm=t_norm, threat_on_right=False)
    return img


def _render_shutter_peek_low(w: int, h: int, t_norm: float) -> Image.Image:
    """Low-angle crouch peeking through horizontal metal shutter gap at crooked-neck zombie outside."""
    img = _vertical_gradient(w, h, (26, 32, 40), (14, 18, 24)).convert("RGBA")
    draw = ImageDraw.Draw(img, "RGBA")
    # Outside foggy parking lot visible through narrow middle slit (y=36%..54%)
    slit_y0, slit_y1 = int(h * 0.34), int(h * 0.54)
    draw.rectangle([0, slit_y0, w, slit_y1], fill=(38, 48, 58, 255))
    # Crooked-neck zombie standing outside in slit
    zx = int(w * (0.38 + 0.04 * math.sin(t_norm * 2 * math.pi)))
    zy = int(h * 0.43)
    draw.ellipse([zx - 26, zy - 38, zx + 26, zy + 14], fill=(215, 215, 210, 240), outline=(12, 14, 16, 255), width=3)
    draw.ellipse([zx - 12, zy - 18, zx - 4, zy - 10], fill=(12, 12, 16, 255))
    draw.ellipse([zx + 4, zy - 14, zx + 12, zy - 6], fill=(12, 12, 16, 255))
    draw.line([(zx, zy + 14), (zx - 6, slit_y1)], fill=(12, 14, 18, 255), width=14)
    # Heavy metal shutter slats above and below slit
    draw.rectangle([0, 0, w, slit_y0], fill=(42, 46, 52, 255), outline=(14, 16, 20, 255), width=6)
    for sy in range(20, slit_y0, 32):
        draw.line([(0, sy), (w, sy)], fill=(24, 27, 31, 230), width=4)
    draw.rectangle([0, slit_y1, w, h], fill=(20, 23, 28, 255))
    # Protagonist silhouette close-up on right crouching to peek
    _draw_animated_character(draw, cx=int(w * 0.76), cy=int(h * 0.64), scale=2.3 if h > w else 1.85, pose="crouch", expr="terrified", t_norm=t_norm, threat_on_right=False)
    return img


def _render_shutter_breach_hand(w: int, h: int, t_norm: float) -> Image.Image:
    """Dramatic close-up of bent shutter corner with decayed zombie hand reaching inside!"""
    img = _vertical_gradient(w, h, (24, 27, 32), (14, 16, 20)).convert("RGBA")
    draw = ImageDraw.Draw(img, "RGBA")
    # Perspective tiled floor
    draw.rectangle([0, int(h * 0.56), w, h], fill=(32, 36, 40, 255))
    for fy in range(int(h * 0.58), h, 52):
        draw.line([(0, fy), (w, fy)], fill=(18, 20, 24, 210), width=3)
    # Bent metal shutter on left
    bent_h = int(h * 0.62)
    draw.polygon([(0, 0), (int(w * 0.52), 0), (int(w * 0.48), bent_h - 48), (0, bent_h)], fill=(54, 58, 64, 255), outline=(14, 16, 18, 255))
    for sy in range(28, bent_h - 30, 36):
        draw.line([(0, sy), (int(w * 0.49), sy - 10)], fill=(26, 29, 34, 220), width=4)
    # Creeping zombie hand extending from beneath bent shutter!
    reach = int(75 * t_norm)
    hx = int(w * 0.25) + reach
    hy = int(h * 0.66)
    draw.polygon([(0, hy + 20), (hx, hy - 14), (hx + 18, hy + 22), (0, hy + 58)], fill=(96, 108, 86, 255), outline=(12, 14, 12, 255))
    # Jagged claws
    for f_i in range(4):
        fy = hy - 12 + f_i * 12
        draw.line([(hx + 8, fy), (hx + 58 + (f_i % 2) * 14, fy - 6 + f_i * 4)], fill=(86, 98, 76, 255), width=10)
        draw.line([(hx + 8, fy), (hx + 58 + (f_i % 2) * 14, fy - 6 + f_i * 4)], fill=(14, 16, 14, 255), width=2)
    return img


def _render_whisper_two_shot(w: int, h: int, t_norm: float) -> Image.Image:
    """Dramatic 2-shot: security guard leaning in whispering urgently to protagonist."""
    img = _vertical_gradient(w, h, (20, 24, 30), (10, 12, 16)).convert("RGBA")
    draw = ImageDraw.Draw(img, "RGBA")
    # Overhead warm spotlight cone
    draw.polygon([(w // 2 - 90, 0), (w // 2 + 90, 0), (int(w * 0.85), h), (int(w * 0.15), h)], fill=(240, 210, 145, 26))
    _draw_guard_character(draw, cx=int(w * 0.34), cy=int(h * 0.56), scale=2.0 if h > w else 1.7, leaning_right=True)
    _draw_animated_character(draw, cx=int(w * 0.68), cy=int(h * 0.57), scale=1.95 if h > w else 1.65, pose="hiding", expr="nervous", t_norm=t_norm, threat_on_right=False)
    return img


def _render_phone_drop_impact(w: int, h: int, t_norm: float) -> Image.Image:
    """Dramatic low-angle floor shot: smartphone glowing & ringing on floor with shock rings!"""
    img = _vertical_gradient(w, h, (16, 20, 26), (26, 30, 36)).convert("RGBA")
    draw = ImageDraw.Draw(img, "RGBA")
    draw.rectangle([0, int(h * 0.45), w, h], fill=(28, 32, 38, 255))
    for fy in range(int(h * 0.48), h, 56):
        draw.line([(0, fy), (w, fy)], fill=(14, 16, 20, 200), width=3)
    # Terrified protagonist & guard in blurry far background
    _draw_animated_character(draw, cx=int(w * 0.28), cy=int(h * 0.36), scale=1.1, pose="hiding", expr="terrified", t_norm=t_norm)
    # Smartphone falling / vibrating on floor center
    px, py = w // 2 + int(6 * math.sin(t_norm * 36.0)), int(h * 0.68)
    for r_i in range(3):
        rad = int(110 + ((t_norm * 180 + r_i * 60) % 180))
        a = int(190 * (1.0 - (rad - 110) / 180.0))
        draw.ellipse([px - rad, py - rad // 2, px + rad, py + rad // 2], outline=(120, 200, 255, max(0, a)), width=4)
    draw.polygon([(px - 58, py - 24), (px + 44, py - 38), (px + 66, py + 24), (px - 38, py + 38)], fill=(165, 220, 255, 255), outline=(14, 18, 24, 255))
    return img


def _render_face_closeup_fear(w: int, h: int, t_norm: float, expr: str) -> Image.Image:
    """Tight dramatic close-up of protagonist's terrified face with pulsing red/amber rim light."""
    img = _vertical_gradient(w, h, (10, 12, 18), (6, 7, 10)).convert("RGBA")
    draw = ImageDraw.Draw(img, "RGBA")
    # Red emergency rim glow
    glow_a = int(55 + 35 * math.sin(t_norm * 6 * math.pi))
    draw.ellipse([int(w * 0.10), int(h * 0.15), int(w * 0.90), int(h * 0.85)], fill=(190, 24, 28, glow_a))
    _draw_animated_character(draw, cx=int(w * 0.46), cy=int(h * 0.62), scale=3.4 if h > w else 2.6, pose="looking_back", expr=expr or "terrified", t_norm=t_norm, threat_on_right=True)
    return img


def _render_phone_pov(w: int, h: int, hud: dict, t_norm: float) -> Image.Image:
    img = _vertical_gradient(w, h, (10, 13, 20), (5, 7, 11)).convert("RGBA")
    draw = ImageDraw.Draw(img, "RGBA")
    vib = int(4 * math.sin(t_norm * 36.0)) if t_norm < 0.25 else 0
    pw, ph = int(min(w * 0.78, 620)), int(min(h * 0.76, 1040))
    px0, py0 = (w - pw) // 2 + vib, (h - ph) // 2
    draw.rounded_rectangle([px0 - 18, py0 - 18, px0 + pw + 18, py0 + ph + 18], radius=48, fill=(45, 95, 145, 42))
    draw.rounded_rectangle([px0, py0, px0 + pw, py0 + ph], radius=38, fill=(18, 24, 34, 255), outline=(82, 96, 118, 255), width=6)
    draw.rounded_rectangle([px0 + 18, py0 + 26, px0 + pw - 18, py0 + 106], radius=16, fill=(30, 40, 54, 255))
    draw.text((px0 + 40, py0 + 48), f"<-  {hud.get('phone_from', 'UNKNOWN')}", fill=(240, 244, 250, 255), font=_load_font(34, bold=True))
    f_msg = _load_font(28, bold=False)
    cy = py0 + 145
    for idx, msg in enumerate(hud.get("phone_msgs", ["..."])):
        if idx > 0 and t_norm < 0.35:
            continue
        words = msg.split()
        lines, cur = [], ""
        for wd in words:
            test = (cur + " " + wd).strip()
            if len(test) > 28 and cur:
                lines.append(cur); cur = wd
            else:
                cur = test
        if cur:
            lines.append(cur)
        bh = 36 + len(lines) * 38
        draw.rounded_rectangle([px0 + 34, cy, px0 + pw - 60, cy + bh], radius=18, fill=(44, 58, 74, 255), outline=(72, 92, 116, 160), width=2)
        for li, line in enumerate(lines):
            draw.text((px0 + 54, cy + 16 + li * 38), line, fill=(245, 245, 248, 255), font=f_msg)
        cy += bh + 22
    return img


def _render_clipboard_note(w: int, h: int, hud: dict) -> Image.Image:
    img = _vertical_gradient(w, h, (18, 15, 14), (8, 7, 7)).convert("RGBA")
    draw = ImageDraw.Draw(img, "RGBA")
    cw, ch = int(min(w * 0.80, 720)), int(min(h * 0.70, 900))
    cx0, cy0 = (w - cw) // 2, (h - ch) // 2
    draw.rounded_rectangle([cx0, cy0, cx0 + cw, cy0 + ch], radius=22, fill=(74, 48, 30, 255), outline=(22, 14, 10, 255), width=6)
    draw.rectangle([cx0 + 26, cy0 + 44, cx0 + cw - 26, cy0 + ch - 26], fill=(224, 218, 206, 255), outline=(140, 130, 118, 255), width=3)
    draw.rounded_rectangle([cx0 + cw // 2 - 90, cy0 - 14, cx0 + cw // 2 + 90, cy0 + 52], radius=12, fill=(130, 136, 142, 255), outline=(40, 42, 46, 255), width=4)
    for ry in range(cy0 + 130, cy0 + ch - 50, 48):
        draw.line([(cx0 + 44, ry), (cx0 + cw - 44, ry)], fill=(175, 195, 215, 255), width=2)
    draw.text((cx0 + 54, cy0 + 84), hud.get("note_title", "LOG")[:26], fill=(42, 42, 46, 255), font=_load_font(38, bold=True))
    max_text_w = cw - 108
    cur_y = cy0 + 170
    for ln in hud.get("note_lines", []):
        col = (168, 22, 22, 255) if any(k in ln.upper() for k in ("2", "DO NOT", "LOCK", "RULE", "NO ")) else (24, 24, 28, 255)
        f_size = 44
        f_line = _load_font(f_size, bold=True)
        while f_size > 22 and draw.textbbox((0, 0), ln, font=f_line)[2] > max_text_w:
            f_size -= 4
            f_line = _load_font(f_size, bold=True)
        draw.text((cx0 + 54, cur_y), ln, fill=col, font=f_line)
        cur_y += f_size + 34
    return img


def _draw_hud_and_caption(
    draw: ImageDraw.ImageDraw,
    w: int,
    h: int,
    hud: dict,
    subtitle: str | None,
    t_norm: float,
    is_short: bool,
    t_caption: float | None = None,
) -> None:
    if hud:
        f_clk = _load_font(38 if is_short else 42, bold=True)
        f_rule = _load_font(32 if is_short else 38, bold=True)
        if "clock" in hud:
            cw, ch = 175, 62
            x0, y0 = w - cw - 60, 66
            draw.rounded_rectangle([x0, y0, x0 + cw, y0 + ch], radius=10, fill=(10, 14, 12, 220), outline=(72, 86, 76, 255), width=3)
            draw.text((x0 + 22, y0 + 9), hud["clock"], fill=(115, 245, 130, 255), font=f_clk)
        if "alert" in hud:
            aw, ah = 370, 56
            x0, y0 = 60, 66
            alpha_p = int(200 + 50 * math.sin(t_norm * 6 * math.pi))
            draw.rounded_rectangle([x0, y0, x0 + aw, y0 + ah], radius=10, fill=(145, 18, 22, alpha_p), outline=(245, 90, 90, 255), width=2)
            draw.text((x0 + 20, y0 + 10), hud["alert"], fill=(255, 245, 245, 255), font=_load_font(28, bold=True))
        if "rule" in hud:
            rw, rh = int(w * 0.82), 72
            x0, y0 = (w - rw) // 2, int(h * 0.16)
            draw.rounded_rectangle([x0, y0, x0 + rw, y0 + rh], radius=14, fill=(14, 16, 22, 225), outline=(228, 130, 50, 255), width=3)
            draw.text((x0 + 26, y0 + 16), hud["rule"], fill=(255, 224, 175, 255), font=f_rule)
        if "cliffhanger" in hud:
            cw, ch = int(w * 0.84), 104
            x0, y0 = (w - cw) // 2, int(h * 0.66)
            pulse_c = 4 if int(t_norm * 5) % 2 == 0 else 6
            draw.rounded_rectangle([x0, y0, x0 + cw, y0 + ch], radius=18, fill=(165, 16, 22, 240), outline=(255, 226, 110, 255), width=pulse_c)
            draw.text((x0 + 28, y0 + 14), "TO BE CONTINUED...", fill=(255, 226, 110, 255), font=_load_font(22, bold=True))
            draw.text((x0 + 28, y0 + 44), str(hud["cliffhanger"])[:30], fill=(255, 255, 255, 255), font=_load_font(34 if is_short else 38, bold=True))
        if "option_a" in hud and "option_b" in hud:
            bw, bh = int(w * 0.42), 92
            y0 = int(h * 0.72)
            xa, xb = int(w * 0.06), w - int(w * 0.06) - bw
            pulse_w = 4 if int(t_norm * 4) % 2 == 0 else 6
            draw.rounded_rectangle([xa, y0, xa + bw, y0 + bh], radius=22, fill=(192, 34, 34, 245), outline=(255, 255, 255, 255), width=pulse_w)
            draw.rounded_rectangle([xb, y0, xb + bw, y0 + bh], radius=22, fill=(34, 148, 66, 245), outline=(255, 255, 255, 255), width=pulse_w)
            fa = _load_font(28 if is_short else 32, bold=True)
            opt_a = hud["option_a"].removeprefix("A:").removeprefix("Option A:").strip()
            opt_b = hud["option_b"].removeprefix("B:").removeprefix("Option B:").strip()
            draw.text((xa + 22, y0 + 12), "OPTION A", fill=(255, 235, 235, 255), font=fa)
            draw.text((xa + 22, y0 + 48), opt_a[:22], fill=(255, 255, 255, 255), font=_load_font(20, bold=True))
            draw.text((xb + 22, y0 + 12), "OPTION B", fill=(235, 255, 235, 255), font=fa)
            draw.text((xb + 22, y0 + 48), opt_b[:22], fill=(255, 255, 255, 255), font=_load_font(20, bold=True))

    if subtitle:
        font = _load_font(40 if is_short else 38, bold=True)
        font_pop = _load_font(44 if is_short else 42, bold=True)
        max_chars = 26 if is_short else 46
        words = subtitle.strip().split()
        t_cap = max(0.0, min(0.999, t_norm if t_caption is None else t_caption))
        if words:
            weights = [max(2, len("".join(c for c in wd if c.isalnum())) or len(wd)) for wd in words]
            total_wt = sum(weights)
            target_wt = t_cap * total_wt
            acc_wt = 0
            active_idx = len(words) - 1
            for wi, wt in enumerate(weights):
                acc_wt += wt
                if target_wt <= acc_wt:
                    active_idx = wi
                    break
            # Display crisp 4-word Shorts chunks so long sentences stay punchy & synced to speech
            chunk_size = 4 if is_short else 7
            chunk_start = (active_idx // chunk_size) * chunk_size
            chunk_words = list(enumerate(words[chunk_start:chunk_start + chunk_size], start=chunk_start))
        else:
            active_idx = 0
            chunk_words = []
        lines: list[list[tuple[int, str]]] = []
        cur: list[tuple[int, str]] = []
        cur_len = 0
        for w_idx, wd in chunk_words:
            add_len = len(wd) + (1 if cur else 0)
            if cur_len + add_len > max_chars and cur:
                lines.append(cur)
                cur = [(w_idx, wd)]
                cur_len = len(wd)
            else:
                cur.append((w_idx, wd))
                cur_len += add_len
        if cur:
            lines.append(cur)
        shock_words = {"bachao", "mat", "bhaago", "zombie", "zombies", "chudail", "bhoot", "part", "rule", "raaz", "kaun"}
        line_h = 54 if is_short else 48
        # Place Shorts captions at 0.77*h above YouTube/IG bottom title & button overlays
        y_start = int(h * (0.77 if is_short else 0.90)) - len(lines) * line_h

        # Subtle dark backdrop behind the subtitle block for high contrast on bright flashes
        max_lw = 0
        for ln in lines:
            txt_ln = " ".join(wd for _, wd in ln)
            bb = draw.textbbox((0, 0), txt_ln, font=font)
            max_lw = max(max_lw, bb[2] - bb[0])
        if max_lw > 0 and lines:
            pad_x, pad_y = 22, 10
            bx0 = max(12, (w - max_lw) // 2 - pad_x)
            bx1 = min(w - 12, (w + max_lw) // 2 + pad_x)
            by0 = max(12, y_start - pad_y)
            by1 = min(h - 12, y_start + len(lines) * line_h + pad_y - 6)
            draw.rounded_rectangle([bx0, by0, bx1, by1], radius=16, fill=(8, 10, 14, 150))

        for l_idx, ln in enumerate(lines):
            # Measure total width using each word's font so active word stays centered cleanly
            widths: list[tuple[int, str, ImageFont.FreeTypeFont | ImageFont.ImageFont, int]] = []
            space_w = draw.textbbox((0, 0), " ", font=font)[2]
            total_w = 0
            for j, (w_idx, wd) in enumerate(ln):
                wf = font_pop if w_idx == active_idx else font
                ww = draw.textbbox((0, 0), wd, font=wf)[2] - draw.textbbox((0, 0), wd, font=wf)[0]
                widths.append((w_idx, wd, wf, ww))
                total_w += ww + (space_w if j > 0 else 0)
            cx = (w - total_w) // 2
            ty = y_start + l_idx * line_h
            for w_idx, wd, wf, ww in widths:
                wy = ty - (3 if w_idx == active_idx else 0)
                clean_key = "".join(c for c in wd.lower() if c.isalnum())
                if w_idx == active_idx:
                    fill_col = (255, 110, 75, 255) if clean_key in shock_words else (255, 214, 64, 255)
                elif w_idx < active_idx:
                    fill_col = (248, 244, 232, 255)
                else:
                    fill_col = (210, 212, 218, 225)
                for ox in (-3, 0, 3):
                    for oy in (-3, 0, 3):
                        if ox or oy:
                            draw.text((cx + ox, wy + oy), wd, fill=(0, 0, 0, 240), font=wf)
                draw.text((cx, wy), wd, fill=fill_col, font=wf)
                cx += ww + space_w


class SceneAnimationRenderer:
    """Fast 24fps multi-scene 2D comic animation renderer with cached mist & vignette."""

    def __init__(self, width: int, height: int):
        self.w = width
        self.h = height
        self.is_short = height > width
        self._bg_cache: dict[str, Image.Image] = {}

        # Precompute vignette once
        yy, xx = np.mgrid[0:height, 0:width]
        dx = (xx - width / 2.0) / (width / 2.0)
        dy = (yy - height / 2.0) / (height / 2.0)
        dist = np.sqrt(dx * dx + dy * dy)
        vig = np.clip((dist - 0.55) / 0.75, 0.0, 1.0) ** 1.6 * 0.62
        self._vig_scale = (1.0 - vig)[:, :, None].astype(np.float32)

        # Precompute soft blurred volumetric fog sprite ONCE (zero per-frame blur overhead!)
        fog = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        fd = ImageDraw.Draw(fog, "RGBA")
        fd.ellipse([-120, int(height * 0.58), int(width * 0.65), int(height * 0.82)], fill=(120, 140, 160, 26))
        fd.ellipse([int(width * 0.35), int(height * 0.64), width + 140, int(height * 0.88)], fill=(100, 120, 142, 22))
        self._fog_arr = np.asarray(fog.filter(ImageFilter.GaussianBlur(radius=42)), dtype=np.uint8)
        fa0 = self._fog_arr[:, :, 3:4].astype(np.float32) / 255.0
        self._fog_rgb_f = self._fog_arr[:, :, :3].astype(np.float32) * fa0
        self._fog_inv = 1.0 - fa0

    def _get_bg(self, scene: str) -> Image.Image:
        if scene not in self._bg_cache:
            if scene == "metro_train":
                self._bg_cache[scene] = _build_metro_bg(self.w, self.h)
            elif scene == "mountain_road":
                self._bg_cache[scene] = _build_mountain_bg(self.w, self.h)
            elif scene == "aisle_shelves":
                self._bg_cache[scene] = _build_aisle_shelves_bg(self.w, self.h)
            elif scene == "wide_exterior_crowd":
                self._bg_cache[scene] = _build_wide_exterior_crowd_bg(self.w, self.h)
            elif scene == "elevator_doors":
                self._bg_cache[scene] = _build_elevator_bg(self.w, self.h)
            else:
                self._bg_cache[scene] = _build_corridor_bg(self.w, self.h, kind=scene)
        return self._bg_cache[scene]

    def render_frame(self, beat: dict[str, Any], t_norm: float, subtitle: str | None, t_caption: float | None = None, beat_idx: int = -1) -> np.ndarray:
        w, h = self.w, self.h
        scene = beat.get("scene", "hospital_corridor")
        hud = beat.get("hud") or {}
        prot = beat.get("protagonist") or {}
        expr = prot.get("expr", "nervous")

        # Dedicated close-up & special POV scenes
        if scene == "phone_pov":
            base = _render_phone_pov(w, h, hud, t_norm)
            _draw_hud_and_caption(ImageDraw.Draw(base, "RGBA"), w, h, {}, subtitle, t_norm, self.is_short)
            return np.clip(np.asarray(base.convert("RGB"), dtype=np.float32) * self._vig_scale, 0, 255).astype(np.uint8)
        if scene == "clipboard_note":
            base = _render_clipboard_note(w, h, hud)
            _draw_hud_and_caption(ImageDraw.Draw(base, "RGBA"), w, h, {}, subtitle, t_norm, self.is_short)
            return np.clip(np.asarray(base.convert("RGB"), dtype=np.float32) * self._vig_scale, 0, 255).astype(np.uint8)

        if scene == "pillar_ambush":
            base = _render_pillar_ambush(w, h, t_norm, expr)
        elif scene == "shutter_peek_low":
            base = _render_shutter_peek_low(w, h, t_norm)
        elif scene == "shutter_breach_hand":
            base = _render_shutter_breach_hand(w, h, t_norm)
        elif scene == "whisper_two_shot":
            base = _render_whisper_two_shot(w, h, t_norm)
        elif scene == "phone_drop_impact":
            base = _render_phone_drop_impact(w, h, t_norm)
        elif scene == "face_closeup_fear":
            base = _render_face_closeup_fear(w, h, t_norm, expr)
        else:
            base = self._get_bg(scene).copy().convert("RGBA")
            draw = ImageDraw.Draw(base, "RGBA")
            cam = beat.get("camera", "zoom_in")
            flicker = (cam in ("shake", "pulse") or beat.get("sfx") in ("sting", "slam")) and (0.30 < (t_norm % 0.5) < 0.36)
            if scene not in ("mountain_road", "wide_exterior_crowd"):
                tube_a = 28 if flicker else 190
                draw.polygon([(w // 2 - 52, 8), (w // 2 + 52, 8), (w // 2 + 22, int(h * 0.28)), (w // 2 - 22, int(h * 0.28))], fill=(255, 225, 160, tube_a))

            _draw_animated_threat(draw, w, h, beat.get("threat"), t_norm=t_norm)
            scale = 1.65 if self.is_short else 1.50
            px = int(w * (0.31 + (0.04 * t_norm if prot.get("pose") == "walking" else 0.0)))
            py = int(h * (0.58 if self.is_short else 0.56))
            fx, fy = _draw_animated_character(
                draw, cx=px, cy=py, scale=scale,
                pose=prot.get("pose", "standing"),
                expr=expr, t_norm=t_norm,
                threat_on_right=bool(beat.get("threat")),
            )
            if prot.get("flashlight", True) and prot.get("pose") not in ("hiding", "phone"):
                cone_a = 24 if flicker else 68
                sweep_y = int(60 * math.sin(t_norm * 2.4 * math.pi))
                draw.polygon([(fx, fy), (w, fy - 210 + sweep_y), (w, fy + 260 + sweep_y)], fill=(255, 232, 155, cone_a))
                for m in range(7):
                    mt = (t_norm * 0.6 + m * 0.14) % 1.0
                    mx = int(fx + (w - fx) * (0.15 + 0.75 * mt))
                    my = int(fy + sweep_y * mt + 55 * math.sin(m * 2.1 + t_norm * 5))
                    draw.ellipse([mx - 2, my - 2, mx + 2, my + 2], fill=(255, 245, 200, 150))

        rgb_rgba = np.asarray(base, dtype=np.uint8)
        return self._postprocess_motion_and_hud(rgb_rgba[:, :, :3], beat, t_norm, subtitle, t_caption=t_caption, beat_idx=beat_idx)

    def render_ai_frame(self, ai_rgb: np.ndarray, beat: dict[str, Any], t_norm: float, subtitle: str | None, t_caption: float | None = None, beat_idx: int = -1) -> np.ndarray:
        """Animate an illustrated keyframe at 24fps with impact shakes, shiver/breath FX, flashlight & HUD."""

        rgb = ai_rgb
        cam = beat.get("camera", "zoom_in")
        sfx = beat.get("sfx")
        flicker = (cam in ("shake", "pulse") or sfx in ("sting", "slam")) and (0.30 < (t_norm % 0.45) < 0.36)
        if flicker:
            rgb = np.clip(rgb.astype(np.float32) * 0.76, 0, 255).astype(np.uint8)

        # Impact flash & crimson strobe on sudden SLAM/sting/jumpscare entrance frames
        is_jump = bool(beat.get("jumpscare")) or (sfx in ("slam", "sting", "shriek"))
        if is_jump and t_norm < 0.20:
            strobe = 1.0 + 0.52 * (1.0 - t_norm / 0.20) * (1.0 if int(t_norm * 30) % 2 == 0 else 0.55)
            tint = rgb.astype(np.float32) * strobe
            if beat.get("jumpscare"):
                tint[:, :, 0] = np.clip(tint[:, :, 0] * 1.25, 0, 255)
            rgb = np.clip(tint, 0, 255).astype(np.uint8)
        elif sfx in ("sting", "shriek") or (beat.get("hud") or {}).get("alert"):
            pulse = 0.06 + 0.09 * (0.5 + 0.5 * math.sin(t_norm * 12.0))
            tint = rgb.astype(np.float32)
            tint[:, :, 0] = np.clip(tint[:, :, 0] * (1.0 + pulse * 1.7), 0, 255)
            tint[:, :, 1] = tint[:, :, 1] * (1.0 - pulse * 0.45)
            tint[:, :, 2] = tint[:, :, 2] * (1.0 - pulse * 0.45)
            rgb = tint.astype(np.uint8)
        else:
            # Subtle cold midnight horror grade so every AI panel feels moody & cohesive
            grade = rgb.astype(np.float32)
            grade[:, :, 0] = np.clip(grade[:, :, 0] * 0.93, 0, 255)
            grade[:, :, 1] = np.clip(grade[:, :, 1] * 0.97, 0, 255)
            grade[:, :, 2] = np.clip(grade[:, :, 2] * 1.04, 0, 255)
            rgb = grade.astype(np.uint8)
        return self._postprocess_motion_and_hud(rgb, beat, t_norm, subtitle, t_caption=t_caption, beat_idx=beat_idx)

    def _postprocess_motion_and_hud(
        self,
        base_rgb: np.ndarray,
        beat: dict[str, Any],
        t_norm: float,
        subtitle: str | None,
        t_caption: float | None = None,
        beat_idx: int = -1,
    ) -> np.ndarray:
        w, h = self.w, self.h
        hud = beat.get("hud") or {}

        rgb = base_rgb
        if beat.get("mist") or (beat.get("scene") == "mountain_fog_trail" and "visible_cast" not in beat):
            shift_x = int(t_norm * 180) % w
            fog_rgb = np.roll(self._fog_rgb_f, shift_x, axis=1)
            fog_inv = np.roll(self._fog_inv, shift_x, axis=1)
            rgb = np.clip(base_rgb.astype(np.float32) * fog_inv + fog_rgb, 0, 255).astype(np.uint8)

        # Smooth cubic-out + handheld breathing camera motion so every beat feels alive
        eased = 1.0 - (1.0 - t_norm) ** 3
        smooth = t_norm * t_norm * (3.0 - 2.0 * t_norm)
        breath = 0.005 * math.sin(t_norm * 2.0 * math.pi)
        cam = beat.get("camera", "zoom_in")
        if beat_idx == 0 and cam == "hold":
            cam = "zoom_in"
        zoom = 1.0 + (0.16 if beat_idx == 0 else 0.13) * eased + breath
        dx_pan, dy_pan = 0.0, 0.0
        if cam == "hold":
            zoom = 1.01 + 0.025 * smooth + breath
        elif cam == "zoom_out":
            zoom = 1.16 - 0.13 * eased + breath
        elif cam == "pan_left":
            zoom = 1.14; dx_pan = (0.5 - smooth) * w * 0.11
        elif cam in ("pan_right", "tracking"):
            zoom = 1.14; dx_pan = (smooth - 0.5) * w * 0.11
        if cam == "shake" or beat.get("jumpscare"):
            zoom = 1.28 if beat.get("jumpscare") and t_norm < 0.30 else 1.14
            amp = 22.0 if beat.get("jumpscare") else 14.0
            dx_pan = amp * math.sin(t_norm * 48.0); dy_pan = (amp * 0.65) * math.cos(t_norm * 54.0)
        elif cam == "pulse":
            zoom = 1.06 + 0.055 * abs(math.sin(t_norm * 4.5 * math.pi))
        if t_norm >= 0.52 and cam in ("zoom_in", "pulse") and beat.get("threat"):
            zoom = 1.24 + 0.06 * (t_norm - 0.52)
            dx_pan = w * 0.04

        cw, ch = w / zoom, h / zoom
        x0 = max(0.0, min(w - cw, (w - cw) / 2.0 + dx_pan))
        y0 = max(0.0, min(h - ch, (h - ch) / 2.0 + dy_pan))
        crop = rgb[int(y0):int(y0 + ch), int(x0):int(x0 + cw)]
        if crop.shape[0] != h or crop.shape[1] != w:
            rgb = cv2.resize(crop, (w, h), interpolation=cv2.INTER_LINEAR)

        rgb = np.clip(rgb.astype(np.float32) * self._vig_scale, 0, 255).astype(np.uint8)
        final_im = Image.fromarray(rgb, mode="RGB").convert("RGBA")
        draw = ImageDraw.Draw(final_im, "RGBA")

        # Animated atmospheric dust motes / speed tension particles
        if (beat.get("protagonist") or {}).get("flashlight"):
            for m in range(8):
                mt = (t_norm * 0.75 + m * 0.125) % 1.0
                mx = int(w * (0.15 + 0.70 * mt))
                my = int(h * (0.28 + 0.42 * ((m * 0.23 + mt * 0.25) % 1.0)) + 16 * math.sin(t_norm * 8 + m))
                draw.ellipse([mx - 2, my - 2, mx + 2, my + 2], fill=(255, 240, 185, 130))

        # Comic shiver/tension lines on scared reaction shots
        if (beat.get("protagonist") or {}).get("expr") in ("terrified", "shocked") and beat.get("sfx") in ("slam", "sting", "breath"):
            off = int(5 * math.sin(t_norm * 40.0))
            for k in range(3):
                yy_s = int(h * (0.26 + k * 0.08))
                draw.line([(28, yy_s + off), (72, yy_s - off)], fill=(255, 255, 255, 120), width=3)
                draw.line([(w - 28, yy_s - off), (w - 72, yy_s + off)], fill=(255, 255, 255, 120), width=3)

        _draw_hud_and_caption(draw, w, h, hud, subtitle, t_norm, self.is_short, t_caption=t_caption)
        return np.asarray(final_im.convert("RGB"), dtype=np.uint8)


def _resolve_custom_frame(custom_dir: Path | None, idx: int) -> Path | None:
    if not custom_dir or not custom_dir.exists():
        return None
    exts = (".png", ".jpg", ".jpeg", ".webp")
    return _matching_asset(custom_dir, idx, exts, images=True)


def _matching_asset(folder: Path, idx: int, extensions: tuple[str, ...], *, images: bool) -> Path | None:
    """Keep holes in numbered asset collections instead of moving the next shot up."""
    assets = sorted(p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in extensions)
    prefixes = ("beat_", "", "scene_", "twin_scene_") if images else ("clip_", "beat_", "")
    numbered = {}
    for path in assets:
        match = re.match(r"(beat_|clip_|scene_|twin_scene_|^)(\d+)", path.stem.lower())
        if match and match[1] in prefixes:
            numbered.setdefault((match[1], int(match[2])), path)
    if not numbered:
        return assets[idx] if idx < len(assets) else None
    for prefix in prefixes:
        number = idx + 1 if prefix in ("scene_", "twin_scene_") else idx
        if (prefix, number) in numbered:
            return numbered[prefix, number]
    return None


def _text_insert(beat: dict) -> bool:
    # These inserts carry literal clues. The compositor draws the exact words.
    hud = beat.get("hud") or {}
    field = {"phone_pov": "phone_msgs", "clipboard_note": "note_lines"}.get(beat.get("scene"))
    return bool(field and hud.get(field) and not beat.get("characters"))


def generate_story_frames(
    beats: list[dict[str, Any]],
    frames_dir: Path,
    width: int,
    height: int,
    visual_backend: str = "twin_only",
    frames_per_beat: int = 1,
    custom_frames_dir: Path | None = None,
    series_id: str | None = None,
) -> list[list[Path]]:
    """Generate per-beat keyframes strictly conditioned on hero_ref.png via Cloud AI (same output locally & in cloud)."""
    frames_dir.mkdir(parents=True, exist_ok=True)
    cfg = load_config().get("production", {})
    renderer = SceneAnimationRenderer(width, height)
    hero_rel = cfg.get("hero_ref_image")
    hero_path = (ROOT_DIR / str(hero_rel)) if hero_rel else None
    all_paths: list[list[Path]] = []
    rendered: set[bytes] = set()
    directed = {}
    if cartoon_direction.enabled():
        if visual_backend == "procedural" or custom_frames_dir is not None:
            raise RuntimeError("Automatic review requires generated shots without manual overrides.")
        directed = cartoon_direction.direct_frames(beats, frames_dir, width, height, hero_path, series_id)
    for idx, beat in enumerate(beats):
        if idx in directed:
            all_paths.append([directed[idx]])
            continue
        ai_path = frames_dir / f"beat_{idx:02d}_ai.png"
        custom_src = _resolve_custom_frame(custom_frames_dir, idx)
        if custom_src is not None:
            with Image.open(custom_src) as im:
                im.convert("RGB").resize((width, height), Image.Resampling.LANCZOS).save(ai_path)
            all_paths.append([ai_path])
            continue

        if visual_backend != "procedural" and not _text_insert(beat):
            ai_prompt = _build_scene_prompt(beat, idx=idx)
            cast_mode, shot_type = _infer_beat_cast_and_shot(beat, idx=idx)
            beat_refs, _ = _select_beat_character_refs(beat, hero_path)
            if cast_mode == "other_character" and beat_refs and beat_refs[0].name != "hero_ref.png":
                cast_mode = "cast_portrait"
            if len(beat_refs) > 1:
                ai_prompt = f"{ai_prompt} Second portrait: {beat_refs[1].stem} only."
            seed = shot_seed(beat, idx)
            for attempt in range(2):
                ok = _try_cloud_ai_frame(
                    ai_prompt, ai_path, width, height, seed=seed + attempt,
                    ref_images=beat_refs, cast_mode=cast_mode, shot_type=shot_type,
                )
                if not ok or not ai_path.exists():
                    break
                with Image.open(ai_path) as im:
                    digest = hashlib.sha256(im.convert("RGB").tobytes()).digest()
                if digest not in rendered:
                    rendered.add(digest)
                    all_paths.append([ai_path])
                    break
                print(f"[visual_generator] Duplicate image for beat {idx + 1}, rejecting.")
            if len(all_paths) == idx + 1:
                continue
            if _strict_visuals():
                raise RuntimeError(
                    f"Beat {idx + 1} has no unique hero_ref cartoon for its narration. "
                    "REQUIRE_AI_VISUALS=1 prevents publishing an unrelated or repeated frame."
                )
            print(f"[visual_generator] Beat {idx + 1}: using procedural preview.")

        p0 = frames_dir / f"beat_{idx:02d}_f0.png"
        arr = renderer.render_frame(beat, t_norm=0.25, subtitle=None)
        Image.fromarray(arr).save(p0)
        all_paths.append([p0])

    return all_paths
