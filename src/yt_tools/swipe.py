#!/usr/bin/env python3
"""swipe.py - rank collected videos by how far each beat its OWN channel, then name the formula.

    python swipe.py collected.json
    python swipe.py collected.json --min 2.0 --json
"""
import json
import os
import re
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(HERE, "hooks.json"), encoding="utf-8") as _fh:
    FORMULAS = json.load(_fh)["hooks"]


def classify(title: str) -> str:
    scored = []
    for f in FORMULAS:
        n = sum(1 for p in f["match"] if re.search(p, title, re.I))
        if n:
            scored.append((n, f["name"]))
    scored.sort(reverse=True)
    return scored[0][1] if scored else "Unclassified"


def rank_outliers(rows: list[dict], min_multiple: float = 1.5) -> dict:
    by: dict[str, list[dict]] = {}
    for r in rows:
        by.setdefault(r.get("channel", "?"), []).append(r)
    out, thin = [], []
    for ch, vids in by.items():
        views = [float(v.get("views", 0) or 0) for v in vids]
        med = statistics.median(views) if views else 0
        if len(vids) < 4:
            thin.append((ch, len(vids)))
            continue
        for v in vids:
            m = (float(v.get("views", 0) or 0) / med) if med else 0
            out.append({
                "channel": ch,
                "title": v.get("title", ""),
                "views": int(v.get("views", 0) or 0),
                "median": int(med),
                "multiple": round(m, 2),
                "formula": classify(v.get("title", "")),
                "url": v.get("url", ""),
                "duration": v.get("duration"),
            })
    out = [r for r in out if r["multiple"] >= min_multiple]
    out.sort(key=lambda r: -r["multiple"])
    return {"total_videos": len(rows), "channels": len(by), "outliers": out, "skipped_thin_channels": thin}


def main() -> None:
    a = sys.argv[1:]
    as_json = "--json" in a
    a = [x for x in a if x != "--json"]
    lo = float(a[a.index("--min") + 1]) if "--min" in a else 1.5
    files = [x for x in a if not x.startswith("--") and not re.match(r"^[\d.]+$", x)]
    if not files or not os.path.exists(files[0]):
        print(__doc__)
        sys.exit(1)
    rows = json.load(open(files[0], encoding="utf-8"))
    if isinstance(rows, dict):
        rows = rows.get("videos", [])
    res = rank_outliers(rows, min_multiple=lo)
    if as_json:
        print(json.dumps({"outliers": res["outliers"], "skipped_thin_channels": res["skipped_thin_channels"]}, indent=1, ensure_ascii=False))
        return
    out = res["outliers"]
    thin = res["skipped_thin_channels"]
    print(f"\n  {res['total_videos']} videos across {res['channels']} channels, outliers at {lo}x or better\n")
    for r in out[:25]:
        print(f"    {r['multiple']:5.2f}x  {r['views']:>9,}  vs {r['median']:>9,} median   {r['channel'][:22]:<22} {r['title'][:52]}")
        print(f"            {r['formula']}")
    if not out:
        print("    nothing cleared the threshold - collect more per channel or lower --min")
    if thin:
        print(f"\n  skipped {len(thin)} channel(s) with under 4 videos collected - a median off one or")
        print("  two videos is not a median: " + ", ".join(f"{c} ({n})" for c, n in thin[:6]))
    counts: dict[str, int] = {}
    for r in out:
        counts[r["formula"]] = counts.get(r["formula"], 0) + 1
    if counts:
        print("\n  formulas among the outliers")
        for f, n in sorted(counts.items(), key=lambda x: -x[1]):
            print(f"    {n:2d}x  {f}")
    print()


if __name__ == "__main__":
    main()
