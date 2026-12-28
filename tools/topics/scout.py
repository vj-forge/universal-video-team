# -*- coding: utf-8 -*-
"""Finds proven YouTube videos and compares each one with the median of its own channel.

  python tools/topics/scout.py                                    search terms of channel.md
  python tools/topics/scout.py --search "home solar panels"       only this subject
  python tools/topics/scout.py --search "painel solar" --language pt
  python tools/topics/scout.py --shorts                           up to 3 minutes, sorted by views (no multiple)
Output: topics/<date>_<time>.json and .csv
"""
import argparse, csv, datetime as dt, re, statistics, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import TEAM, channel, die, write_json


def extract(url, n):
    import yt_dlp
    opts = {"quiet": True, "no_warnings": True, "extract_flat": "in_playlist", "skip_download": True,
            "playlistend": n, "ignoreerrors": True, "extractor_args": {"youtubetab": {"approximate_date": [""]}}}
    with yt_dlp.YoutubeDL(opts) as y:
        r = y.extract_info(url, download=False) or {}
    return [e for e in (r.get("entries") or []) if e]


def age(e, now):
    t = e.get("timestamp")
    return (now - t) / 86400 if t else None


def read_channel(url, now, ext):
    vids = [v for v in ext(url.rstrip("/") + "/videos", 60) if v.get("view_count")]
    mature = [v["view_count"] for v in vids if (age(v, now) or 99) >= 4]
    ages = [d for d in (age(v, now) for v in vids) if d is not None]
    return {"median": statistics.median(mature) if len(mature) >= 4 else None,
            "ages": {v["id"]: age(v, now) for v in vids},
            # the age of the channel is only known if the whole list fits in the query
            "first_video_days": round(max(ages)) if ages and len(vids) < 60 else None}


def scout(terms, per_search=20, min_minutes=3, max_channels=30, shorts=False, ext=extract, now=None):
    now, vids = now or time.time(), {}
    for lang, term in terms:
        print("Searching [%s] %s" % (lang, term), flush=True)
        for e in ext("ytsearch%d:%s" % (per_search, term + (" #shorts" if shorts else "")), per_search):
            d = e.get("duration") or 0
            if (0 < d <= 180 if shorts else d >= min_minutes * 60) and e.get("view_count") and e.get("channel_url"):
                vids.setdefault(e["id"], {**e, "language": lang, "search": term})
    urls = list(dict.fromkeys(v["channel_url"] for v in sorted(vids.values(), key=lambda v: -v["view_count"])))
    # small channels end up last: alternate big and small. The Shorts tab has no view counts, so no median there
    order = [] if shorts else list(dict.fromkeys(u for pair in zip(urls, reversed(urls)) for u in pair))[:max_channels]
    chans = {}
    for i, u in enumerate(order, 1):
        print("Channel %d of %d" % (i, len(order)), flush=True)
        try:
            chans[u] = read_channel(u, now, ext)
        except Exception as e:
            print("  skipped: %s" % e)
    out = []
    for v in vids.values():
        c = chans.get(v["channel_url"]) or {}
        days, med, first = c.get("ages", {}).get(v["id"]) or age(v, now), c.get("median"), c.get("first_video_days")
        out.append({"title": v.get("title"), "channel": v.get("channel"), "views": v["view_count"],
                    "multiple": round(v["view_count"] / med, 1) if med else None,
                    "days": round(days) if days is not None else None,
                    "views_per_day": round(v["view_count"] / max(1, days)) if days is not None else None,
                    "minutes": round(v["duration"] / 60, 1), "language": v["language"], "search": v["search"],
                    "channel_median": med, "new_channel": bool(first is not None and first <= 31),
                    "url": "https://www.youtube.com/watch?v=" + v["id"], "channel_url": v["channel_url"]})
    return sorted(out, key=lambda s: -s["views"]) if shorts else sorted(out, key=lambda s: (not s["new_channel"], -(s["multiple"] or 0)))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--search", action="append", help="your own term (can repeat)")
    p.add_argument("--language", help="label of the --search terms")
    p.add_argument("--per-search", type=int, default=20)
    p.add_argument("--min-minutes", type=float, default=3)
    p.add_argument("--max-channels", type=int, default=30)
    p.add_argument("--shorts", action="store_true")
    a = p.parse_args()
    try:
        import yt_dlp  # noqa: F401
    except ImportError:
        die("yt-dlp is missing. Run: pip install -r requirements.txt")
    ch = channel()
    if a.search:
        terms = [(a.language or ch["language"], t) for t in a.search]
    else:                                              # channel.md:  - search_terms: en=term one; pt=termo dois
        terms = []
        for item in filter(None, (x.strip() for x in ch["search_terms"].split(";"))):
            m = re.match(r"([a-z]{2}(?:-[A-Za-z]{2})?)=(.+)", item)
            terms.append((m[1], m[2].strip()) if m else (ch["language"], item))
    if not terms:
        die("No search terms. Use --search, or fill '- search_terms:' in channel.md.")
    r = scout(terms, a.per_search, a.min_minutes, a.max_channels, a.shorts)
    if not r:
        die("Nothing found. If the internet is fine, update yt-dlp: pip install -U yt-dlp")
    base = TEAM / "topics" / dt.datetime.now().strftime("%Y-%m-%d_%H%M" + ("_shorts" if a.shorts else ""))
    write_json(base.with_suffix(".json"), r)
    with open(base.with_suffix(".csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(r[0]))
        w.writeheader()
        w.writerows(r)
    print("\n%d videos in %s\n" % (len(r), base.with_suffix(".json")))
    for s in r[:25]:
        print("%6sx %10d views %5s days  %s%s | %s | %s" % (s["multiple"] or "?", s["views"], s["days"] if s["days"] is not None else "?",
              "[NEW CHANNEL] " if s["new_channel"] else "", s["title"], s["channel"], s["url"]))


if __name__ == "__main__":
    main()
