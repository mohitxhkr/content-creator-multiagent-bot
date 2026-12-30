"""Sarvam AI / hybrid TTS voiceover synthesizer, SRT builder, and ffmpeg audio mixer."""
import asyncio
import base64
import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any

from .config import get_ffmpeg_exe, load_config
from .sfx_synth import ensure_sfx_pack

_HINGLISH_TO_DEVANAGARI: list[tuple[str, str]] = [
    (r"\bminus[\s-]+two\b", "माइनस टू"),
    (r"\bid\s*badge\b", "आईडी बैज"),
    (r"\bsecurity\s*desk\b", "सिक्योरिटी डेस्क"),
    (r"\bfloor\s*survivors\b", "फ़्लोर सर्वाइवर्स"),
    (r"\bcontrol\s*room\b", "कंट्रोल रूम"),
    (r"\bnight[\s-]+shift\b", "नाइट शिफ्ट"),
    (r"\bemergency\b", "इमरजेंसी"),
    (r"\bquarantine\b", "क्वारंटीन"),
    (r"\bhospital\b", "हॉस्पिटल"),
    (r"\bsurvivors\b", "सर्वाइवर्स"),
    (r"\binfected\b", "इन्फेक्टेड"),
    (r"\bcleanroom\b", "क्लीनरूम"),
    (r"\bbackpack\b", "बैकपैक"),
    (r"\bcapsules\b", "कैप्सूल्स"),
    (r"\bcapsule\b", "कैप्सूल"),
    (r"\binterns\b", "इंटर्न्स"),
    (r"\bintern\b", "इंटर्न"),
    (r"\btumhara\b", "तुम्हारा"),
    (r"\bzombies\b", "ज़ॉम्बीज़"),
    (r"\bshutter\b", "शटर"),
    (r"\bstorage\b", "स्टोरेज"),
    (r"\bparking\b", "पार्किंग"),
    (r"\bringtone\b", "रिंगटोन"),
    (r"\bvibrate\b", "वाइब्रेट"),
    (r"\bspeaker\b", "स्पीकर"),
    (r"\bmorgue\b", "मॉर्ग"),
    (r"\bofficial\b", "ऑफ़िशियल"),
    (r"\bcomment\b", "कमेंट"),
    (r"\bmessage\b", "मैसेज"),
    (r"\bseconds?\b", "सेकंड"),
    (r"\blights?\b", "लाइट्स"),
    (r"\bpocket\b", "पॉकेट"),
    (r"\bdoctor\b", "डॉक्टर"),
    (r"\bpillar\b", "पिलर"),
    (r"\bbunker\b", "बंकर"),
    (r"\bphone\b", "फ़ोन"),
    (r"\bguard\b", "गार्ड"),
    (r"\bglass\b", "ग्लास"),
    (r"\bboard\b", "बोर्ड"),
    (r"\btorch\b", "टॉर्च"),
    (r"\bfloor\b", "फ़्लोर"),
    (r"\bradio\b", "रेडियो"),
    (r"\bsiren\b", "सायरन"),
    (r"\bhatch\b", "हैच"),
    (r"\bsorry\b", "सॉरी"),
    (r"\bbeta\b", "बेटा"),
    (r"\bduty\b", "ड्यूटी"),
    (r"\block\b", "लॉक"),
    (r"\blift\b", "लिफ़्ट"),
    (r"\bward\b", "वार्ड"),
    (r"\bpart\b", "पार्ट"),
    (r"\brule\b", "रूल"),
    (r"\blog\b", "लॉग"),
    (r"\bpanic\b", "पैनिक"),
    (r"\bb2\b", "बी टू"),
    (r"\bb3\b", "बी थ्री"),
    (r"\bthree\b", "थ्री"),
    (r"\btwo\b", "टू"),
    (r"\bone\b", "वन"),
    (r"\boption\s*a\b", "ऑप्शन ए"),
    (r"\boption\s*b\b", "ऑप्शन बी"),
    (r"\bcoast\s*guard\b", "कोस्ट गार्ड"),
    (r"\bturbine\b", "टर्बाइन"),
    (r"\bhydro\b", "हाइड्रो"),
    (r"\bdam\b", "डैम"),
    (r"\bgenerator\b", "जनरेटर"),
    (r"\bclipboard\b", "क्लिपबोर्ड"),
    (r"\bsupervisor\b", "सुपरवाइज़र"),
    (r"\bintercom\b", "इंटरकॉम"),
    (r"\boverride\b", "ओवरराइड"),
    (r"\butility\b", "यूटिलिटी"),
    (r"\bshaft\b", "शाफ़्ट"),
    (r"\bhandle\b", "हैंडल"),
    (r"\bheavy\b", "हैवी"),
    (r"\bsteel\b", "स्टील"),
    (r"\btimer\b", "टाइमर"),
    (r"\bsharp\b", "शार्प"),
    (r"\bbeeps?\b", "बीप"),
    (r"\bwet\b", "वेट"),
    (r"\brubber\b", "रबर"),
    (r"\bboots?\b", "बूट्स"),
    (r"\bjudeote\b", "जूते"),
    (r"\bjooto[n]?\b", "जूतों"),
    (r"\bakkele\b", "अकेले"),
    (r"\blighthouse\b", "लाइटहाउस"),
    (r"\bcyclone\b", "साइक्लोन"),
    (r"\bflares?\b", "फ़्लेयर"),
    (r"\bpeephole\b", "पीपहोल"),
    (r"\bcrowbar\b", "क्रोबार"),
    (r"\bbalcony\b", "बालकनी"),
    (r"\bcorridor\b", "कॉरिडोर"),
    (r"\bwatchtower\b", "वॉचटावर"),
    (r"\bbasement\b", "बेसमेंट"),
    (r"\bstairwell\b", "स्टेयरवेल"),
    (r"\boutbreak\b", "आउटब्रेक"),
    (r"\bhelicopter\b", "हेलीकॉप्टर"),
    (r"\bsecurity\b", "सिक्योरिटी"),
    (r"\bcctv\b", "सीसीटीवी"),
    (r"\bgps\b", "जीपीएस"),
    (r"\bvhf\b", "वीएचएफ"),
    (r"\bhostel\b", "हॉस्टल"),
    (r"\bdashcam\b", "डैशकैम"),
    (r"\bbattery\b", "बैटरी"),
    (r"\bsignals?\b", "सिग्नल"),
    (r"\bpercent\b", "परसेंट"),
    (r"\bnumbers?\b", "नंबर"),
    (r"\boxygen\b", "ऑक्सीजन"),
    (r"\bgarage\b", "गैराज"),
    (r"\bhighway\b", "हाईवे"),
    (r"\bgates?\b", "गेट"),
    (r"\bdoors?\b", "डोर"),
    (r"\bwindows?\b", "विंडो"),
    (r"\bwarning\b", "वॉर्निंग"),
    (r"\balerts?\b", "अलर्ट"),
    (r"\bminutes?\b", "मिनट"),
    (r"\bhours?\b", "घंटे"),
    (r"\bflashlight\b", "फ़्लैशलाइट"),
    (r"\bcellar\b", "सेलर"),
    (r"\bfloodgates?\b", "फ़्लडगेट"),
    (r"\bflood\b", "फ़्लड"),
    (r"\bspillway\b", "स्पिलवे"),
    (r"\btunnel\b", "टनल"),
    (r"\bunderground\b", "अंडरग्राउंड"),
    (r"\bdiesel\b", "डीज़ल"),
    (r"\bcabin\b", "केबिन"),
    (r"\bladder\b", "लैडर"),
    (r"\bcheckpost\b", "चेकपोस्ट"),
    (r"\bmetro\b", "मेट्रो"),
    (r"\bcompartment\b", "कंपार्टमेंट"),
    (r"\blockdown\b", "लॉकडाउन"),
    (r"\brooftop\b", "रूफ़टॉप"),
    (r"\broof\b", "रूफ़"),
    (r"\bsensors?\b", "सेंसर"),
    (r"\bengine\b", "इंजन"),
    (r"\bmonitor\b", "मॉनिटर"),
    (r"\bwarehouse\b", "वेयरहाउस"),
    (r"\bfuel\b", "फ़्यूल"),
    (r"\btank\b", "टैंक"),
    (r"\bexit\b", "एग्ज़िट"),
    (r"\bmanual\b", "मैनुअल"),
    (r"\bdeadbolt\b", "डेडबोल्ट"),
    (r"\bplatform\b", "प्लेटफ़ॉर्म"),
    (r"\brailway\b", "रेलवे"),
    (r"\belevator\b", "एलिवेटर"),
    (r"\bcaretaker\b", "केयरटेकर"),
    (r"\bwatchman\b", "वॉचमैन"),
    (r"\bswitch\b", "स्विच"),
    (r"\bbreaker\b", "ब्रेकर"),
    (r"\batm\b", "एटीएम"),
    (r"\bclock\b", "क्लॉक"),
    (r"\bbike\b", "बाइक"),
    (r"\bhelmet\b", "हेलमेट"),
    (r"\bmirror\b", "मिरर"),
    (r"\bpower\b", "पावर"),
    (r"\brescue\b", "रेस्क्यू"),
    (r"\bsubscribe\b", "सब्सक्राइब"),
    (r"\bfollow\b", "फ़ॉलो"),
    (r"\bvideo\b", "वीडियो"),
    (r"\bkilometres?\b|\bkilometers?\b|\bkm\b", "किलोमीटर"),
    (r"\bmeters?\b", "मीटर"),
    (r"\bam\b", "ए एम"),
    (r"\bpm\b", "पी एम"),
    (r"\boption\b", "ऑप्शन"),
    (r"\bcurfew\b", "कर्फ़्यू"),
    (r"\bbuilding\b", "बिल्डिंग"),
    (r"\bkitchen\b", "किचन"),
    (r"\bmeja\b|\bmez\b", "मेज़"),
    (r"\bkahti\b|\bkehti\b", "कहती"),
    (r"\bsannaate\b", "सन्नाटे"),
    (r"\bsannata\b", "सन्नाटा"),
    (r"\bjaldi\b", "जल्दी"),
    (r"\bdhadka\b", "धड़का"),
    (r"\bchaukhat\b", "चौखट"),
    (r"\bparchhaai\b|\bparchai\b", "परछाई"),
    (r"\bdarwaze\b", "दरवाज़े"),
    (r"\bdarwaza\b", "दरवाज़ा"),
    (r"\bkholna\b", "खोलना"),
    (r"\bpadosi\b", "पड़ोसी"),
    (r"\baawaz\b|\bawaz\b", "आवाज़"),
    (r"\bghoomne\b|\bghumne\b", "घूमने"),
    (r"\bchahiye\b", "चाहिए"),
    (r"\baakhri\b|\bakhri\b", "आख़िरी"),
    (r"\bbilkul\b", "बिल्कुल"),
    (r"\bachanak\b", "अचानक"),
    (r"\btabhi\b", "तभी"),
    (r"\bkyunki\b", "क्योंकि"),
    (r"\bgayab\b", "ग़ायब"),
    (r"\bnazar\b", "नज़र"),
    (r"\bhaath\b", "हाथ"),
    (r"\blatch\b", "लैच"),
    (r"\bcoat\b", "कोट"),
    (r"\bchai\b", "चाय"),
    (r"\bthandi\b", "ठंडी"),
    (r"\bdadi\b", "दादी"),
    (r"\bdhimi\b", "धीमी"),
    (r"\bdastak\b", "दस्तक"),
    (r"\bdarte\b", "डरते"),
    (r"\bchhat\b", "छत"),
    (r"\bpaani\b|\bpani\b", "पानी"),
    (r"\btaala\b|\btala\b", "ताला"),
    (r"\btumhe\b", "तुम्हें"),
    (r"\bmera\b", "मेरा"),
    (r"\bmeri\b", "मेरी"),
    (r"\bmere\b", "मेरे"),
    (r"\bmaine\b", "मैंने"),
    (r"\bmujhe\b", "मुझे"),
    (r"\bpoori\b", "पूरी"),
    (r"\bbina\b", "बिना"),
    (r"\braat\b", "रात"),
    (r"\bbaje\b", "बजे"),
    (r"\bmein\b", "में"),
    (r"\bpar\b", "पर"),
    (r"\baur\b", "और"),
    (r"\bnahi\b", "नहीं"),
    (r"\bmat\b", "मत"),
    (r"\bkyun\b", "क्यों"),
    (r"\bkya\b", "क्या"),
    (r"\bkaun\b", "कौन"),
    (r"\bhaan\b", "हाँ"),
    (r"\bna\b", "ना"),
]


