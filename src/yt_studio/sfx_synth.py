"""Procedural cinematic horror score & realistic foley SFX synthesizer modeled on RefrenceReels."""
import hashlib
import math
import wave
from pathlib import Path
import numpy as np

SAMPLE_RATE = 44100


def _write_wav(path: Path, samples: np.ndarray) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    peak = np.max(np.abs(samples)) or 1.0
    if peak > 0.98:
        samples = samples / peak * 0.94
    pcm = np.clip(samples * 32767.0, -32768, 32767).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm.tobytes())
    return path


def _lowpass(sig: np.ndarray, cutoff_samples: int) -> np.ndarray:
    k = max(2, int(cutoff_samples))
    kernel = np.ones(k, dtype=np.float64) / float(k)
    return np.convolve(sig, kernel, mode="same")


def _bandpass(sig: np.ndarray, low_win: int, high_win: int) -> np.ndarray:
    return _lowpass(sig, low_win) - _lowpass(sig, high_win)


def _add_echo(sig: np.ndarray, delays_sec: tuple[float, ...], decays: tuple[float, ...]) -> np.ndarray:
    out = sig.copy()
    for d_sec, g in zip(delays_sec, decays):
        shift = int(d_sec * SAMPLE_RATE)
        if 0 < shift < len(out):
            out[shift:] += sig[:-shift] * g
    return out


