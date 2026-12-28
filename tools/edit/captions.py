# -*- coding: utf-8 -*-
"""Burns word-by-word captions into render/final.mp4 -> render/captioned.mp4. The sound step uses the captioned one.

  python tools/edit/captions.py videos/001-name
  python tools/edit/captions.py videos/001-name --height 0.2     distance from the bottom (0 to 0.8 of the frame)
"""
import argparse, os, re, shutil, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE), str(HERE.parent / "animation")]
import animate as A
import assemble as M
from common import die, display_font, load_project, run_ffmpeg, theme


def groups(words, end):
    """Blocks of up to 3 words and 16 letters; breaks at punctuation."""
    out, g = [], []
    for w, t in words:
        if g and (len(g) == 3 or len(" ".join(x[0] for x in g) + " " + w) > 16):
            out.append(g)
            g = []
        g.append((w, t))
        if re.search(r"[.!?…:;,]$", w):
            out.append(g)
            g = []
    if g:
        out.append(g)
    return [(g, out[k + 1][0][1] if k + 1 < len(out) else end) for k, g in enumerate(out)]


def write(tp, path, W, H, height, font):
    clean = lambda w: re.sub(r"[.,;:…{}\\]", "", w).upper()
    c = theme()["accent"]
    accent = "&H%s%s%s&" % (c[5:7], c[3:5], c[1:3])               # .ass colors are blue, green, red
    size = round(min(W, H) * .096)
    L = ["[Script Info]", "ScriptType: v4.00+", "PlayResX: %d" % W, "PlayResY: %d" % H, "WrapStyle: 2", "ScaledBorderAndShadow: yes", "", "[V4+ Styles]",
         "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
         "Style: Word,%s,%d,&H00FFFFFF,&H00FFFFFF,&H00101010,&H90000000,0,0,0,0,100,100,2,0,1,%d,3,2,%d,%d,%d,1" % (font, size, max(4, size // 12), W // 10, W // 10, round(H * height)),
         "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
    n = 0
    for s in tp["scenes"]:
        for g, end in groups(s["words"], s["end"]):
            for i, (w, t) in enumerate(g):
                b = g[i + 1][1] if i + 1 < len(g) else min(end, t + 1.5)
                if b - t < .02:
                    continue
                txt = " ".join(("{\\c%s}%s{\\c&HFFFFFF&}" % (accent, clean(x[0]))) if j == i else clean(x[0]) for j, x in enumerate(g))
                pop = "{\\fscx88\\fscy88\\t(0,90,\\fscx100\\fscy100)}" if i == 0 else ""
                L.append("Dialogue: 0,%s,%s,Word,,0,0,0,,%s%s" % (M.clock(t, ".", 2), M.clock(b, ".", 2), pop, txt))
                n += 1
    path.write_text("\n".join(L) + "\n", encoding="utf-8-sig")
    return n


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("folder"); p.add_argument("--height", type=float)
    a = p.parse_args()
    folder = Path(a.folder).resolve()
    render, (W, H) = folder / "render", load_project(folder)["size"]
    if not (render / "final.mp4").is_file():
        die("render/final.mp4 not found. Render the video first.")
    height = a.height if a.height is not None else (.29 if H > W else .08)     # vertical: above the app buttons
    if not 0 <= height <= .8:
        die("--height goes from 0 to 0.8")
    font = display_font()
    shutil.copy(font, render / font.name)
    if not write(A.times(folder), render / "captions.ass", W, H, height, "Anton" if font.stem == "Anton" else font.stem):
        die("This video has no narration to caption.")
    code, log = run_ffmpeg(["-y", "-i", "final.mp4", "-vf", "ass=captions.ass:fontsdir=.", "-c:v", "libx264", "-preset", "veryfast", "-crf", 17,
                            "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart", "captioned.tmp.mp4"], cwd=render)
    if code:
        die("Captions failed: " + log[-500:])
    os.replace(render / "captioned.tmp.mp4", render / "captioned.mp4")
    print("Ready: %s" % (render / "captioned.mp4"))


if __name__ == "__main__":
    main()
