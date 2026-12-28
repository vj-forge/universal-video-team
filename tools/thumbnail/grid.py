# -*- coding: utf-8 -*-
"""Catalog thumbnail: white background, objects in a grid, a name under each one. Good for lists and comparisons.

  python tools/thumbnail/grid.py thumb_B.jpg --items "a.png=Solar|b.png=Wind|c.png=Hydro" --columns 3 --rows 1
  python tools/thumbnail/grid.py thumb_B.jpg --sheet grid.png --names "Solar|Wind|..."      one picture with a 5x2 grid
Leave the shortest name for last: the length of the video covers that corner.
"""
import argparse, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]
from common import die, display_font
from thumb import H, W, save
from PIL import Image, ImageChops, ImageDraw, ImageFont


def on_white(im):
    im = im.convert("RGBA")
    b = Image.new("RGBA", im.size, "white")
    b.alpha_composite(im)
    return b.convert("RGB")


def trim(im):
    """Cuts the almost white margin, so that all the objects get the same size."""
    dif = ImageChops.difference(im, Image.new("RGB", im.size, "white")).convert("L").point(lambda v: 255 if v > 22 else 0)
    b = dif.getbbox()
    return im.crop(b) if b else im


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("out"); p.add_argument("--items", default=""); p.add_argument("--sheet"); p.add_argument("--names", default="")
    p.add_argument("--columns", type=int, default=5); p.add_argument("--rows", type=int, default=2)
    a = p.parse_args()
    if a.sheet:
        s, names = on_white(Image.open(a.sheet)), [n.strip() for n in a.names.split("|") if n.strip()]
        cw, ch = s.width / a.columns, s.height / a.rows
        ims = [s.crop((round(c * cw), round(r * ch), round((c + 1) * cw), round((r + 1) * ch))) for r in range(a.rows) for c in range(a.columns)][:len(names)]
    else:
        pairs = [x.rsplit("=", 1) for x in a.items.split("|") if "=" in x]
        ims, names = [on_white(Image.open(x[0].strip())) for x in pairs], [x[1].strip() for x in pairs]
    if not ims or len(ims) != len(names) or len(ims) > a.columns * a.rows:
        die("Give one name for each object, and enough columns and rows.")
    out = Image.new("RGB", (W, H), "white")
    d, cw, ch, label, t = ImageDraw.Draw(out), W / a.columns, H / a.rows, 62, 46
    font = lambda s: ImageFont.truetype(str(display_font()), s)
    while t > 24 and max(d.textlength(n, font=font(t)) for n in names) > cw - 22:
        t -= 2
    for i, (im, n) in enumerate(zip(ims, names)):
        x, y = i % a.columns * cw, i // a.columns * ch
        im = trim(im)
        e = min((cw - 26) / im.width, (ch - label - 26) / im.height)
        im = im.resize((max(1, round(im.width * e)), max(1, round(im.height * e))), Image.LANCZOS)
        out.paste(im, (round(x + (cw - im.width) / 2), round(y + 12 + (ch - label - 26 - im.height) / 2)))
        d.text((x + cw / 2, y + ch - label / 2 - 8), n, font=font(t), fill="black", anchor="mm")
    save(out, a.out)


if __name__ == "__main__":
    main()
