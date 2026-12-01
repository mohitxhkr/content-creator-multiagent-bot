#!/usr/bin/env python3
"""chapters.py - YouTube chapters from a timestamped transcript.

    python chapters.py transcript.srt            # or .vtt / whisper .json
    python chapters.py transcript.srt --target 8 --json
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
from deadair import load  # noqa: E402

STOP = set(
    "the a an of for to in on and or is are was were be been with this that it as at by from "
    "you your i my we our they them he she but so if then than there here what which who how "
    "when where why not no yes do does did just really very like about into over out up down "
    "can could will would should have has had get got make made go going went one two "
    "tum tumhara tumhari tumhe aur mein par hai hain tha thi the ek woh yeh kya kyun kaise kaun".split()
)


def keywords(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z'\u0900-\u097f]{4,}", text.lower()) if w not in STOP}


def mmss(t: float) -> str:
    ti = int(t)
    h, m, s = ti // 3600, (ti % 3600) // 60, ti % 60
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def build_chapters(cues: list[tuple[float, float, str]], target: int = 7) -> dict:
    dur = cues[-1][1]
    cand = []
    for i in range(1, len(cues)):
        gap = cues[i][0] - cues[i - 1][1]
        before = " ".join(c[2] for c in cues[max(0, i - 12):i])
        after = " ".join(c[2] for c in cues[i:i + 12])
        kb, ka = keywords(before), keywords(after)
        shift = 1 - (len(kb & ka) / len(kb | ka)) if (kb | ka) else 0
        cand.append((gap * 1.6 + shift * 3.2, cues[i][0], i))
    cand.sort(reverse=True)
    picked, MIN = [0.0], 10.0
    for _, t, _ in cand:
        if len(picked) >= target:
            break
        if all(abs(t - p) >= MIN for p in picked) and dur - t >= MIN:
            picked.append(t)
    picked.sort()
    chapters = []
    for n, t in enumerate(picked):
        end = picked[n + 1] if n + 1 < len(picked) else dur
        text = " ".join(c[2] for c in cues if c[0] >= t and c[1] <= end)
        kw = list(keywords(text))
        kw.sort(key=lambda w: -text.lower().count(w))
        title = " ".join(w.capitalize() for w in kw[:3]) or f"Part {n + 1}"
        chapters.append({
            "start": round(t, 2),
            "label": mmss(t),
            "draft_title": title,
            "seconds": round(end - t, 2),
        })
    ok = len(chapters) >= 3 and chapters[0]["start"] == 0 and all(c["seconds"] >= MIN for c in chapters)
    return {"valid": ok, "chapters": chapters}


def main() -> None:
    a = sys.argv[1:]
    as_json = "--json" in a
    a = [x for x in a if x != "--json"]
    target = int(a[a.index("--target") + 1]) if "--target" in a else 7
    a = [x for x in a if not x.startswith("--") and not x.isdigit()]
    if not a or not os.path.exists(a[0]):
        print(__doc__)
        sys.exit(1)
    cues = load(a[0])
    if len(cues) < 6:
        print("too few cues to chapter")
        sys.exit(1)
    res = build_chapters(cues, target=target)
    if as_json:
        print(json.dumps(res, indent=1, ensure_ascii=False))
        return
    print()
    for c in res["chapters"]:
        print(f"  {c['label']} {c['draft_title']}")
    print(
        f"\n  {len(res['chapters'])} chapters"
        f"{'' if res['valid'] else '  -- INVALID: YouTube needs 3+, a 00:00 first entry and 10s minimum each'}"
    )
    print("  Retitle every line before pasting. These are the topic words, not your words.\n")


if __name__ == "__main__":
    main()
