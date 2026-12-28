# -*- coding: utf-8 -*-
"""Renders a 29-second demonstration without any key. Good to test the installation.

  python tools/demo.py [--aspect 9:16]
"""
import argparse, shutil, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import SIZES, TEAM


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--aspect", choices=list(SIZES), default="16:9")
    a = p.parse_args()

    def run(*c):
        r = subprocess.run([sys.executable, str(TEAM / "tools" / c[0]), *map(str, c[1:])], stdout=subprocess.PIPE if c[1] == "new" else None, text=True)
        if r.returncode:
            sys.exit(r.returncode)
        return r.stdout
    folder = TEAM / run("project.py", "new", "demo " + a.aspect.replace(":", "x"), "--voice", "none", "--visual", "animated", "--seconds", 29, "--aspect", a.aspect).strip().splitlines()[-1]
    for f in (TEAM / "examples" / "demo").iterdir():
        shutil.copy(f, folder / f.name)
    run("script/check.py", folder)
    run("voice/narrator.py", folder, "--silent")
    run("animation/animate.py", folder)
    run("sound/mix.py", folder)


if __name__ == "__main__":
    main()
