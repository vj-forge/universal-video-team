# -*- coding: utf-8 -*-
"""Checks the script by counting, not by impression. Limits come from the format card.

  python tools/script/check.py videos/001-name
  python tools/script/check.py --title "Title 1" --title "Title 2"
  python tools/script/check.py --pace            words per minute of this channel
"""
import argparse, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import TEAM, channel, count_words, die, load_project, paragraphs, read_json, read_text

MEDIA_TYPES = ("animation", "stock_video", "stock_image", "ai_image", "footage", "screen")
ALLOWED = {"animated": {"animation"}, "media": set(MEDIA_TYPES) - {"animation"}, "mixed": set(MEDIA_TYPES)}
MOODS = ("calm", "tense", "mysterious", "sad", "epic", "playful", "upbeat", "silence")


def real_pace():
    """Words per minute measured on the last 5 narrated videos."""
    found = []
    for t in sorted((TEAM / "videos").glob("*/audio/timings.json"), key=lambda t: t.stat().st_mtime)[-5:]:
        text, times = t.parent.parent / "narration.txt", read_json(t, [])
        if text.is_file() and times and times[-1]["end_s"] > 20:
            words = count_words(read_text(text))
            if words > 20:
                found.append(words / times[-1]["end_s"] * 60)
    return (sum(found) / len(found), len(found)) if found else (float(channel()["words_per_minute"]), 0)


def check(folder):
    p, card = load_project(folder), load_project(folder)["card"]
    errors, notes, facts = [], [], []
    cue = read_json(folder / "cue_sheet.json")
    if not cue:
        die("cue_sheet.json is missing or empty in %s" % folder)
    spoken = p["voice"] in ("gemini", "recorded")
    pace, measured = real_pace()
    ps = []
    if spoken:
        if not (folder / "narration.txt").is_file():
            die("narration.txt is missing in %s" % folder)
        ps = paragraphs(read_text(folder / "narration.txt"))
        if len(ps) != len(cue):
            errors.append("cue_sheet.json has %d scenes and narration.txt has %d paragraphs." % (len(cue), len(ps)))
    seconds, seen, ai = [], set(), 0
    for i, c in enumerate(cue):
        sid = str(c.get("scene", "?"))
        if sid in seen or not re.fullmatch(r"c\d{3}", sid):
            errors.append("Scene id repeated or not like c001: %s" % sid)
        seen.add(sid)
        need = ["media_type", "visual", "beat"] + (["narration"] if spoken else [])
        missing = [k for k in need if not c.get(k)]
        if missing:
            errors.append("%s is missing: %s" % (sid, ", ".join(missing)))
        kind = c.get("media_type")
        if kind and kind not in ALLOWED[p["visual"]]:
            errors.append("%s: media_type '%s' does not fit visual '%s' (use %s)" % (sid, kind, p["visual"], ", ".join(sorted(ALLOWED[p["visual"]]))))
        if kind == "animation" and not c.get("action"):
            errors.append("%s: animation without 'action' (what moves, and how it ends)" % sid)
        if kind in ("stock_video", "stock_image") and not c.get("search"):
            errors.append("%s: %s without 'search' terms" % (sid, kind))
        if kind == "ai_image":
            ai += 1
            if not c.get("ai_prompt"):
                errors.append("%s: ai_image without 'ai_prompt'" % sid)
        if c.get("mood") and c["mood"] not in MOODS:
            notes.append("%s: unknown mood '%s' (use %s)" % (sid, c["mood"], ", ".join(MOODS)))
        if spoken and i < len(ps):
            if " ".join(c.get("narration", "").split()) != ps[i]:
                errors.append("%s: cue sheet text differs from paragraph %d of narration.txt." % (sid, i + 1))
            s = count_words(ps[i]) / pace * 60
        else:
            try:
                s = float(c.get("seconds") or 0)
            except (TypeError, ValueError):
                s = 0
            if s <= 0:
                errors.append("%s: 'seconds' is required when there is no scripted voice" % sid)
        seconds.append(s)
        if s > card["scene_max_s"] * 1.15:
            notes.append("%s lasts about %.0f s: split it (up to %d s in this format)." % (sid, s, card["scene_max_s"]))
        elif 0 < s < card["scene_min_s"] * .7:
            notes.append("%s lasts about %.1f s: too short to read, merge it." % (sid, s))
    total, target = sum(seconds), p["seconds"]
    facts.append("%d scenes, about %.0f s (target %d s)%s" % (len(cue), total, target, ", %d words at %d words/min (%s)" % (
        sum(map(count_words, ps)), pace, "measured on %d video(s)" % measured if measured else "channel.md") if spoken else ""))
    # duration is a target for scripted videos; edited footage is as long as it deserves to be
    if abs(total - target) > target * (.12 if target >= 180 else .18):
        text = "The video runs %.0f s, target %d s: %s about %.0f s%s." % (total, target, "add" if total < target else "cut",
               abs(total - target), " (%d words)" % (abs(total - target) * pace / 60) if spoken else "")
        (notes if p["origin"] == "footage" else errors).append(text)
    if ai * 100 > card["ai_max_pct"] * len(cue):
        errors.append("%d of %d scenes are ai_image; the limit of this format is %d%%." % (ai, len(cue), card["ai_max_pct"]))
    kinds = [c.get("media_type") for c in cue]
    if p["visual"] == "mixed" and any(len(set(kinds[i:i + 5])) == 1 for i in range(len(kinds) - 4)) and p["origin"] != "footage":
        notes.append("5 scenes in a row use the same media_type: vary the picture.")
    if ps and count_words(ps[0]) > card["opening_max_words"]:
        notes.append("The first scene has %d words; this format opens with up to %d." % (count_words(ps[0]), card["opening_max_words"]))
    starts = {}
    for t in ps:
        key = " ".join(t.lower().split()[:3])
        starts[key] = starts.get(key, 0) + 1
    for k, n in starts.items():
        if n > 2:
            notes.append('%d scenes start with "%s".' % (n, k))
    return facts, errors, notes


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("folder", nargs="?")
    p.add_argument("--title", action="append", default=[])
    p.add_argument("--pace", action="store_true")
    a = p.parse_args()
    for t in a.title:
        n = len(t)
        print("%3d characters  %-9s %s" % (n, "OVER 100" if n > 100 else "long" if n > 65 else "short" if n < 25 else "ok", t))
        print("     on a phone: %s" % (t[:40] + ("…" if n > 40 else "")))
    if a.pace:
        pace, n = real_pace()
        print("%d words/min (%s)" % (pace, "measured on %d video(s)" % n if n else "channel.md"))
    if not a.folder:
        return
    facts, errors, notes = check(Path(a.folder))
    print("\n".join(facts))
    for e in errors:
        print("FIX:", e)
    for e in notes:
        print("Note:", e)
    print("Rejected" if errors else "Passed the automatic check")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