def _normalize_vo_for_hindi_tts(text: str) -> str:
    """Convert Latin Hinglish words, typos, numbers & punctuation to clean Devanagari for fluent Hindi TTS."""
    out = text.strip()
    out = re.sub(r"(\d+)\s*%", r"\1 परसेंट", out)
    out = re.sub(r"\s*&\s*", " और ", out)
    out = re.sub(r"\.\.\.+", ", ", out)
    for pat, repl in _HINGLISH_TO_DEVANAGARI:
        out = re.sub(pat, repl, out, flags=re.IGNORECASE)
    out = re.sub(r"\s{2,}", " ", out).strip()
    if out and out[-1] not in "।?!.,":
        out += "।"
    return out


def _beat_voice_profile(beat: dict[str, Any], base_rate: str, base_pitch: str) -> dict[str, Any]:
    """Infer emotional horror delivery profile ('whisper', 'dread', 'panic', 'shout', or 'normal')."""
    tone = (beat.get("tone") or "").lower().strip()
    if not tone:
        expr = ((beat.get("protagonist") or {}).get("expr") or "").lower()
        sfx = beat.get("sfx")
        vo_l = (beat.get("vo") or "").lower()
        if sfx == "breath" or "फुसफुस" in vo_l or "सन्नाटा" in vo_l or "साँस" in vo_l:
            tone = "whisper"
        elif sfx == "slam" or "जल्दी" in vo_l or ("!" in vo_l and expr == "terrified"):
            tone = "shout"
        elif sfx in ("heartbeat", "tick", "riser"):
            tone = "dread"
        else:
            tone = "normal"

    profiles = {
        "whisper": {
            "tone": "whisper",
            "el_stability": 0.25,
            "el_style": 0.70,
            "sarvam_pace": 0.90,
            "sarvam_pitch": -0.08,
            "sarvam_loudness": 0.92,
            "sarvam_temp": 0.58,
            "edge_rate": "-10%",
            "edge_pitch": "-6Hz",
            "vol": 0.92,
        },
        "dread": {
            "tone": "dread",
            "el_stability": 0.30,
            "el_style": 0.62,
            "sarvam_pace": 0.93,
            "sarvam_pitch": -0.06,
            "sarvam_loudness": 0.98,
            "sarvam_temp": 0.60,
            "edge_rate": "-5%",
            "edge_pitch": "-4Hz",
            "vol": 0.96,
        },
        "panic": {
            "tone": "panic",
            "el_stability": 0.26,
            "el_style": 0.74,
            "sarvam_pace": 1.00,
            "sarvam_pitch": -0.02,
            "sarvam_loudness": 1.10,
            "sarvam_temp": 0.65,
            "edge_rate": "+8%",
            "edge_pitch": "+1Hz",
            "vol": 1.06,
        },
        "shout": {
            "tone": "shout",
            "el_stability": 0.24,
            "el_style": 0.80,
            "sarvam_pace": 1.03,
            "sarvam_pitch": 0.02,
            "sarvam_loudness": 1.16,
            "sarvam_temp": 0.68,
            "edge_rate": "+12%",
            "edge_pitch": "+3Hz",
            "vol": 1.12,
        },
        "normal": {
            "tone": "normal",
            "el_stability": 0.34,
            "el_style": 0.52,
            "sarvam_pace": 0.95,
            "sarvam_pitch": -0.04,
            "sarvam_loudness": 1.02,
            "sarvam_temp": 0.62,
            "edge_rate": base_rate,
            "edge_pitch": base_pitch,
            "vol": 1.0,
        },
    }
    return profiles.get(tone, profiles["normal"])


