#!/usr/bin/env python3
"""retention.py - read a YouTube Studio audience-retention export and find the leaks.

    python retention.py retention.csv
    python retention.py retention.csv --transcript transcript.srt
    python retention.py retention.csv --json
"""
import csv
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
from deadair import load as load_cues  # noqa: E402


def load_csv(path: str) -> list[tuple[float, float]]:
    rows = []
    with open(path, newline="", encoding="utf-8-sig", errors="replace") as fh:
        for r in csv.reader(fh):
            nums = []
            for c in r:
                c = c.strip().replace("%", "").replace(",", "")
                try:
                    nums.append(float(c))
                except ValueError:
                    nums.append(None)
            vals = [n for n in nums if n is not None]
            if len(vals) >= 2:
                rows.append((vals[0], vals[1]))
    return rows


def analyze_retention(rows: list[tuple[float, float]], dur: float | None = None, transcript_path: str | None = None) -> dict:
    xs = [r[0] for r in rows]
    ys = [r[1] for r in rows]
    pct_axis = max(xs) <= 100.5

    def at(x: float) -> float:
        return (x / 100.0 * dur) if (pct_axis and dur) else x

    start = ys[0] or 100.0
    cutoff = 30.0 if not pct_axis else (30.0 / dur * 100 if dur else 10.0)
    hook_end = min((y for x, y in rows if x <= cutoff), default=start)
    hook_leak = start - hook_end
    drops = []
    for i in range(1, len(rows)):
        d = ys[i - 1] - ys[i]
        span = xs[i] - xs[i - 1] or 1
        drops.append((d / span, xs[i - 1], xs[i], d))
    drops.sort(reverse=True)
    cliffs = [
        {
            "from": round(a1, 2),
            "to": round(b1, 2),
            "lost": round(d, 2),
            "at_seconds": round(at(a1), 1) if (not pct_axis or dur) else None,
        }
        for _, a1, b1, d in drops[:5]
        if d > 0.8
    ]
    mid = [r[0] for r in drops if r[1] > cutoff]
    slide = sum(mid) / len(mid) if mid else 0.0
    said = {}
    if transcript_path and os.path.exists(transcript_path):
        cues = load_cues(transcript_path)
        for c in cliffs:
            if c["at_seconds"] is None:
                continue
            t = c["at_seconds"]
            near = [q[2] for q in cues if q[0] <= t + 4 and q[1] >= t - 4]
            said[str(c["from"])] = " ".join(near)[:140]
    return {
        "points": len(rows),
        "start": start,
        "hook_leak": round(hook_leak, 2),
        "end": ys[-1],
        "cliffs": cliffs,
        "slide_per_unit": round(slide, 3),
        "said": said,
    }


def main() -> None:
    a = sys.argv[1:]
    as_json = "--json" in a
    a = [x for x in a if x != "--json"]
    tr = a[a.index("--transcript") + 1] if "--transcript" in a else None
    dur = float(a[a.index("--duration") + 1]) if "--duration" in a else None
    files = [x for x in a if not x.startswith("--") and x != tr and (dur is None or x != str(int(dur)) and x != str(dur))]
    if not files or not os.path.exists(files[0]):
        print(__doc__)
        sys.exit(1)
    rows = load_csv(files[0])
    if len(rows) < 8:
        print("could not read at least 8 data points from that csv")
        sys.exit(1)
    out = analyze_retention(rows, dur=dur, transcript_path=tr)
    if as_json:
        print(json.dumps(out, indent=1, ensure_ascii=False))
        return
    hook_leak = out["hook_leak"]
    verdict = "healthy" if hook_leak < 25 else "leaking" if hook_leak < 40 else "severe"
    print(f"\n  {files[0]}   {out['points']} points   {out['start']:.1f}% -> {out['end']:.1f}%\n")
    print(f"  HOOK LEAK   {hook_leak:.1f}% lost in the opening   [{verdict}]")
    print("              under 25 is healthy for this length. Fix the first line before anything else.\n")
    print("  CLIFFS      the moments people actually left")
    for c in out["cliffs"]:
        where = f"{c['at_seconds']:.0f}s" if c["at_seconds"] is not None else f"{c['from']}"
        said = out["said"].get(str(c["from"]), "")
        print(f"    -{c['lost']:5.1f}%  at {where:>8}" + (f'   "{said}"' if said else ""))
    if not out["cliffs"]:
        print("    none steeper than 0.8% - the loss is all slide, not moments")
    print(f"\n  SLIDE       {out['slide_per_unit']:.3f}% per unit across the middle")
    print("              a flat slide is pacing, not content. Cut the middle, do not rewrite it.\n")


if __name__ == "__main__":
    main()
