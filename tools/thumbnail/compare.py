# -*- coding: utf-8 -*-
"""Shows your thumbnails among the competitors, at phone size.

  python tools/thumbnail/compare.py videos/001-name --title "Chosen title" --rivals URL1 URL2 URL3 ...
The rivals are only to look at: they stay in thumbnails/_rivals and never enter the art.
"""
import argparse, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import die, download
from PIL import Image, ImageDraw, ImageFont, ImageOps


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("folder"); p.add_argument("--title", default=""); p.add_argument("--rivals", nargs="+", required=True)
    a = p.parse_args()
    base = Path(a.folder) / "thumbnails"
    mine = [t for t in (base / ("thumb_%s.jpg" % l) for l in "ABC") if t.is_file()]
    if not mine:
        die("No thumb_A.jpg, thumb_B.jpg or thumb_C.jpg in %s" % base)
    rivals = []
    for r in a.rivals:
        m = re.search(r"(?:v=|youtu\.be/|/shorts/|^)([\w-]{11})(?:$|[?&])", r)
        if not m:
            print("Note: address not recognized:", r)
            continue
        path = base / "_rivals" / (m[1] + ".jpg")
        try:
            if not path.is_file():
                download("https://i.ytimg.com/vi/%s/hqdefault.jpg" % m[1], path, 5)
            rivals.append(path)
        except Exception as e:
            print("Note: could not get %s (%s)" % (m[1], e))
    if len(rivals) < 3:
        die("At least 3 rivals are needed to compare.")
    w, h, col = 336, 189, 4
    alt = 2 * (h + 14) + 40
    out = Image.new("RGB", (col * (w + 12) + 12, alt * len(mine)), "#0f0f0f")
    d, font = ImageDraw.Draw(out), ImageFont.load_default(17)
    for k, t in enumerate(mine):
        order = rivals[:7]
        pos = min((1, 6, 3)[k], len(order))              # changes place, so the eye does not get used to it
        y0 = k * alt
        d.text((12, y0 + 8), "%s: position %d   %s" % (t.stem, pos + 1, a.title[:70]), font=font, fill="white")
        for i, path in enumerate(order[:pos] + [t] + order[pos:]):
            out.paste(ImageOps.fit(Image.open(path).convert("RGB"), (w, h), Image.LANCZOS), (12 + i % col * (w + 12), y0 + 36 + i // col * (h + 14)))
    out.save(base / "comparison.png")
    print("Look at %s" % (base / "comparison.png"))


if __name__ == "__main__":
    main()
