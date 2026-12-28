# -*- coding: utf-8 -*-
"""Creates a new team from this one: same agents and tools, without the videos, results, media, keys or channel of this team.

  python tools/derive.py ../cooking-team --formats tutorial,list,short
Then open the new folder in Claude Code and run /specialize.
"""
import argparse, shutil, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import TEAM, channel, die, format_names

# only what is listed goes to the new team, so nothing private is copied by accident
COPY = [".claude/agents", ".claude/commands", ".claude/settings.json", "docs", "examples", "formats", "tools", "tests", "channel.example.md",
        "CLAUDE.md", "README.md", "LICENSE", "requirements.txt", "INSTALL.bat", ".gitignore", ".gitattributes", "keys/README.md", "music/licenses.txt"]


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("target"); p.add_argument("--formats", help="which format cards to keep (default: all)")
    a = p.parse_args()
    target = Path(a.target).resolve()
    if target.exists():
        die("%s already exists. Choose another name." % target)
    if target == TEAM or TEAM in target.parents:
        die("The new team must be outside this folder.")
    keep = [f.strip() for f in a.formats.split(",")] if a.formats else format_names()
    unknown = [f for f in keep if f not in format_names()]
    if unknown:
        die("Unknown format: %s. Available: %s" % (", ".join(unknown), ", ".join(format_names())))
    for name in COPY:
        src, dst = TEAM / name, target / name
        if src.is_dir():
            shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.ttf"))
        elif src.is_file():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
        else:
            print("Note: %s not found, skipped" % name)
    for card in (target / "formats").glob("*.md"):
        if not card.stem.startswith("_") and card.stem not in keep:
            card.unlink()
    default = channel()["default_format"]
    if default not in keep:
        ex = target / "channel.example.md"
        ex.write_text(ex.read_text(encoding="utf-8").replace("- default_format: explainer", "- default_format: " + keep[0]), encoding="utf-8")
    print("Ready: %s\nFormats: %s\nNext: open that folder in Claude Code and run /specialize" % (target, ", ".join(keep)))


if __name__ == "__main__":
    main()
