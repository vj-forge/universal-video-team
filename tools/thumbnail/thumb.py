# -*- coding: utf-8 -*-
"""Final art of a thumbnail (1280x720): picture + short text + optional arrow.

  python tools/thumbnail/thumb.py base/A.png thumb_A.jpg --text "SAVE|$1,200" --pos left --highlight "$1,200" --arrow 420,250,640,330
Also writes <name>_mini.png: the size of a phone, in color and in gray.
"""
import argparse, math, os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import display_font, theme
from PIL import Image, ImageDraw, ImageEnhance, ImageFont, ImageOps
W, H = 1280, 720


def save(im, out):
    """Under 2 MB, plus the phone-sized preview."""
    q = 95
    while True:
        im.save(out, "JPEG", quality=q)
        if os.path.getsize(out) < 2_000_000 or q < 60:
            break
        q -= 5
    mini, m = Image.new("RGB", (400, 130), "#0f0f0f"), im.resize((168, 94), Image.LANCZOS)
    mini.paste(m, (16, 18))
    mini.paste(m.convert("L").convert("RGB"), (212, 18))
    mini.save(os.path.splitext(out)[0] + "_mini.png")
    print("ok", out, os.path.getsize(out) // 1024, "KB")


def shade(im, pos):
    """Darkens the side where the text goes."""
    mask = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(mask)
    if pos in ("top", "bottom"):
        for i in range(330):
            y = i if pos == "top" else H - 1 - i
            d.line([(0, y), (W, y)], fill=int(170 * (1 - i / 330)))
    else:
        for i in range(700):
            x = W - 1 - i if pos == "right" else i
            d.line([(x, 0), (x, H)], fill=int(170 * (1 - i / 700)))
    return Image.composite(Image.new("RGB", (W, H)), im, mask)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("picture"); p.add_argument("out")
    p.add_argument("--text", default="", help="use | to break the line")
    p.add_argument("--pos", default="top", choices=["top", "bottom", "left", "right", "bottom-left"])
    p.add_argument("--highlight", default="", help="words that get the accent color")
    p.add_argument("--color", default="", help="default: color_accent of channel.md")
    p.add_argument("--arrow", default="", help="x1,y1,x2,y2 (the head is at x2,y2)")
    a = p.parse_args()
    im = ImageOps.fit(Image.open(a.picture).convert("RGB"), (W, H), Image.LANCZOS)
    im = ImageEnhance.Contrast(ImageEnhance.Color(im).enhance(1.12)).enhance(1.08)
    lines = [l.strip() for l in a.text.upper().split("|") if l.strip()]
    if lines:
        im = shade(im, a.pos)
        d, wide = ImageDraw.Draw(im), a.pos in ("top", "bottom")
        (mw, mh), t = ((W - 100, 230) if wide else (520, 480)), 220
        while True:
            font, lh = ImageFont.truetype(str(display_font()), t), int(t * 1.22)
            if t <= 60 or (max(d.textlength(l, font=font) for l in lines) <= mw and lh * len(lines) <= mh):
                break
            t -= 4
        total = lh * len(lines)
        y = {"top": 14, "bottom": H - total - 30, "bottom-left": H - total - 40}.get(a.pos, (H - total) // 2)
        marked, accent = [w.strip("?!.,") for w in a.highlight.upper().split()], a.color or theme()["accent"]
        for l in lines:
            wl = d.textlength(l, font=font)
            x = (W - wl) / 2 if wide else W - 50 - wl if a.pos == "right" else 50
            for w in l.split(" "):
                d.text((x, y), w, font=font, fill=accent if w.strip("?!.,") in marked else "white", stroke_width=max(4, t // 22), stroke_fill="black")
                x += d.textlength(w + " ", font=font)
            y += lh
    if a.arrow:
        d = ImageDraw.Draw(im)
        x1, y1, x2, y2 = map(float, a.arrow.split(","))
        g = math.atan2(y2 - y1, x2 - x1)
        head = lambda r, k: [(x2 + k * math.cos(g), y2 + k * math.sin(g))] + [(x2 - r * math.cos(g + s), y2 - r * math.sin(g + s)) for s in (-.5, .5)]
        base = (x2 - 45 * math.cos(g), y2 - 45 * math.sin(g))
        for color, width, r, k in (("black", 30, 84, 13), ("white", 18, 70, 0)):
            d.line([(x1, y1), base], fill=color, width=width)
            d.polygon(head(r, k), fill=color)
    save(im, a.out)


if __name__ == "__main__":
    main()