def probe_duration(media_path: Path) -> float:
    """Return audio/video duration in seconds using ffmpeg stderr parsing (no ffprobe binary required)."""
    ffmpeg = get_ffmpeg_exe()
    proc = subprocess.run([ffmpeg, "-i", str(media_path)], capture_output=True, text=True, check=False)
    for line in proc.stderr.splitlines():
        if "Duration:" in line:
            part = line.split("Duration:", 1)[1].split(",", 1)[0].strip()
            h, m, s = part.split(":")
            return int(h) * 3600 + int(m) * 60 + float(s)
    return 3.0


async def _edge_tts_beat(text: str, out_mp3: Path, voice: str, rate: str, pitch: str) -> None:
    # pyrefly: ignore[missing-import]
    import edge_tts
    kwargs: dict[str, str] = {"text": text, "voice": voice}
    if rate and rate != "+0%":
        kwargs["rate"] = rate
    if pitch and pitch != "+0Hz":
        kwargs["pitch"] = pitch
    try:
        await edge_tts.Communicate(**kwargs).save(str(out_mp3))
    except Exception:
        # Retry with clean defaults if rate/pitch SSML triggers service close 1006
        await edge_tts.Communicate(text=text, voice=voice).save(str(out_mp3))


def _windows_sapi_fallback(text: str, out_wav: Path) -> bool:
    """Offline fallback using Windows System.Speech.Synthesis when cloud TTS is unreachable."""
    if os.name != "nt":
        return False
    safe_txt = text.replace("'", "''")
    safe_out = str(out_wav).replace("'", "''")
    ps_script = (
        "Add-Type -AssemblyName System.Speech; "
        "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        "$s.Rate = -1; "
        f"$s.SetOutputToWaveFile('{safe_out}'); "
        f"$s.Speak('{safe_txt}'); "
        "$s.Dispose()"
    )
    proc = subprocess.run(["powershell", "-NoProfile", "-Command", ps_script], capture_output=True, text=True, check=False)
    return proc.returncode == 0 and out_wav.exists() and out_wav.stat().st_size > 1000


def _sarvam_keys() -> list[str]:
    """Return ordered unique Sarvam AI API keys (primary + backups)."""
    keys: list[str] = []
    for var in ("SARVAM_API_KEY", "SARVAM_API_KEY_2", "SARVAM_API_KEY_3", "SARVAM_BACKUP_API_KEY"):
        val = os.getenv(var, "").strip()
        if val and val not in keys:
            keys.append(val)
    return keys


