# -*- coding: utf-8 -*-
"""Renders a demonstration without any key. Good to test the installation.

  python tools/demo.py [--example why_ice_floats] [--aspect 9:16]
"""
import argparse, json, shutil, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import SIZES, TEAM


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--example", choices=sorted(f.name for f in (TEAM / "examples").iterdir() if f.is_dir()), default="why_ice_floats")
    p.add_argument("--aspect", choices=list(SIZES), default="16:9")
    a = p.parse_args()
    source = TEAM / "examples" / a.example
    seconds = round(sum(s["seconds"] for s in json.loads((source / "cue_sheet.json").read_text(encoding="utf-8"))))

    def run(*c):
        r = subprocess.run([sys.executable, str(TEAM / "tools" / c[0]), *map(str, c[1:])], stdout=subprocess.PIPE if c[1] == "new" else None, text=True)
        if r.returncode:
            sys.exit(r.returncode)
        return r.stdout
    folder = TEAM / run("project.py", "new", a.example.replace("_", " ") + " " + a.aspect.replace(":", "x"), "--voice", "none", "--visual", "animated", "--seconds", seconds, "--aspect", a.aspect).strip().splitlines()[-1]
    for f in source.iterdir():
        shutil.copy(f, folder / f.name)
    run("script/check.py", folder)
    run("voice/narrator.py", folder, "--silent")
    run("animation/animate.py", folder)
    run("sound/mix.py", folder)


if __name__ == "__main__":
    main()
