# -*- coding: utf-8 -*-
"""Creates video projects and says which stage comes next.

  python tools/project.py formats
  python tools/project.py new "solar panels" --format explainer [--aspect 9:16] [--seconds 90]
  python tools/project.py status videos/001-solar-panels
"""
import argparse, re, sys, unicodedata
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import SIZES, TEAM, channel, die, format_names, load_format, load_project, read_text, write_json

VOICE_MODES = ("gemini", "recorded", "original", "none")


def slug(text):
    t = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:40].strip("-") or "video"


def new(a):
    name = a.format or channel()["default_format"]
    card = load_format(name)
    voice = a.voice or (card["voice"] if card["voice"] != "channel" else channel()["voice_mode"])
    if voice not in VOICE_MODES:
        die("voice must be one of: " + ", ".join(VOICE_MODES))
    seconds = a.seconds or card["seconds"]
    if not card["seconds_min"] <= seconds <= card["seconds_max"]:
        print("Note: %s videos usually run %d to %d s." % (name, card["seconds_min"], card["seconds_max"]))
    videos = TEAM / "videos"
    videos.mkdir(exist_ok=True)
    used = [int(p.name[:3]) for p in videos.iterdir() if re.match(r"\d{3}-", p.name)]
    folder = videos / ("%03d-%s" % (max(used, default=0) + 1, slug(a.name)))
    folder.mkdir()
    for d in ("audio", "media", "render", "thumbnails") + (("footage",) if card["origin"] == "footage" else ()):
        (folder / d).mkdir()
    write_json(folder / "project.json", {"format": name, "aspect": a.aspect or card["aspect"],
                                         "seconds": seconds, "voice": voice, "visual": a.visual or card["visual"]})
    print(folder.relative_to(TEAM).as_posix())


def has(folder, *names):
    return all((folder / n).is_file() and (folder / n).stat().st_size for n in names)


def approved(path):
    return path.is_file() and bool(re.search(r"(?mi)^[^\w\n]*verdict[^\w\n]*approved\b(?!\s*\|)", read_text(path)))


def stages(folder):
    """[(stage, agent, done)] in order. Order and optional stages come from the format card."""
    p = load_project(folder)
    chosen = has(folder, "titles.md") and bool(re.search(r"(?mi)^[^\w\n]*chosen[^\w\n(]*\w", read_text(folder / "titles.md")))
    out = [("brief", "strategist", has(folder, "brief.md"))]
    if p["research"] != "none":
        out.append(("research", "researcher", has(folder, "dossier.md")))
    out.append(("title chosen by the owner", "titles", chosen))
    script = ("script.md", "narration.txt", "cue_sheet.json")
    if p["origin"] == "footage":
        out.append(("selection of footage", "scriptwriter", has(folder, "script.md", "cuts.json")))
    else:
        out.append(("script", "scriptwriter", has(folder, *script)))
    out.append(("script review", "reviewer", approved(folder / "review.md")))
    out.append(("voice and timings", "voice", has(folder, "audio/narration.wav", "audio/timings.json", "cue_sheet.json")))
    if p["visual"] in ("media", "mixed") and p["origin"] != "footage":
        out.append(("media", "media", has(folder, "media_manifest.json")))
    if p["visual"] in ("animated", "mixed"):
        out.append(("animation", "animator", has(folder, "scenes.js")))
    if p["thumbnail"] == "yes":
        out.append(("thumbnails", "thumbnails", has(folder, "thumbnails/thumb_A.jpg")))
    out += [("edit and sound", "editor", has(folder, "render/publish.mp4", "qa_report.md")),
            ("final review", "reviewer", approved(folder / "final_review.md")),
            ("publishing pack", "coordinator", has(folder, "publish.md"))]
    return out


def status(a):
    folder, following = Path(a.folder), None
    p = load_project(folder)
    print("%s: %s, %s, %d s, voice %s, visual %s" % (folder.name, p["format"], p["aspect"], p["seconds"], p["voice"], p["visual"]))
    for stage, agent, done in stages(folder):
        print("  [%s] %-28s %s" % ("x" if done else " ", stage, agent))
        if not done and following is None:
            following = "%s (%s)" % (stage, agent)
    print("Next: " + (following or "nothing, the video is ready to publish"))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="cmd", required=True)
    s.add_parser("formats")
    n = s.add_parser("new"); n.add_argument("name"); n.add_argument("--format")
    n.add_argument("--aspect", choices=list(SIZES)); n.add_argument("--seconds", type=int)
    n.add_argument("--voice", choices=VOICE_MODES); n.add_argument("--visual", choices=["animated", "media", "mixed"])
    t = s.add_parser("status"); t.add_argument("folder")
    a = p.parse_args()
    if a.cmd == "formats":
        for name in format_names():
            c = load_format(name)
            print("%-13s %-5s %5d s  %s" % (name, c["aspect"], c["seconds"], c["description"]))
    else:
        (new if a.cmd == "new" else status)(a)


if __name__ == "__main__":
    main()
