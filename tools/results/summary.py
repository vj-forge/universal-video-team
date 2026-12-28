# -*- coding: utf-8 -*-
"""Records and summarizes the results of published videos. Each format is compared only with itself.

  python tools/results/summary.py
  python tools/results/summary.py --format short
  python tools/results/summary.py --record video=001-solar views_7d=1200 ctr=6.4 retention_avg=41
Recording the same video again updates only the fields you give.
"""
import argparse, csv, os, statistics, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import TEAM, die, read_json

PATH = TEAM / "results" / "results.csv"
FIELDS = ["video", "format", "date", "title", "topic", "title_formula", "thumb_concept", "script_version", "minutes",
          "impressions", "ctr", "views_48h", "views_7d", "retention_30s", "retention_avg", "chose_to_view_pct", "ab_winner", "notes"]
FACTORS = {"topic": "Topic", "title_formula": "Title formula", "thumb_concept": "Thumbnail concept", "script_version": "Script version"}
NUMBERS = FIELDS[8:16]


def number(t):
    t = (t or "").strip().replace("%", "").replace(" ", "")
    if "," in t and "." in t:                       # 1,234.5 or 1.234,5: the last mark is the decimal one
        t = t.replace(",", "") if t.rfind(".") > t.rfind(",") else t.replace(".", "").replace(",", ".")
    elif "," in t:
        t = t.replace(",", "" if len(t.rsplit(",", 1)[1]) == 3 else ".")
    elif t.count(".") > 1:
        t = t.replace(".", "")
    try:
        return float(t)
    except ValueError:
        return None


def load():
    if not PATH.is_file():
        return []
    with open(PATH, encoding="utf-8-sig", newline="") as f:
        return [{c: (r.get(c) or "").strip() for c in FIELDS} for r in csv.DictReader(f)]


def save(rows):
    PATH.parent.mkdir(exist_ok=True)
    tmp = PATH.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, FIELDS)
        w.writeheader()
        w.writerows(rows)
    try:
        os.replace(tmp, PATH)
    except PermissionError:
        tmp.unlink()
        die("Close results.csv in your spreadsheet program and try again.")


def record(items):
    d = {}
    for x in items:
        k, _, v = x.partition("=")
        if k not in FIELDS:
            die("Unknown field: %s. Use: %s" % (k, ", ".join(FIELDS)))
        if k in NUMBERS and v and number(v) is None:
            die("%s must be a number: %s" % (k, v))
        d[k] = v.strip()
    if not d.get("video"):
        die("Give video=NNN-name")
    rows = load()
    row = next((r for r in rows if r["video"] == d["video"]), None)
    if row is None:
        row = dict.fromkeys(FIELDS, "")
        rows.append(row)
    row.update(d)
    row["format"] = row["format"] or (read_json(TEAM / "videos" / d["video"] / "project.json", {}) or {}).get("format", "")
    if not row["format"]:
        die("Give format=... (the project folder was not found)")
    save(rows)
    print("Recorded:", d["video"])


def show(name, rows):
    print("== %s: %d video(s)" % (name, len(rows)))
    seen = [(r, number(r["views_7d"])) for r in rows]
    missing = [r["video"] for r, v in seen if v is None]
    seen = [(r, v) for r, v in seen if v is not None]
    if missing:
        print("No 7-day numbers yet:", ", ".join(missing))
    if len(seen) < 5:
        print("Too little to conclude (at least 5). Treat this as a hint:")
        for r, v in seen:
            print("  %s: %d views, CTR %s, retention %s" % (r["title"] or r["video"], v, r["ctr"] or "?", r["retention_avg"] or "?"))
        print()
        return
    med = statistics.median(v for _, v in seen) or 1
    print("Median: %d views in 7 days" % med)
    for f, label in FACTORS.items():
        groups = {}
        for r, v in seen:
            if r[f]:
                groups.setdefault(r[f], []).append((v / med, number(r["ctr"]), number(r["retention_avg"])))
        if groups:
            print(label)
        for k, xs in sorted(groups.items(), key=lambda x: -statistics.median(y[0] for y in x[1])):
            def mid(i):
                ys = [x[i] for x in xs if x[i] is not None]
                return "%.1f" % statistics.median(ys) if ys else "?"
            print("  %-34s %sx the median | CTR %s | retention %s | %d video(s)%s" % (
                k[:34], mid(0), mid(1), mid(2), len(xs), "" if len(xs) >= 3 else "  (too few)"))
    print()


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--record", nargs="+", metavar="field=value")
    p.add_argument("--format")
    a = p.parse_args()
    if a.record:
        return record(a.record)
    rows = load()
    names = [a.format] if a.format else sorted({r["format"] for r in rows})
    if not rows:
        print("No results yet. Use the reference videos of the niche.")
    for n in names:
        show(n, [r for r in rows if r["format"] == n])


if __name__ == "__main__":
    main()