def _sarvam_beat(
    text: str,
    out_mp3: Path,
    api_key: str,
    model: str = "bulbul:v4-flash",
    speaker: str = "shubh_hi_stories_dramatic",
    language_code: str = "hi-IN",
    pace: float = 1.0,
    pitch: float = 0.0,
    loudness: float = 1.0,
    temperature: float = 0.90,
) -> bool:
    """Synthesize expressive Hindi horror storytelling audio via Sarvam AI Bulbul v4 Flash."""
    disabled_keys: set[str] = getattr(_sarvam_beat, "_disabled_keys", set())
    keys_to_try = [k for k in ([api_key] + _sarvam_keys()) if k and k not in disabled_keys]
    if not keys_to_try:
        return False
    # pyrefly: ignore[missing-import]
    import requests

    cached_combo = getattr(_sarvam_beat, "_resolved_combo", None)
    if cached_combo is not None:
        candidates = [cached_combo]
    else:
        candidates = [
            (model, speaker),
            ("bulbul:v4-flash", "shubh_hi_stories_dramatic"),
            ("bulbul:v4-flash", "mukul_hi_suspense"),
            ("bulbul:v4-flash", "ratan_hi_latenight"),
            ("bulbul:v4-flash", "anand_hi_documentary"),
            ("bulbul:v3", "anand"),
        ]
        # Preserve caller order without duplicates
        seen: set[tuple[str, str]] = set()
        deduped: list[tuple[str, str]] = []
        for pair in candidates:
            if pair not in seen:
                seen.add(pair)
                deduped.append(pair)
        candidates = deduped

    url = "https://api.sarvam.ai/text-to-speech"
    for key in list(dict.fromkeys(keys_to_try)):
        headers = {"api-subscription-key": key, "Content-Type": "application/json"}
        key_exhausted = False
        for m_id, spk in candidates:
            payload: dict[str, Any] = {
                "text": text,
                "language_code": language_code,
                "model": m_id,
                "speaker": spk,
                "pace": round(max(0.5, min(2.0, pace)), 2),
                "temperature": round(max(0.01, min(1.0, temperature)), 2),
                "speech_sample_rate": 24000,
                "output_audio_codec": "mp3",
            }
            if m_id.startswith("bulbul:v4"):
                payload["pitch"] = round(max(-0.5, min(0.5, pitch)), 2)
                payload["loudness"] = round(max(0.1, min(2.5, loudness)), 2)
            try:
                resp = requests.post(url, headers=headers, json=payload, timeout=60)
                if resp.status_code == 200:
                    data = resp.json()
                    audios = data.get("audios") or []
                    if audios:
                        out_mp3.write_bytes(base64.b64decode(audios[0]))
                        _sarvam_beat._resolved_combo = (m_id, spk)
                        return True
                if resp.status_code in (401, 402, 403, 429):
                    print(f"[audio_engine] Sarvam AI key ({key[:6]}...) unavailable (HTTP {resp.status_code}): {resp.text[:140]}")
                    disabled_keys.add(key)
                    _sarvam_beat._disabled_keys = disabled_keys
                    key_exhausted = True
                    break
            except Exception:
                break
        if key_exhausted:
            continue
    return False


def _elevenlabs_keys() -> list[str]:
    """Return ordered unique ElevenLabs API keys (primary + backups)."""
    keys: list[str] = []
    for var in ("ELEVENLABS_API_KEY", "ELEVENLABS_API_KEY_2", "ELEVENLABS_API_KEY_3", "ELEVENLABS_BACKUP_API_KEY"):
        val = os.getenv(var, "").strip()
        if val and val not in keys:
            keys.append(val)
    return keys


def _elevenlabs_beat(
    text: str,
    out_mp3: Path,
    api_key: str,
    voice_id: str,
    stability: float = 0.34,
    style: float = 0.50,
) -> bool:
    disabled_keys: set[str] = getattr(_elevenlabs_beat, "_disabled_keys", set())
    keys_to_try = [k for k in ([api_key] + _elevenlabs_keys()) if k and k not in disabled_keys]
    if not keys_to_try:
        return False
    import requests
    url_tpl = "https://api.elevenlabs.io/v1/text-to-speech/{vid}"
    voices_to_try = [voice_id] + [
        v for v in ("N2lVS1w4EtoT3dr4eOWO", "pNInz6obpgDQGcFmaJgB") if v != voice_id
    ]
    for key in list(dict.fromkeys(keys_to_try)):
        for vid in voices_to_try:
            try:
                resp = requests.post(
                    url_tpl.format(vid=vid),
                    headers={"xi-api-key": key, "Content-Type": "application/json"},
                    json={
                        "text": text,
                        "model_id": "eleven_multilingual_v2",
                        "voice_settings": {
                            "stability": stability,
                            "similarity_boost": 0.78,
                            "style": style,
                            "use_speaker_boost": True,
                        },
                    },
                    timeout=60,
                )
                if resp.status_code == 200:
                    out_mp3.write_bytes(resp.content)
                    return True
                low_txt = resp.text.lower()
                if "library voice" in low_txt or "please upgrade" in low_txt:
                    print(f"[audio_engine] ElevenLabs voice {vid} requires paid tier; falling back to premade deep voice.")
                    continue
                if resp.status_code in (401, 402, 429):
                    print(f"[audio_engine] ElevenLabs key ({key[:6]}...) unavailable (HTTP {resp.status_code}): {resp.text[:140]}")
                    disabled_keys.add(key)
                    _elevenlabs_beat._disabled_keys = disabled_keys
                    break
                print(f"[audio_engine] ElevenLabs HTTP {resp.status_code}: {resp.text[:140]}")
            except Exception:
                break
    return False