def generate_ambient_drone(path: Path, duration: float = 120.0) -> Path:
    """Warm dark cinema sub-bass + moody minor analog horror string pad (matches Video-2968 80-200Hz warmth, zero bells)."""
    n = int(duration * SAMPLE_RATE)
    t = np.linspace(0.0, duration, n, endpoint=False)
    rng = np.random.default_rng(77)

    # Rich detuned sub + dark A minor/F tension string chords (41Hz sub, 55Hz A1, 82.4Hz E2, 110Hz A2, 130.8Hz C3, 164.8Hz E3, 174.6Hz F3)
    vib1 = 1.0 + 0.0025 * np.sin(2 * math.pi * 0.22 * t)
    vib2 = 1.0 + 0.0032 * np.sin(2 * math.pi * 0.17 * t + 1.1)

    sub = 0.52 * np.sin(2 * math.pi * 41.20 * t) + 0.44 * np.sin(2 * math.pi * 55.00 * t) + 0.28 * np.sin(2 * math.pi * 55.38 * t + 0.6)

    # Warm bowed low string/pad harmonies (soft odd harmonics, no bright highs > 500Hz)
    str_low = (
        0.30 * np.sin(2 * math.pi * 110.0 * vib1 * t)
        + 0.22 * np.sin(2 * math.pi * 110.45 * vib2 * t)
        + 0.20 * np.sin(2 * math.pi * 130.81 * vib1 * t)
        + 0.14 * np.sin(2 * math.pi * 164.81 * vib2 * t)
    )
    # Slow tension chord shift (subtle F/Eb cinematic dread swell every ~14 seconds)
    dread_cycle = 0.5 - 0.5 * np.cos(2 * math.pi * t / 14.0)
    tension = (
        0.22 * np.sin(2 * math.pi * 116.54 * vib1 * t)
        + 0.16 * np.sin(2 * math.pi * 155.56 * vib2 * t)
    ) * (dread_cycle ** 2)

    # Filtered dark room air / cold corridor ambience (no harsh white noise)
    raw_noise = rng.normal(0.0, 0.25, n)
    room_air = _bandpass(raw_noise, 28, 220)

    # Smooth breathing intensity swell building gradually into final climax
    swell = 0.78 + 0.22 * np.sin(2 * math.pi * 0.055 * t - 0.4)
    climax_ramp = np.linspace(0.76, 1.08, n)
    out = (sub * 0.58 + (str_low + tension) * 0.42 * swell + room_air * 0.26) * climax_ramp
    out = _lowpass(out, 14)

    fade = min(int(1.2 * SAMPLE_RATE), n // 8)
    if fade > 0:
        out[:fade] *= np.linspace(0, 1, fade)
        out[-fade:] *= np.linspace(1, 0, fade)
    return _write_wav(path, out)


def generate_sfx(kind: str, path: Path) -> Path:
    """Generate realistic movie-foley SFX matching RefrenceReels ('tick', 'slam', 'buzz', 'heartbeat', 'riser', 'sting', 'breath')."""
    stable_seed = int.from_bytes(hashlib.sha256(kind.encode("utf-8")).digest()[:4], "big")
    rng = np.random.default_rng(stable_seed)

    if kind == "tick":
        # Crisp dry analog watch/clock wooden click (no synthetic high beep)
        dur = 0.16
        t = np.linspace(0, dur, int(dur * SAMPLE_RATE), endpoint=False)
        env = np.exp(-t * 85.0)
        click_noise = _bandpass(rng.normal(0.0, 1.0, len(t)), 6, 36)
        body = np.sin(2 * math.pi * 920 * t) * np.exp(-t * 95.0)
        sig = (0.70 * click_noise + 0.35 * body) * env

    elif kind == "slam":
        # Heavy steel shutter / door crash: low sub thump + metallic sheet clatter + dark room tail
        dur = 1.15
        t = np.linspace(0, dur, int(dur * SAMPLE_RATE), endpoint=False)
        sub_f = 95.0 * np.exp(-t * 14.0) + 34.0
        sub_phase = 2 * math.pi * np.cumsum(sub_f) / SAMPLE_RATE
        thump = np.sin(sub_phase) * np.exp(-t * 4.8) * 0.85
        metal = _bandpass(rng.normal(0.0, 1.0, len(t)), 5, 42) * np.exp(-t * 9.5) * 0.65
        clatter_tail = _bandpass(rng.normal(0.0, 0.7, len(t)), 10, 65) * np.exp(-t * 4.5) * 0.28
        sig = _add_echo(thump + metal + clatter_tail, (0.045, 0.11, 0.21), (0.38, 0.22, 0.12))

    elif kind == "buzz":
        # Realistic smartphone double-buzz vibration on hard counter (148Hz motor rattle)
        dur = 0.62
        t = np.linspace(0, dur, int(dur * SAMPLE_RATE), endpoint=False)
        gate = ((t < 0.20) | ((t > 0.29) & (t < 0.52))).astype(float)
        motor = (
            0.55 * np.sin(2 * math.pi * 146.0 * t)
            + 0.30 * np.sin(2 * math.pi * 292.0 * t)
            + 0.25 * _bandpass(rng.normal(0.0, 0.8, len(t)), 12, 55)
        )
        sig = motor * gate * 0.72

    elif kind == "heartbeat":
        # Warm cinema muffled chest lub-dub pulse
        dur = 0.95
        t = np.linspace(0, dur, int(dur * SAMPLE_RATE), endpoint=False)
        p1 = np.exp(-((t - 0.12) ** 2) / 0.0028) * np.sin(2 * math.pi * (54.0 - 16.0 * t) * t)
        p2 = np.exp(-((t - 0.36) ** 2) / 0.0032) * np.sin(2 * math.pi * (46.0 - 12.0 * t) * t) * 0.72
        sig = _lowpass((p1 + p2) * 0.95, 16)

    elif kind == "riser":
        # Smooth cinema string/breath tension riser sweeping upwards organically
        dur = 1.75
        t = np.linspace(0, dur, int(dur * SAMPLE_RATE), endpoint=False)
        prog = t / dur
        swell = (prog ** 1.7) * np.exp(-np.maximum(0.0, prog - 0.88) * 18.0)
        raw = rng.normal(0.0, 0.9, len(t))
        air_swirl = _bandpass(raw, 12, 95) * swell
        f_pad = 82.4 + 145.0 * (prog ** 2.2)
        ph = 2 * math.pi * np.cumsum(f_pad) / SAMPLE_RATE
        pad = (0.55 * np.sin(ph) + 0.30 * np.sin(ph * 1.503)) * swell
        sig = _add_echo(0.55 * air_swirl + 0.45 * pad, (0.18, 0.36), (0.35, 0.18))

    elif kind == "breath":
        # Realistic eerie close human horror gasp/breath in dark
        dur = 1.05
        t = np.linspace(0, dur, int(dur * SAMPLE_RATE), endpoint=False)
        env = np.sin(math.pi * (t / dur)) ** 1.35 * (1.0 + 0.25 * np.sin(2 * math.pi * 6.0 * t))
        raw = rng.normal(0.0, 0.85, len(t))
        # Subtle vocal-tract whisper resonance around ~650Hz and ~1400Hz without pitched robot tone
        air = _bandpass(raw, 9, 48) + 0.45 * _bandpass(raw, 16, 80)
        sig = air * env * 0.65

    elif kind == "creak":
        # Eerie slow wooden door / floorboard horror creak (stick-slip pulses in dark room)
        dur = 1.45
        t = np.linspace(0, dur, int(dur * SAMPLE_RATE), endpoint=False)
        env = np.sin(math.pi * (t / dur)) ** 0.8
        pulse_f = 34.0 - 16.0 * (t / dur) + 4.0 * np.sin(2 * math.pi * 3.1 * t)
        grain = np.sin(2 * math.pi * np.cumsum(pulse_f) / SAMPLE_RATE)
        spikes = np.maximum(0.0, grain) ** 6
        res = (
            spikes * (0.55 * np.sin(2 * math.pi * 410.0 * t) + 0.45 * np.sin(2 * math.pi * 620.0 * t))
            + 0.25 * _bandpass(rng.normal(0.0, 0.7, len(t)), 8, 42)
        )
        sig = _add_echo(res * env, (0.11, 0.24), (0.38, 0.20))

    elif kind == "shriek":
        # Intense sudden jumpscare psycho-string cluster screech + deep sub-bass body slam
        dur = 1.55
        t = np.linspace(0, dur, int(dur * SAMPLE_RATE), endpoint=False)
        slam_f = 135.0 * np.exp(-t * 9.0) + 36.0
        boom = np.sin(2 * math.pi * np.cumsum(slam_f) / SAMPLE_RATE) * np.exp(-t * 2.5) * 0.85
        dissonant = (
            0.34 * np.sin(2 * math.pi * (880.0 + 45.0 * np.exp(-t * 5.0)) * t)
            + 0.34 * np.sin(2 * math.pi * (932.33 - 25.0 * t) * t)
            + 0.28 * np.sin(2 * math.pi * 1244.5 * t)
            + 0.24 * np.sin(2 * math.pi * 1760.0 * t)
        ) * np.exp(-t * 2.3)
        hiss = _bandpass(rng.normal(0.0, 0.9, len(t)), 4, 22) * np.exp(-t * 3.2) * 0.55
        sig = _add_echo(boom + _lowpass(dissonant + hiss, 6), (0.14, 0.32), (0.40, 0.22))

    else:  # sting
        # Cinema horror bass drop (BWAAM) + sharp dissonant eerie violin sting
        dur = 1.65
        t = np.linspace(0, dur, int(dur * SAMPLE_RATE), endpoint=False)
        drop_f = 120.0 * np.exp(-t * 4.5) + 38.0
        drop_ph = 2 * math.pi * np.cumsum(drop_f) / SAMPLE_RATE
        boom = np.sin(drop_ph) * np.exp(-t * 2.0) * 0.86
        pad_hit = (
            0.35 * np.sin(2 * math.pi * 110.0 * t)
            + 0.30 * np.sin(2 * math.pi * 233.08 * t)
            + 0.25 * np.sin(2 * math.pi * 466.16 * t)
            + 0.20 * np.sin(2 * math.pi * 493.88 * t)
        ) * np.exp(-t * 2.4)
        whoosh = _bandpass(rng.normal(0.0, 0.7, len(t)), 10, 65) * np.exp(-t * 3.6)
        sig = _add_echo(_lowpass(boom + pad_hit + whoosh, 10), (0.18, 0.42), (0.40, 0.20))

    return _write_wav(path, sig)


def ensure_sfx_pack(sfx_dir: Path, drone_duration: float = 120.0, force_regen: bool = False) -> dict[str, Path]:
    sfx_dir.mkdir(parents=True, exist_ok=True)
    score_ver = sfx_dir / ".score_v4_horror"
    if not score_ver.exists():
        force_regen = True
        score_ver.write_text("v4_horror_jumpscare", encoding="utf-8")
    pack = {"drone": sfx_dir / "ambient_drone.wav"}
    if force_regen or not pack["drone"].exists():
        generate_ambient_drone(pack["drone"], duration=drone_duration)
    for k in ("tick", "slam", "buzz", "heartbeat", "riser", "sting", "breath", "creak", "shriek"):
        p = sfx_dir / f"{k}.wav"
        if force_regen or not p.exists():
            generate_sfx(k, p)
        pack[k] = p
    return pack
