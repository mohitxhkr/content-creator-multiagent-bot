#!/usr/bin/env python3
"""deadair.py - an edit decision list from a timestamped transcript.

    python deadair.py transcript.srt            # or .vtt, or whisper .json
    python deadair.py transcript.srt --floor 0.35 --json
"""
import json
import os
import re
import sys

FILLER_ONLY = re.compile(
    r"^[\s,.-]*((um+|uh+|er+|ah+|so|okay|ok|right|yeah|like|anyway|basically|"
    r"actually|you know|i mean|let me see|hold on|toh|matlab|haan|accha)[\s,.-]*)+$",
    re.I,
)


def parse_ts(s: str) -> float:
    s = s.strip().replace(",", ".")
    p = s.split(":")
    return int(p[0]) * 3600 + int(p[1]) * 60 + float(p[2]) if len(p) == 3 else int(p[0]) * 60 + float(p[1])


def load(path: str) -> list[tuple[float, float, str]]:
    with open(path, encoding="utf-8", errors="replace") as fh:
        raw = fh.read()
    if path.endswith(".json"):
        d = json.loads(raw)
        segs = d.get("segments", d if isinstance(d, list) else [])
        return [(float(s["start"]), float(s["end"]), (s.get("text") or "").strip()) for s in segs]
    cues, cur = [], None
    for line in raw.splitlines():
        m = re.match(r"\s*(\d[\d:.,]+)\s*-->\s*(\d[\d:.,]+)", line)
        if m:
            cur = [parse_ts(m.group(1)), parse_ts(m.group(2)), []]
            cues.append(cur)
        elif cur is not None and line.strip() and not line.strip().isdigit():
            cur[2].append(line.strip())
    return [(a, b, " ".join(t)) for a, b, t in cues if t]


def norm(t: str) -> list[str]:
    return re.sub(r"[^a-z\u0900-\u097f ]", "", t.lower()).split()


def analyze_cues(cues: list[tuple[float, float, str]], floor: float = 0.45) -> dict:
    dur = cues[-1][1]
    cuts = []
    for i, (s, e, t) in enumerate(cues):
        if FILLER_ONLY.match(t):
            cuts.append({"kind": "FILLER", "start": s, "end": e, "why": t.strip()[:48]})
        if i:
            gap = s - cues[i - 1][1]
            if gap > floor:
                keep = floor / 2
                cuts.append({
                    "kind": "DEAD",
                    "start": round(cues[i - 1][1] + keep, 3),
                    "end": round(s - keep, 3),
                    "why": f"{gap:.2f}s gap",
                })
        if t.strip() and not FILLER_ONLY.match(t):
            j = i - 1
            while j >= 0 and (FILLER_ONLY.match(cues[j][2]) or not cues[j][2].strip()):
                j -= 1
            if j >= 0:
                a1, b1 = norm(cues[j][2])[:5], norm(t)[:5]
                if len(a1) >= 3 and a1 == b1:
                    cuts.append({
                        "kind": "REPEAT",
                        "start": cues[j][0],
                        "end": cues[j][1],
                        "why": f'restart of "{" ".join(a1)}"',
                    })
    cuts = [c for c in cuts if c["end"] > c["start"]]
    cuts.sort(key=lambda c: c["start"])
    removed = sum(c["end"] - c["start"] for c in cuts)
    return {
        "duration": round(dur, 3),
        "cues": len(cues),
        "cuts": cuts,
        "removed": round(removed, 3),
        "out": round(dur - removed, 3),
    }


def main() -> None:
    a = sys.argv[1:]
    as_json = "--json" in a
    a = [x for x in a if x != "--json"]
    floor = float(a[a.index("--floor") + 1]) if "--floor" in a else 0.45
    a = [x for x in a if not x.startswith("--") and not re.match(r"^[\d.]+$", x)]
    if not a or not os.path.exists(a[0]):
        print(__doc__)
        sys.exit(1)
    cues = load(a[0])
    if not cues:
        print("no cues found - is this an srt, vtt or whisper json?")
        sys.exit(1)
    res = analyze_cues(cues, floor=floor)
    res["source"] = a[0]
    if as_json:
        print(json.dumps(res, indent=1, ensure_ascii=False))
        return
    dur = res["duration"]
    removed = res["removed"]
    print(f"\n  {a[0]}   {dur:.2f}s in, {res['cues']} cues, dead-air floor {floor}s\n")
    for c in res["cuts"]:
        print(f"    {c['kind']:<7} {c['start']:8.2f} -> {c['end']:8.2f}   {c['end']-c['start']:5.2f}s   {c['why']}")
    pct = (removed / dur * 100) if dur else 0.0
    print(f"\n  {len(res['cuts'])} cuts, {removed:.2f}s removed, {res['out']:.2f}s out ({pct:.1f}% shorter)\n")


if __name__ == "__main__":
    main()