_SPEAKER_GEMINI_VOICES: dict[str, tuple[str, str]] = {
    "narr": ("Orus", "very deep ominous resonant mature Indian man Hindi horror storyteller, heavy baritone chest voice, zero childishness, slow chilling suspenseful pacing"),
    "beti": ("Zephyr", "mature young Indian woman speaking Hindi nervously with trembling breath and growing terror"),
    "beta": ("Charon", "mature adult Indian man in his late twenties speaking Hindi with deep tense fear and urgent low voice, never childish"),
    "maa": ("Kore", "mature worried Indian mother speaking Hindi in a hushed tense warning voice"),
    "dadi": ("Leda", "elderly Indian grandmother speaking Hindi slowly in a chilling eerie warning whisper"),
    "chacha": ("Fenrir", "deep grave middle-aged Indian uncle/guard speaking Hindi with heavy serious dread"),
    "bhoot": ("Aoede", "chilling eerie ghostly Indian woman whispering menacingly in Hindi with dark hollow echo"),
    "bhoot_aurat": ("Aoede", "chilling eerie ghostly Indian woman whispering menacingly in Hindi with dark hollow echo"),
}


def _assign_story_speakers(beats: list[dict[str, Any]]) -> list[str]:
    """Ensure every story uses distinct scene-matched multi-character voices (never all narr)."""
    valid = set(_SPEAKER_GEMINI_VOICES.keys())
    raw: list[str] = []
    for idx, beat in enumerate(beats):
        explicit = str(beat.get("speaker") or "").strip().lower()
        if explicit in valid and explicit != "narr":
            raw.append(explicit)
            continue
        txt = f"{beat.get('vo', '')} {beat.get('subtitle', '')} {beat.get('prompt', '')}".lower()
        tone = str(beat.get("tone") or "").lower()
        threat = (beat.get("threat") or {}).get("kind") if isinstance(beat.get("threat"), dict) else None
        is_jump = bool(beat.get("jumpscare")) or threat == "entity_close"
        if is_jump or any(k in txt for k in ("भूत", "चुड़ैल", "परछाई", "साया", "भटकी", "bhoot", "chudail", "parchaai", "saaya", "आवाज़ आई", "फुसफुस")):
            sp = "bhoot_aurat"
        elif any(k in txt for k in ("दादी", "नानी", "बुढ़िया", "बुजुर्ग", "dadi", "nani", "budhiya")):
            sp = "dadi"
        elif any(k in txt for k in ("माँ", "मम्मी", "औरत", "maa", "mummy", "aurat", "रानी")):
            sp = "maa"
        elif any(k in txt for k in ("बहन", "बेटी", "लड़की", "दीदी", "beti", "didi", "behen", "ladki")):
            sp = "beti"
        elif any(k in txt for k in ("चाचा", "गार्ड", "चौकीदार", "अंकल", "भैया", "पंडित", "chacha", "guard", "chowkidar", "uncle", "bhaiya", "pandit")):
            sp = "chacha"
        elif idx > 0 and (tone in ("panic", "shout") or any(k in txt for k in ("मैं", "मैंने", "मेरा", "बचाओ", "अरे", "घबरा"))):
            sp = "beta"
        elif explicit in valid:
            sp = explicit
        else:
            sp = "narr"
        raw.append(sp)

    # Guarantee genuine multi-character cast (>=3 distinct voices) if a script collapsed to 1-2 speakers
    if len(beats) >= 6 and len(set(raw)) < 3:
        for idx, beat in enumerate(beats):
            if idx == 0:
                raw[idx] = "narr"
            elif idx == len(beats) - 2 and "bhoot_aurat" not in raw:
                raw[idx] = "bhoot_aurat"
            elif idx % 4 == 1 and raw[idx] == "narr":
                raw[idx] = "chacha"
            elif idx % 4 == 2 and raw[idx] == "narr":
                raw[idx] = "beta"
            elif idx % 4 == 3 and raw[idx] == "narr":
                raw[idx] = "maa"

    for beat, sp in zip(beats, raw):
        beat["speaker"] = sp
    return raw

_EMOTION_STYLE_MAP: dict[str, str] = {
    "whisper": "hushed trembling whisper close to mic, breathless eerie silence",
    "dread": "slow chilling dread, tense uneasy delivery, rising suspense",
    "panic": "panicked trembling breath, hurried frightened urgency, shaking voice",
    "shout": "terrified urgent shout, sudden raw shock and alarm",
    "normal": "natural expressive Indian Hindi delivery with subtle underlying tension",
}
_FEMALE_SPEAKERS = {"beti", "maa", "dadi", "bhoot", "bhoot_aurat"}
_EDGE_CHARACTER_PROFILES: dict[str, tuple[str, str, str]] = {
    "narr": ("hi-IN-MadhurNeural", "+2%", "-8Hz"),
    "beta": ("hi-IN-MadhurNeural", "+10%", "+18Hz"),
    "chacha": ("hi-IN-MadhurNeural", "-4%", "-16Hz"),
    "maa": ("hi-IN-SwaraNeural", "+4%", "-2Hz"),
    "beti": ("hi-IN-SwaraNeural", "+8%", "+10Hz"),
    "dadi": ("hi-IN-SwaraNeural", "-8%", "-14Hz"),
    "bhoot": ("hi-IN-SwaraNeural", "-10%", "-18Hz"),
    "bhoot_aurat": ("hi-IN-SwaraNeural", "-10%", "-18Hz"),
}


def _gemini_tts_keys(primary_key: str) -> list[str]:
    """Collect primary + backup Gemini API keys for TTS quota failover."""
    from .config import get_gemini_api_keys
    return get_gemini_api_keys(primary_key)


