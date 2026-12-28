# -*- coding: utf-8 -*-
"""Sheets of frames for the review: the beginning every 2 s (every 1 s in short videos), the rest every 5 s.

  python tools/edit/frames.py videos/001-name            the finished video -> render/review/
  python tools/edit/frames.py path/to/any_video.mp4      raw footage -> <video>_frames/
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import die
import cv2
import numpy as np


def main():
    if len(sys.argv) != 2 or sys.argv[1].startswith("-"):
        print(__doc__)
        return
    target = Path(sys.argv[1]).resolve()
    if target.is_dir():
        video = next((v for v in (target / "render" / n for n in ("publish.mp4", "captioned.mp4", "final.mp4")) if v.is_file()), None)
        out = target / "render" / "review"
    else:
        video, out = target if target.is_file() else None, target.with_name(target.stem + "_frames")
    if not video:
        die("Video not found.")
    cap = cv2.VideoCapture(str(video))
    dur = cap.get(cv2.CAP_PROP_FRAME_COUNT) / (cap.get(cv2.CAP_PROP_FPS) or 30)
    if dur <= 0:
        die("Could not read %s" % video.name)
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("sheet_*.jpg"):
        old.unlink()
    step = 1 if dur <= 90 else 2
    seconds = list(range(0, int(min(30 if dur > 90 else dur, dur)) + 1, step)) + (list(range(35, int(dur), 5)) if dur > 90 else [])
    tiles = []
    for s in seconds:
        cap.set(cv2.CAP_PROP_POS_MSEC, s * 1000)
        ok, q = cap.read()
        if not ok:
            continue
        w = 480 if q.shape[1] >= q.shape[0] else 270
        q = cv2.resize(q, (w, round(w * q.shape[0] / q.shape[1])), interpolation=cv2.INTER_AREA)
        label = "%d:%02d" % (s // 60, s % 60)
        cv2.putText(q, label, (8, 22), 0, .6, (0, 0, 0), 4, cv2.LINE_AA)
        cv2.putText(q, label, (8, 22), 0, .6, (255, 255, 255), 1, cv2.LINE_AA)
        tiles.append(q)
    cols = 4 if tiles and tiles[0].shape[1] >= tiles[0].shape[0] else 7
    per = cols * (5 if cols == 4 else 3)
    for n in range(0, len(tiles), per):
        g = tiles[n:n + per]
        g += [np.zeros_like(g[0])] * (-len(g) % cols)
        path = out / ("sheet_%02d.jpg" % (n // per + 1))
        path.write_bytes(cv2.imencode(".jpg", np.vstack([np.hstack(g[i:i + cols]) for i in range(0, len(g), cols)]))[1].tobytes())
        print(path)


if __name__ == "__main__":
    main()
