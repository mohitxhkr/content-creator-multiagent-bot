#!/usr/bin/env python3
"""hookscore.py - score a YouTube hook before you waste a take on it.

Five properties, 0-100 each, and a verdict that is 60% the mean and 40% the weakest one.
Supports English and Hindi/Hinglish hooks (storytelling & creator formats).

    python hookscore.py hooks.txt            # one hook per line, ranked
    python hookscore.py --hook "one line"    # score a single hook
    python hookscore.py --json hooks.txt     # machine-readable
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(HERE, "hooks.json"), encoding="utf-8") as _fh:
    FORMULAS = json.load(_fh)["hooks"]

FILLER = {
    "basically", "actually", "literally", "just", "really", "very", "so", "kind", "sort", "like",
    "guys", "hey", "welcome", "today", "video", "subscribe", "channel", "dosto", "namaste", "aaj",
}
VAGUE = {
    "amazing", "incredible", "insane", "crazy", "huge", "massive", "game", "changer", "secret",
    "powerful", "ultimate", "best", "revolutionary", "mind", "blowing", "unbelievable", "bhayanak",
}
CONCRETE = re.compile(
    r"\b(\d[\d,.]*\s?(%|k|m|x|s|h|km|m|baje)?|\$\d|\d{1,2}:\d{2}|\d+\s?(second|minute|hour|day|week|month|year|ghante|din|baje)s?)\b",
    re.I,
)
YOU = re.compile(
    r"\b(you|your|you're|youre|yourself|tum|tumhara|tumhari|tumhare|tumhe|tumko|aap|aapka|aapki)\b",
    re.I,
)
STAKE = re.compile(
    r"\b(lose|lost|wasting|waste|quit|fail|broke|cost|risk|before|stop|never|die|dying|dead|"
    r"zinda|maut|marna|khatra|galti|galat|aakhri|bachna|khatam|faisla|skip|locked|trapped)\b",
    re.I,
)
CURIOSITY = re.compile(
    r"\b(why|how|what|which|until|before|but|nobody|almost|except|reason|actually|"
    r"kyun|kaise|kaun|kya|lekin|par|tabhi|asal|peeche|magar|wajah|sawaal|sirf)\b",
    re.I,
)


def words(t: str) -> list[str]:
    return re.findall(r"[a-z0-9'%$:\u0900-\u097f]+", t.lower())


HINGLISH_MARKERS = {
    "kya", "kyun", "kaun", "kahan", "kab", "kaise", "kitne", "kisko", "kisne", "ka", "ki", "ke", "ko",
    "se", "par", "pe", "mein", "aur", "ya", "toh", "hi", "bhi", "mat", "na", "nahi", "tha", "thi", "the",
    "hai", "hain", "ho", "hua", "hui", "hoga", "hogi", "tum", "tumhe", "tumko", "tumhara", "tumhari",
    "tumhare", "aap", "aapka", "aapki", "main", "mera", "meri", "mere", "hum", "woh", "yeh", "is", "us",
    "ek", "do", "teen", "chaar", "paanch", "raat", "baje", "din", "subah", "shaam", "ghar", "kamra",
    "darwaza", "khidki", "chhat", "kuan", "gaon", "jungle", "rasta", "pahaad", "chudail", "bhoot", "pret",
    "aakhri", "peeche", "aage", "andar", "bahar", "neeche", "upar", "zinda", "khatra", "dar", "aawaz",
    "chehra", "haath", "aankh", "aankhein", "dekhna", "dekha", "sunna", "suna", "bhaago", "mudna", "mudo",
    "rukna", "ruko", "khula", "band", "rahasya", "rahasyami", "raaz", "kahani", "sacchi", "asli", "dadi",
    "nani", "maa", "bhai", "behen", "bacha", "bache", "bachi", "ladki", "ladka", "chowkidar", "sannata",
    "saaya", "parchhai", "sheesha", "nazar", "galat", "galti", "shart", "niyam", "waqt", "pal", "sirf",
    "tabhi", "lekin", "magar", "agar", "warna", "abhi", "phir", "jab", "tab", "baad", "pehle", "wapas",
    "khauf", "haveli", "kothi", "naukri", "chakwa", "bypass", "peepal", "shamshan", "kabristan", "kapde",
    "jhooth", "jhoot", "karoge", "karo", "batao", "chhupa", "bina", "akele", "akela", "akeli", "kala",
    "jadu", "sookhe", "nadi", "pul", "gaadi", "raasta",
}


def count_hinglish_cues(t: str) -> int:
    """Count distinct Roman Hinglish words or Devanagari tokens in text."""
    toks = words(str(t or ""))
    dev = sum(1 for w in toks if re.search(r"[\u0900-\u097f]", w))
    rom = len({w for w in toks if w in HINGLISH_MARKERS})
    return dev + rom


def has_hinglish_cues(t: str, min_cues: int = 2) -> bool:
    """Return True when text carries at least min_cues Hinglish/Hindi markers."""
    return count_hinglish_cues(t) >= min_cues


def specificity(t: str) -> int:
    w = words(t)
    if not w:
        return 0
    nums = len(CONCRETE.findall(t))
    vague = sum(1 for x in w if x in VAGUE)
    filler = sum(1 for x in w if x in FILLER)
    s = 34 + nums * 22 - vague * 16 - filler * 5
    s += min(18, 6 * sum(1 for x in t.split()[1:] if x[:1].isupper()))
    return max(0, min(100, s))


def address(t: str) -> int:
    n = len(YOU.findall(t))
    first = 30 if YOU.search(" ".join(t.split()[:7])) else 0
    return max(0, min(100, 26 + n * 20 + first))


def stakes(t: str) -> int:
    n = len(STAKE.findall(t))
    return max(0, min(100, 22 + n * 26 + (14 if CONCRETE.search(t) else 0)))


def curiosity(t: str) -> int:
    n = len(CURIOSITY.findall(t))
    q = 18 if t.strip().endswith("?") else 0
    closed = -18 if re.search(r"\b(because|so that|which means|kyunki|isliye)\b", t, re.I) else 0
    return max(0, min(100, 24 + n * 17 + q + closed))


def brevity(t: str) -> int:
    n = len(words(t))
    if n == 0:
        return 0
    if 9 <= n <= 26:
        return 100
    if n < 9:
        return max(30, 100 - (9 - n) * 11)
    return max(10, 100 - (n - 26) * 7)


PROPS = [
    ("SPECIFICITY", specificity),
    ("ADDRESS", address),
    ("STAKES", stakes),
    ("CURIOSITY", curiosity),
    ("BREVITY", brevity),
]


def classify(t: str) -> tuple[str, int]:
    best, hits = None, 0
    for f in FORMULAS:
        n = sum(1 for p in f["match"] if re.search(p, t, re.I))
        if n > hits:
            best, hits = f, n
    return (best["name"] if best else "Unclassified"), hits


def score(t: str):
    parts = {n: fn(t) for n, fn in PROPS}
    vals = list(parts.values())
    verdict = round(0.6 * (sum(vals) / len(vals)) + 0.4 * min(vals))
    name, hits = classify(t)
    return parts, verdict, name, hits


def band(v: int) -> str:
    return "STRONG" if v >= 72 else "WORKABLE" if v >= 55 else "WEAK"


FIX = {
    "SPECIFICITY": "swap one adjective for a number, a time (04:07), a distance, or a name",
    "ADDRESS": "say 'you' or 'tum/tumhara' in the first six words",
    "STAKES": "name what it costs them (danger, loss, survival) right now",
    "CURIOSITY": "cut the half of the sentence that answers itself",
    "BREVITY": "9 to 26 words. Read it out loud and stop where you run out of breath",
}


def report(t: str, parts: dict[str, int], verdict: int, name: str, hits: int) -> None:
    print(f"\n  {t.strip()}")
    print(f"  {'-' * min(72, max(20, len(t.strip())))}")
    for k, v in parts.items():
        print(f"    {k:<12} {v:3d}  {'#' * (v // 5)}")
    print(f"    {'VERDICT':<12} {verdict:3d}  {band(verdict)}")
    print(
        f"    formula      {name}"
        + (f"  ({hits} pattern{'s' if hits != 1 else ''} matched)" if hits else "  (no formula matched - check if summary)")
    )
    low = min(parts, key=parts.get)
    print(f"    weakest      {low} - {FIX[low]}")


def score_hooks_list(lines: list[str]) -> list[dict]:
    out = []
    for t in lines:
        if not t.strip():
            continue
        parts, verdict, name, hits = score(t)
        out.append({
            "hook": t.strip(),
            "properties": parts,
            "verdict": verdict,
            "band": band(verdict),
            "formula": name,
            "matched": hits,
        })
    out.sort(key=lambda r: -r["verdict"])
    return out


def main() -> None:
    a = sys.argv[1:]
    as_json = "--json" in a
    a = [x for x in a if x != "--json"]
    if "--hook" in a:
        lines = [a[a.index("--hook") + 1]]
    elif a and os.path.exists(a[0]):
        lines = [l for l in open(a[0], encoding="utf-8").read().splitlines() if l.strip()]
    else:
        print(__doc__)
        sys.exit(1 if not a else 0)
    out = score_hooks_list(lines)
    if as_json:
        print(json.dumps([{k: v for k, v in r.items() if k != "matched"} for r in out], indent=1, ensure_ascii=False))
        return
    for r in out:
        report(r["hook"], r["properties"], r["verdict"], r["formula"], r["matched"])
    if len(out) > 1:
        print(f"\n  winner: {out[0]['hook'].strip()}  ({out[0]['verdict']}, {out[0]['band']})\n")


if __name__ == "__main__":
    main()