def _gemini_tts_beat(
    text: str,
    out_wav: Path,
    api_key: str,
    voice_name: str = "Orus",
    style: str = "natural native Indian Hindi horror storyteller, deep warm chest voice, calm conversational pacing with eerie suspense",
    speaker: str = "narr",
) -> bool:
    """Synthesize a Hindi horror beat via Gemini 3.8 Flash TTS (v1beta) with multi-key failover."""
    disabled_keys: set[str] = getattr(_gemini_tts_beat, "_disabled_keys", set())
    disabled_combos: set[tuple[str, str]] = getattr(_gemini_tts_beat, "_disabled_combos", set())
    keys = [k for k in _gemini_tts_keys(api_key) if k not in disabled_keys]
    if not keys:
        return False
    import base64
    import requests
    payload = {
        "contents": [{
            "parts": [{
                "text": text,
                "speechMetadata": {"speaker": speaker or "narr", "style": style},
            }]
        }],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {
                "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice_name}}
            },
        },
    }
    models = ("gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts")
    for cur_key in keys:
        key_tag = f"{cur_key[:6]}..." if len(cur_key) >= 6 else "key"
        for model_name in models:
            if (cur_key, model_name) in disabled_combos:
                continue
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent"
            try:
                resp = requests.post(
                    url,
                    headers={"Content-Type": "application/json", "x-goog-api-key": cur_key},
                    json=payload,
                    timeout=60,
                )
                if resp.status_code == 200:
                    data = resp.json()
                    parts = data["candidates"][0]["content"]["parts"]
                    b64 = next((p["inlineData"]["data"] for p in parts if p.get("inlineData")), None)
                    if b64:
                        out_wav.write_bytes(base64.b64decode(b64))
                        return True
                if resp.status_code in (401, 402, 403, 429):
                    print(f"[audio_engine] Gemini TTS ({model_name}, {key_tag}) unavailable (HTTP {resp.status_code}): {resp.text[:120]}")
                    disabled_combos.add((cur_key, model_name))
                    _gemini_tts_beat._disabled_combos = disabled_combos
                    continue
                print(f"[audio_engine] Gemini TTS ({model_name}, {key_tag}) HTTP {resp.status_code}: {resp.text[:120]}")
            except Exception as exc:
                print(f"[audio_engine] Gemini TTS ({model_name}, {key_tag}) request error: {exc}")
        if all((cur_key, m) in disabled_combos for m in models):
            disabled_keys.add(cur_key)
            _gemini_tts_beat._disabled_keys = disabled_keys
    return False


