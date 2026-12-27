"""Configuration and path helpers for the YouTube 2D Animation Studio."""
import json
import os
from pathlib import Path
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parents[2]
load_dotenv(ROOT_DIR / ".env")

# Keep multi-GB AI model caches on the project workspace drive instead of C:
_CACHE_ROOT = ROOT_DIR / ".cache"
os.environ.setdefault("HF_HOME", str(_CACHE_ROOT / "huggingface"))
os.environ.setdefault("TORCH_HOME", str(_CACHE_ROOT / "torch"))
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

CONFIG_PATH = ROOT_DIR / "config" / "channel_config.json"
VOICE_PATH = ROOT_DIR / "config" / "voice.md"


def load_config() -> dict:
    with open(CONFIG_PATH, encoding="utf-8") as fh:
        return json.load(fh)


def load_voice_profile() -> str:
    if VOICE_PATH.exists():
        return VOICE_PATH.read_text(encoding="utf-8")
    return ""


def get_ffmpeg_exe() -> str:
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def get_gemini_api_keys(primary: str = "") -> list[str]:
    """Return deduplicated Gemini API keys in failover order: primary -> _2 -> _3 -> _4 -> BACKUP."""
    keys: list[str] = []
    for raw in (
        primary,
        os.getenv("GEMINI_API_KEY", ""),
        os.getenv("GEMINI_API_KEY_2", ""),
        os.getenv("GEMINI_API_KEY_3", ""),
        os.getenv("GEMINI_API_KEY_4", ""),
        os.getenv("GEMINI_BACKUP_API_KEY", ""),
    ):
        k = (raw or "").strip()
        if k and k not in keys:
            keys.append(k)
    return keys


def ensure_dirs(cfg: dict | None = None) -> dict[str, Path]:
    cfg = cfg or load_config()
    paths = {}
    for key, rel in cfg.get("paths", {}).items():
        p = ROOT_DIR / rel
        p.mkdir(parents=True, exist_ok=True)
        paths[key] = p
    return paths