def _fmt_srt_ts(sec: float) -> str:
    ms = int(round(sec * 1000))
    h, ms = divmod(ms, 3600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def synthesize_beats_audio(
    beats: list[dict[str, Any]],
    work_dir: Path,
    cfg: dict | None = None,
    tts_backend: str = "hybrid",
    override_audio: Path | None = None,
) -> dict[str, Any]:
    """Synthesize voiceover per beat (or slice a custom Bunty/narration audio file), generate .srt, and mix SFX."""
    cfg = cfg or load_config()
    prod = cfg.get("production", {})
    voice = prod.get("edge_tts_voice", "hi-IN-MadhurNeural")
    rate = prod.get("edge_tts_rate", "+8%")
    pitch = prod.get("edge_tts_pitch", "+0Hz")
    el_keys = _elevenlabs_keys()
    el_key = el_keys[0] if el_keys else ""
    env_voice = os.getenv("ELEVENLABS_VOICE_ID", "").strip()
    if env_voice == "pNInz6obpgDQGcFmaJgB":
        env_voice = ""
    el_voice = (
        str(prod.get("elevenlabs_voice_id", "")).strip()
        or env_voice
        or "Aano0MRpH01ekWzUtv60"
    )
    sarvam_keys = _sarvam_keys()
    sarvam_key = sarvam_keys[0] if sarvam_keys else ""
    sarvam_model = os.getenv("SARVAM_MODEL", "").strip() or str(prod.get("sarvam_model", "bulbul:v4-flash"))
    sarvam_speaker = os.getenv("SARVAM_SPEAKER", "").strip() or str(prod.get("sarvam_speaker", "shubh_hi_stories_dramatic"))
    sarvam_lang = str(prod.get("sarvam_language_code", "hi-IN"))
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    gemini_tts_voice = os.getenv("GEMINI_TTS_VOICE", "").strip() or str(prod.get("gemini_tts_voice", "Orus"))

    audio_dir = work_dir / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    ffmpeg = get_ffmpeg_exe()

    # Export clean copy-paste Hindi script for free ElevenLabs Web UI (Bunty) drop-in if desired
    norm_lines = [_normalize_vo_for_hindi_tts(b["vo"]) for b in beats]
    (work_dir / "bunty_elevenlabs_script.txt").write_text("\n\n".join(norm_lines) + "\n", encoding="utf-8")

    # Precompute proportional slices if a single external MP3/WAV track (e.g. exported Bunty narration) is given
    override_slices: list[tuple[float, float]] | None = None
    if override_audio and override_audio.is_file():
        total_ov_dur = max(1.0, probe_duration(override_audio))
        weights = [max(1, len(ln.split())) for ln in norm_lines]
        w_sum = sum(weights)
        acc = 0.0
        override_slices = []
        for idx, wt in enumerate(weights):
            seg_d = (total_ov_dur - acc) if idx == len(weights) - 1 else (total_ov_dur * wt / w_sum)
            override_slices.append((round(acc, 3), round(max(0.5, seg_d), 3)))
            acc += seg_d

    beat_timings = []
    concat_inputs = []
    cur_t = 0.0
    srt_lines = []

    assigned_speakers = _assign_story_speakers(beats)
    for idx, beat in enumerate(beats):
        vo_raw = beat["vo"].strip()
        vo_text = norm_lines[idx]
        prof = _beat_voice_profile(beat, base_rate=rate, base_pitch=pitch)
        raw_mp3 = audio_dir / f"beat_{idx:02d}.mp3"
        wav_path = audio_dir / f"beat_{idx:02d}.wav"

        if override_slices is not None and override_audio is not None:
            ss, dur_s = override_slices[idx]
            subprocess.run(
                [ffmpeg, "-y", "-ss", f"{ss:.3f}", "-t", f"{dur_s:.3f}", "-i", str(override_audio), "-ar", "44100", "-ac", "1", str(wav_path)],
                capture_output=True, check=True,
            )
            pause_after = 0.0
            total_dur = probe_duration(wav_path)
            speech_dur = total_dur
        else:
            custom_beat_audio = None
            if override_audio and override_audio.is_dir():
                for ext in (".mp3", ".wav", ".m4a"):
                    cand = override_audio / f"beat_{idx:02d}{ext}"
                    if cand.exists():
                        custom_beat_audio = cand
                        break

            used_cloud = False
            src_audio = custom_beat_audio or raw_mp3
            if custom_beat_audio is None:
                beat_speaker = assigned_speakers[idx] if idx < len(assigned_speakers) else str(beat.get("speaker") or "narr").strip().lower()
                sp_voice, base_style = _SPEAKER_GEMINI_VOICES.get(
                    beat_speaker, (gemini_tts_voice, "natural native Indian Hindi horror storyteller, deep warm chest voice, calm conversational pacing with eerie suspense")
                )
                beat_tone = str(beat.get("tone") or "normal").strip().lower()
                emotion_cue = _EMOTION_STYLE_MAP.get(beat_tone, _EMOTION_STYLE_MAP["normal"])
                if beat.get("jumpscare"):
                    emotion_cue = f"{emotion_cue}, sudden startled gasp at climax"
                sp_style = f"{base_style}; emotion: {emotion_cue}"
                prefer_multi_gemini = (
                    os.getenv("YT_MULTI_CHAR_VOICE", "0") == "1"
                    or os.getenv("YT_3D_RENDER", "0") == "1"
                ) and bool(_gemini_tts_keys(gemini_key))
                multi_only = os.getenv("YT_MULTI_CHAR_VOICE", "0") == "1"
                if prefer_multi_gemini:
                    gemini_wav = audio_dir / f"beat_{idx:02d}_gemini.wav"
                    if _gemini_tts_beat(
                        vo_text,
                        gemini_wav,
                        gemini_key,
                        voice_name=sp_voice,
                        style=sp_style,
                        speaker=beat_speaker,
                    ):
                        used_cloud = True
                        src_audio = gemini_wav
                if not used_cloud and not multi_only and tts_backend in ("sarvam", "hybrid") and sarvam_key:
                    used_cloud = _sarvam_beat(
                        vo_text,
                        raw_mp3,
                        sarvam_key,
                        model=sarvam_model,
                        speaker=sarvam_speaker,
                        language_code=sarvam_lang,
                        pace=float(prof["sarvam_pace"]),
                        pitch=float(prof["sarvam_pitch"]),
                        loudness=float(prof["sarvam_loudness"]),
                        temperature=float(prof.get("sarvam_temp", 0.75)),
                    )
                if not used_cloud and not multi_only and tts_backend in ("hybrid", "elevenlabs") and el_key:
                    used_cloud = _elevenlabs_beat(
                        vo_text,
                        raw_mp3,
                        el_key,
                        el_voice,
                        stability=float(prof["el_stability"]),
                        style=float(prof["el_style"]),
                    )
                if not used_cloud and not multi_only and tts_backend == "elevenlabs" and sarvam_key:
                    used_cloud = _sarvam_beat(
                        vo_text,
                        raw_mp3,
                        sarvam_key,
                        model=sarvam_model,
                        speaker=sarvam_speaker,
                        language_code=sarvam_lang,
                        pace=float(prof["sarvam_pace"]),
                        pitch=float(prof["sarvam_pitch"]),
                        loudness=float(prof["sarvam_loudness"]),
                        temperature=float(prof.get("sarvam_temp", 0.75)),
                    )
                if not used_cloud and not prefer_multi_gemini and tts_backend in ("sarvam", "hybrid", "gemini_tts") and gemini_key:
                    gemini_wav = audio_dir / f"beat_{idx:02d}_gemini.wav"
                    if _gemini_tts_beat(
                        vo_text,
                        gemini_wav,
                        gemini_key,
                        voice_name=sp_voice,
                        style=sp_style,
                        speaker=beat_speaker,
                    ):
                        used_cloud = True
                        src_audio = gemini_wav
                if not used_cloud:
                    if multi_only:
                        raise RuntimeError(
                            f"YT_MULTI_CHAR_VOICE=1: Gemini multi-character TTS failed for beat {idx + 1} "
                            f"(speaker={beat_speaker}, voice={sp_voice}); edge-tts/single-voice fallbacks are disabled."
                        )
                    ev, er, ep = _EDGE_CHARACTER_PROFILES.get(
                        beat_speaker,
                        ("hi-IN-SwaraNeural" if beat_speaker in _FEMALE_SPEAKERS else voice, str(prof["edge_rate"]), str(prof["edge_pitch"])),
                    )
                    try:
                        asyncio.run(
                            _edge_tts_beat(
                                vo_text,
                                raw_mp3,
                                voice=ev,
                                rate=er,
                                pitch=ep,
                            )
                        )
                    except Exception:
                        sapi_wav = audio_dir / f"beat_{idx:02d}_sapi.wav"
                        if not _windows_sapi_fallback(vo_text, sapi_wav):
                            raise
                        src_audio = sapi_wav

            pause_after = float(beat.get("pause_after", 0.08))
            if idx == len(beats) - 1:
                pause_after = max(0.65, pause_after)
            # Trim leading dead air on Beat 0 so voice hits at 0.0s, and trim trailing dead air gently
            af_parts = []
            if idx == 0:
                af_parts.append("silenceremove=start_periods=1:start_silence=0.02:start_threshold=-42dB")
            af_parts.append(
                "areverse,silenceremove=start_periods=1:start_silence=0.10:start_threshold=-48dB,areverse"
            )
            if prof["tone"] == "whisper":
                af_parts.extend([
                    "equalizer=f=150:t=q:w=1.1:g=3.2",
                    "equalizer=f=4500:t=q:w=1.3:g=1.4",
                    "aecho=0.84:0.88:48|96:0.26|0.14",
                ])
            # Character-specific deep mature horror vocal shaping
            if beat_speaker in ("bhoot", "bhoot_aurat"):
                af_parts.extend([
                    "asetrate=44100*0.92,aresample=44100,atempo=1.087",
                    "aecho=0.80:0.90:58|118:0.32|0.18",
                ])
            elif beat_speaker == "narr":
                af_parts.extend([
                    "asetrate=44100*0.93,aresample=44100,atempo=1.075",
                    "equalizer=f=100:t=q:w=0.9:g=5.0",
                    "equalizer=f=240:t=q:w=1.1:g=1.8",
                ])
            elif beat_speaker == "beta":
                af_parts.extend([
                    "asetrate=44100*0.95,aresample=44100,atempo=1.053",
                    "equalizer=f=120:t=q:w=1.0:g=3.2",
                ])
            elif beat_speaker == "chacha":
                af_parts.extend([
                    "asetrate=44100*0.95,aresample=44100,atempo=1.053",
                    "equalizer=f=115:t=q:w=1.0:g=3.6",
                ])
            elif beat_speaker == "dadi":
                af_parts.append("equalizer=f=130:t=q:w=1.0:g=2.8")
            af_parts.extend([
                f"volume={float(prof['vol']):.2f}",
                f"apad=pad_dur={pause_after:.2f}",
            ])
            subprocess.run(
                [
                    ffmpeg, "-y", "-i", str(src_audio),
                    "-af", ",".join(af_parts),
                    "-ar", "44100", "-ac", "1", str(wav_path),
                ],
                capture_output=True, check=True,
            )
            total_dur = probe_duration(wav_path)
            speech_dur = max(0.3, total_dur - pause_after)
        start_t = cur_t
        end_t = cur_t + total_dur
        beat_timings.append({
            "index": idx,
            "start": round(start_t, 3),
            "speech_end": round(start_t + speech_dur, 3),
            "end": round(end_t, 3),
            "duration": round(total_dur, 3),
            "vo": vo_text,
            "sfx": beat.get("sfx"),
            "tone": beat.get("tone"),
            "jumpscare": bool(beat.get("jumpscare")),
            "wav": str(wav_path),
        })
        srt_lines.append(f"{idx + 1}\n{_fmt_srt_ts(start_t)} --> {_fmt_srt_ts(start_t + speech_dur)}\n{vo_text}\n")
        concat_inputs.append(wav_path)
        cur_t = end_t

    srt_path = work_dir / "transcript.srt"
    srt_path.write_text("\n".join(srt_lines), encoding="utf-8")

    # Concatenate clean VO track
    list_txt = audio_dir / "vo_concat.txt"
    list_txt.write_text("\n".join(f"file '{p.resolve().as_posix()}'" for p in concat_inputs), encoding="utf-8")
    vo_master = audio_dir / "vo_master.wav"
    subprocess.run(
        [ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(list_txt), "-c", "copy", str(vo_master)],
        capture_output=True, check=True,
    )

    # Mix ReferenceReels-matched warm baritone voice + wide stereo horror pad + foley SFX -> -14.2 LUFS
    sfx_pack = ensure_sfx_pack(work_dir.parent.parent / "_sfx_cache", drone_duration=max(120.0, cur_t + 10.0))
    master_wav = work_dir / "master_audio.wav"
    amb_vol = float(prod.get("ambient_volume_db", -12)) + 2.5
    sfx_vol = prod.get("sfx_volume_db", -6)

    cmd = [ffmpeg, "-y", "-i", str(vo_master), "-stream_loop", "-1", "-i", str(sfx_pack["drone"])]
    horror_master = bool(prod.get("horror_voice_mastering", True))
    # Deep resonant horror voice + wider scary background music drone + punchier SFX -> -14.0 LUFS
    vo_chain = (
        "[0:a]highpass=f=60,equalizer=f=115:t=q:w=0.9:g=4.4,equalizer=f=360:t=q:w=1.2:g=-1.8,"
        "equalizer=f=3200:t=q:w=1.3:g=-0.4,lowpass=f=10800,"
        "aecho=0.88:0.86:38|72:0.18|0.09,"
        "acompressor=threshold=-19dB:ratio=3.2:attack=8:release=110:makeup=2.6,"
        "aformat=channel_layouts=stereo,asplit=2[vo_main][vo_sc]"
        if horror_master
        else "[0:a]aformat=channel_layouts=stereo,asplit=2[vo_main][vo_sc]"
    )
    filter_parts = [
        vo_chain,
        f"[1:a]atrim=0:{cur_t:.3f},aformat=channel_layouts=stereo,adelay=0|18,volume={amb_vol:.1f}dB[amb_raw]",
        "[amb_raw][vo_sc]sidechaincompress=threshold=0.08:ratio=2.0:attack=30:release=360[amb_ducked]",
    ]
    mix_labels = ["[vo_main]", "[amb_ducked]"]
    input_idx = 2
    for b_idx, b in enumerate(beat_timings):
        sk = b.get("sfx")
        tone_b = (b.get("tone") or "").lower().strip()
        is_jump = bool(b.get("jumpscare")) or ((sk in ("slam", "sting", "shriek")) and (tone_b in ("panic", "shout")))
        if bool(b.get("jumpscare")) and sk in (None, "sting"):
            sk = "shriek"
        elif not sk:
            if tone_b in ("panic", "shout"):
                sk = "slam"
            elif tone_b == "whisper":
                sk = "breath"
            elif b_idx == 0:
                sk = "sting"
            elif b_idx % 3 == 2:
                sk = "creak" if b_idx % 2 == 0 else "heartbeat"
        eff_sfx_vol = float(sfx_vol) + (6.0 if is_jump else (2.5 if sk in ("riser", "creak", "sting") else -2.0))
        if sk and sk in sfx_pack:
            cmd.extend(["-i", str(sfx_pack[sk])])
            delay_ms = int(b["start"] * 1000)
            lbl = f"sfx{input_idx}"
            if sk in ("slam", "sting", "riser", "shriek", "creak"):
                filter_parts.append(
                    f"[{input_idx}:a]aformat=channel_layouts=stereo,aecho=0.8:0.85:28|54:0.22|0.10,"
                    f"adelay={delay_ms}|{delay_ms + 8},volume={eff_sfx_vol:.1f}dB[{lbl}]"
                )
            else:
                filter_parts.append(
                    f"[{input_idx}:a]aformat=channel_layouts=stereo,adelay={delay_ms}|{delay_ms + 6},volume={eff_sfx_vol:.1f}dB[{lbl}]"
                )
            mix_labels.append(f"[{lbl}]")
            input_idx += 1

    filter_parts.append(
        f"{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=first:normalize=0,"
        "loudnorm=I=-14.0:TP=-1.0:LRA=6.0[out]"
    )
    cmd.extend(["-filter_complex", ";".join(filter_parts), "-map", "[out]", "-ar", "44100", "-ac", "2", str(master_wav)])
    subprocess.run(cmd, capture_output=True, check=True)

    timings_path = work_dir / "beat_timings.json"
    timings_path.write_text(json.dumps(beat_timings, indent=2, ensure_ascii=False), encoding="utf-8")
    return {
        "duration": round(cur_t, 3),
        "srt_path": str(srt_path),
        "master_audio": str(master_wav),
        "beat_timings": beat_timings,
    }
