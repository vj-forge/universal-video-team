# -*- coding: utf-8 -*-
"""Assembles a video made of pictures and clips (visual: media). The voice rules: each scene starts where timings.json says.

  python tools/edit/assemble.py videos/001-name --check      only says if everything is in place
  python tools/edit/assemble.py videos/001-name --draft      fast and small, missing media becomes a gray frame
  python tools/edit/assemble.py videos/001-name              render/final.mp4

Adjustments go in media_manifest.json, field "adjust": start_s, zoom (0 to 0.3), focus (left, right, top, bottom),
contrast, saturation, brightness. on_screen_text of the cue sheet is written on the picture.
"""
import argparse, difflib, hashlib, json, os, re, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import FPS, IMAGE_EXT, VIDEO_EXT, die, load_project, media_info, open_ffmpeg, paragraphs, read_json, read_text, run_ffmpeg, theme, write_json

try:
    import cv2
    import numpy as np
    cv2.setNumThreads(1)
except ImportError:
    die("OpenCV is missing. Run: pip install -r requirements.txt")

FADE = 12                     # frames (0.4 s), when the beat changes
VERSION = 1


def number(d, k, default, lo, hi):
    try:
        return min(hi, max(lo, float(d.get(k, default))))
    except (TypeError, ValueError):
        return default


def plan(folder, allow_missing=False):
    """Returns (shots, scenes, problems). Start and end in frames."""
    p = load_project(folder)
    cue, times = read_json(folder / "cue_sheet.json"), read_json(folder / "audio" / "timings.json")
    manifest = read_json(folder / "media_manifest.json", [])
    problems = [t for ok, t in ((cue, "cue_sheet.json is missing"), (times, "audio/timings.json is missing"),
                                ((folder / "audio" / "narration.wav").is_file(), "audio/narration.wav is missing")) if not ok]
    if problems:
        return [], [], problems
    ids, t = [c["scene"] for c in cue], {x["scene"]: x for x in times}
    if [x["scene"] for x in times] != ids:
        return [], [], ["timings.json and cue_sheet.json have different scenes: generate the voice again"]
    starts = [0] + [round(t[c]["start_s"] * FPS) for c in ids[1:]]
    # half a second of air at the end, except when the sound is the original one or there is none
    tail = FPS // 2 if p["voice"] in ("gemini", "recorded") else 0
    end = max(round(media_info(folder / "audio" / "narration.wav")["dur"] * FPS), round(t[ids[-1]]["end_s"] * FPS)) + tail
    ends = starts[1:] + [end]
    shots, scenes, seen, direction = [], [], {}, 0
    for i, c in enumerate(cue):
        mine = [m for m in manifest if m["scene"] == c["scene"]]
        found = [m for m in mine if (folder / m["file"]).is_file() and Path(m["file"]).suffix.lower() in VIDEO_EXT | IMAGE_EXT]
        problems += ["%s: %s not found" % (c["scene"], m["file"]) for m in mine if m not in found]
        n = ends[i] - starts[i]
        scenes.append({**c, "start": starts[i], "end": ends[i], "confidence": t[c["scene"]].get("confidence", "")})
        if n <= 0:
            problems.append("%s: zero length in timings.json" % c["scene"])
            continue
        if not found:
            if c.get("media_type") != "animation":
                problems.append("%s: no media" % c["scene"])
            if not allow_missing:
                continue
            found = [{"file": None}]
        found = found[:max(1, n // (FPS * 3 // 2))]               # no shot shorter than 1.5 s
        for k, m in enumerate(found):
            a, b = starts[i] + n * k // len(found), starts[i] + n * (k + 1) // len(found)
            if m["file"]:
                if seen.get(m["file"], c["scene"]) != c["scene"]:
                    problems.append("%s: repeats the media of %s (%s)" % (c["scene"], seen[m["file"]], m["file"]))
                seen[m["file"]] = c["scene"]
            direction += 1
            turn = i > 0 and k == 0 and c.get("beat") != cue[i - 1].get("beat") and p["origin"] != "footage"
            shots.append({"scene": c["scene"], "file": m["file"], "start": a, "end": b, "adjust": m.get("adjust") or {},
                          "direction": direction % 4, "fade": FADE if turn and b - a > 2 * FADE else 0})
    return shots, scenes, problems


# ---------------------------------------------------------------- picture
def frames(folder, s, total, W, H, first=0):
    """Generates the frames [first, total) of a shot, in BGR."""
    adj = s["adjust"]
    if not s["file"]:
        q = np.full((H, W, 3), 40, np.uint8)
        cv2.putText(q, s["scene"] + ": no media", (W // 10, H // 2), cv2.FONT_HERSHEY_SIMPLEX, W / 640, (255, 255, 255), 2)
        for _ in range(first, total):
            yield q
        return
    path = folder / s["file"]
    color = "eq=contrast=%.3f:saturation=%.3f:brightness=%.3f,format=bgr24" % (
        number(adj, "contrast", 1, .5, 2), number(adj, "saturation", 1, 0, 2.5), number(adj, "brightness", 0, -.5, .5))
    fx, fy = {"left": (0, .5), "right": (1, .5), "top": (.5, 0), "bottom": (.5, 1)}.get(adj.get("focus"), (.5, .5))
    cover = lambda w, h: "scale=%d:%d:force_original_aspect_ratio=increase:flags=lanczos,crop=%d:%d:(iw-ow)*%g:(ih-oh)*%g,format=yuv444p" % (w, h, w, h, fx, fy)
    if path.suffix.lower() in VIDEO_EXT:
        d = media_info(path)["dur"]
        t0 = number(adj, "start_s", 0, 0, max(0, d - .5))
        need = total / FPS
        slow = 1.0 if s["file"].startswith("media/cut_") else min(1.25, max(1.0, need / max(.1, d - t0)))   # light slow motion, then hold; never on synced footage
        p = open_ffmpeg(["-v", "error", "-ss", "%.3f" % t0, "-t", "%.3f" % (need / slow + .5), "-i", path, "-an",
                         "-vf", "setpts=(PTS-STARTPTS)*%.4f,fps=%d,%s,%s" % (slow, FPS, cover(W, H), color), "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE)
        last = None
        try:
            for k in range(total):
                b = p.stdout.read(W * H * 3)
                if len(b) == W * H * 3:
                    last = np.frombuffer(b, np.uint8).reshape(H, W, 3)
                elif last is None:
                    raise RuntimeError("%s: could not read %s" % (s["scene"], s["file"]))
                if k >= first:
                    yield last
        finally:
            p.stdout.close()
            p.wait()
        return
    # still picture: slow move with subpixel precision (ffmpeg's zoompan shakes)
    z = number(adj, "zoom", .06, 0, .3)
    fw, fh = round(W * (1 + z)) // 2 * 2, round(H * (1 + z)) // 2 * 2
    b = open_ffmpeg(["-v", "error", "-i", path, "-frames:v", 1, "-vf", cover(fw, fh) + "," + color, "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
                    stdout=subprocess.PIPE).communicate()[0]
    if len(b) != fw * fh * 3:
        raise RuntimeError("%s: could not read %s" % (s["scene"], s["file"]))
    img = np.frombuffer(b, np.uint8).reshape(fh, fw, 3)
    for k in range(first, total):
        t = k / max(1, total - 1)
        if s["direction"] in (0, 1):                             # zoom in or out
            crop, px, py = z / (1 + z) * (t if s["direction"] == 0 else 1 - t), fx, fy
        else:                                                    # slide to one side or the other
            crop, px, py = z / (1 + z), t if s["direction"] == 2 else 1 - t, .5
        e = W / (fw * (1 - crop))
        yield cv2.warpAffine(img, np.float64([[e, 0, -e * fw * crop * px], [0, e, -e * fh * crop * py]]), (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def render_shot(folder, shots, k, W, H, cache, draft):
    s = shots[k]
    n = s["end"] - s["start"]
    # the next fade uses the continuation of this shot: its movement already counts with that
    length = lambda i: shots[i]["end"] - shots[i]["start"] + (shots[i + 1]["fade"] if i + 1 < len(shots) else 0)
    mark = [VERSION, W, H, n, FPS, draft]
    for i in [k] + ([k - 1] if s["fade"] else []):
        st = (folder / shots[i]["file"]).stat() if shots[i]["file"] else None
        mark += [shots[i], st.st_size if st else 0, st.st_mtime_ns if st else 0, length(i)]
    out = cache / (hashlib.sha256(json.dumps(mark, sort_keys=True).encode()).hexdigest()[:20] + ".mp4")
    if out.is_file():
        return out
    tmp = out.with_suffix(".tmp.mp4")
    enc = open_ffmpeg(["-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", "%dx%d" % (W, H), "-r", FPS, "-i", "-",
                       "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-c:v", "libx264",
                       "-preset", "ultrafast" if draft else "veryfast", "-crf", 26 if draft else 15,
                       "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-video_track_timescale", 15360, tmp], stdin=subprocess.PIPE)
    before = frames(folder, shots[k - 1], length(k - 1), W, H, length(k - 1) - s["fade"]) if s["fade"] else iter(())
    done = 0
    try:
        for i, q in enumerate(frames(folder, s, length(k), W, H)):
            if i >= n:
                break
            if i < s["fade"]:
                f = (i + 1) / (s["fade"] + 1)
                q = cv2.addWeighted(next(before), 1 - f, q, f, 0)
            enc.stdin.write(q.tobytes())
            done += 1
    except OSError:
        pass                                                     # ffmpeg died; the test below reports it
    finally:
        try:
            enc.stdin.close()
        except OSError:
            pass
        enc.wait()
    if enc.returncode or done != n:
        raise RuntimeError("%s (%s): could not write the shot; is the disk full?" % (s["scene"], s["file"]))
    os.replace(tmp, out)
    return out


# ---------------------------------------------------------------- subtitles
def pieces(text, limit=42):
    """Short and balanced subtitles: breaks at punctuation first, then in the middle."""
    def cut(t):
        ws = t.split()
        if len(t) <= limit or len(ws) < 2:
            return [t]

        def cost(i):
            a, b = " ".join(ws[:i]), " ".join(ws[i:])
            c = abs(len(a) - len(b))
            if re.search(r"[,;:]$", ws[i - 1]):
                c -= 24
            if len(ws[i - 1]) <= 3 or re.search(r"\d$", ws[i - 1]):     # do not end on a loose article or number
                c += 14
            return c + (30 if min(len(a), len(b)) < 10 else 0)
        i = min(range(1, len(ws)), key=cost)
        return cut(" ".join(ws[:i])) + cut(" ".join(ws[i:]))
    return [p for f in re.split(r"(?<=[.!?…])\s+", text.strip()) if f for p in cut(f)]


def spoken_texts(folder, scenes):
    """What the voice read in each scene (numbers written out), from narration_tts.txt."""
    path = folder / "narration_tts.txt"
    if not path.is_file():
        return None
    ps = paragraphs(read_text(path))
    return ps if len(ps) == len(scenes) else None


def as_spoken(ps, said):
    """For each piece of subtitle, what the voice said: 'In 1986' becomes 'In nineteen eighty-six'."""
    clean = lambda ws: [re.sub(r"\W", "", w).lower() for w in ws]
    written, spoken = " ".join(ps).split(), said.split()
    ops = difflib.SequenceMatcher(None, clean(written), clean(spoken), autojunk=False).get_opcodes()
    if sum(i2 - i1 for op, i1, i2, _, _ in ops if op == "equal") < len(written) / 2:
        return ps

    def where(i):
        for _, i1, i2, j1, j2 in ops:
            if i1 <= i < i2:
                return j1 + round((i - i1) * (j2 - j1) / (i2 - i1))
        return len(spoken)
    out, i = [], 0
    for p in ps:
        n = i + len(p.split())
        out.append(" ".join(spoken[where(i) if i else 0:where(n)]) or p)
        i = n
    return out


def clock(t, sep, digits):
    u = 10 ** digits
    s, r = divmod(max(0, round(t * u)), u)
    return "%0*d:%02d:%02d%s%0*d" % (1 if digits == 2 else 2, s // 3600, s // 60 % 60, s % 60, sep, digits, r)


def write_srt(render, name, subs):
    """Never erases a subtitle corrected by hand: subtitles.json keeps the mark of the last automatic one."""
    path, marks = render / (name + ".srt"), render / "subtitles.json"
    new = "".join("%d\n%s --> %s\n%s\n\n" % (i, clock(a, ",", 3), clock(b, ",", 3), p) for i, (a, b, p) in enumerate(subs, 1))
    if not new:
        return
    mark, m = (lambda t: hashlib.sha256(t.encode()).hexdigest()), read_json(marks, {})
    if path.is_file():
        old = read_text(path)
        if old != new and m.get(name) != mark(old):
            os.replace(path, render / (name + "_by_hand.srt"))
            print("Note: %s.srt had been edited by hand. It is now %s_by_hand.srt; the new automatic one took its place." % (name, name))
    path.write_text(new, encoding="utf-8")
    m[name] = mark(new)
    write_json(marks, m)


def write_screen_text(scenes, path, W, H):
    """on_screen_text of each scene, as an .ass file. Returns False if there is none."""
    size, clean = round(min(W, H) * .085), lambda t: t.replace("\\", "/").replace("{", "(").replace("}", ")").replace("\n", " ")
    L = ["[Script Info]", "ScriptType: v4.00+", "PlayResX: %d" % W, "PlayResY: %d" % H, "WrapStyle: 0", "ScaledBorderAndShadow: yes", "", "[V4+ Styles]",
         "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
         "Style: Text,%s,%d,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,-1,0,0,0,100,100,1,0,1,%d,2,8,%d,%d,%d,1" % (
             theme()["font"] or "Arial", size, max(3, size // 18), W // 12, W // 12, H // 9), "",
         "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
    base = len(L)
    for c in scenes:
        if c.get("on_screen_text"):
            a, b = c["start"] / FPS + .2, min(c["end"] / FPS - .1, c["start"] / FPS + 5)
            if b > a:
                L.append("Dialogue: 0,%s,%s,Text,,0,0,0,,{\\fad(200,200)}%s" % (clock(a, ".", 2), clock(b, ".", 2), clean(c["on_screen_text"])))
    path.write_text("\n".join(L) + "\n", encoding="utf-8-sig")
    return len(L) > base


# ---------------------------------------------------------------- inspection
REVIEW = "## Visual review by the Editor"


def inspect(folder, video, scenes, problems, W, H):
    i, total = media_info(video), scenes[-1]["end"]
    _, log = run_ffmpeg(["-i", video, "-vf", "blackdetect=d=0.5:pix_th=0.06,freezedetect=n=0.0005:d=2.5", "-af", "silencedetect=n=-45dB:d=1.5", "-f", "null", "-"])
    n = re.findall(r"frame=\s*(\d+)", log)
    n = int(n[-1]) if n else 0
    where = lambda t: next((c["scene"] for c in scenes if c["start"] / FPS <= float(t) < c["end"] / FPS), "end")
    spots = lambda pattern: ", ".join("%s s (%s)" % (a, where(a)) for a in re.findall(pattern, log)) or "none"
    sheet = video.with_name(video.stem + "_frames.jpg")
    run_ffmpeg(["-y", "-i", video, "-vf", "fps=1/%.3f:start_time=0,scale=%d:-2,tile=6x4" % (max(.2, total / FPS / 24), 384 if W >= H else 216), "-frames:v", 1, sheet])
    ok = [abs(i["dur"] - total / FPS) < .1, abs(n - total) <= 1, (i["w"], i["h"]) == (W, H)]
    say = lambda good, text: text + (" ok" if good else " **FIX**")
    silent = load_project(folder)["voice"] == "none"
    L = ["# QA: %s" % folder.resolve().name, "", "## Automatic check", "",
         say(ok[0], "- Length: %.2f s (expected %.2f s)" % (i["dur"], total / FPS)),
         say(ok[1], "- Frames: %d of %d" % (n, total)),
         say(ok[2], "- Size: %dx%d, %g fps, %.0f MB" % (i["w"], i["h"], i["fps"], video.stat().st_size / 1e6)),
         "- Black screen: " + spots(r"black_start:\s*([\d.]+)"),
         "- Silence over 1.5 s: " + ("video without voice" if silent else spots(r"silence_start:\s*([\d.]+)")),
         "- Frozen picture over 2.5 s: " + spots(r"freeze_start:\s*([\d.]+)"),
         "- Scenes with low-confidence times: " + (", ".join(c["scene"] for c in scenes if c["confidence"] == "low") or "none"),
         "- Problems in the input: " + ("; ".join(problems) or "none"), "", "## Media with medium or high risk (the owner decides)", ""]
    L += ["- %s: %s, %s %s" % (m["file"], m["risk"], m.get("license", ""), m.get("url", "")) for m in read_json(folder / "media_manifest.json", []) if m.get("risk", "low") != "low"] or ["None."]
    qa, kept = folder / "qa_report.md", ""
    if qa.is_file():
        kept = re.sub(r"(?m)^> Written before the export of .*\n?", "", read_text(qa).partition(REVIEW)[2]).strip()
        if kept.startswith("(fill in"):
            kept = ""
    if kept:
        kept = "> Written before the export of %s. Check again what changed and delete this line.\n\n%s" % (time.strftime("%Y-%m-%d %H:%M"), kept)
    qa.write_text("\n".join(L + ["", REVIEW, "", kept or "(fill in after looking at %s)" % sheet.name, ""]), encoding="utf-8")
    print("\n".join(L[4:12]))
    return all(ok)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("folder"); p.add_argument("--draft", action="store_true"); p.add_argument("--check", action="store_true")
    p.add_argument("--processes", type=int, default=max(1, min(4, (os.cpu_count() or 2) // 2)))
    a = p.parse_args()
    folder = Path(a.folder).resolve()
    if load_project(folder)["visual"] != "media":
        die("This video has scenes.js (visual: %s). Use tools/animation/animate.py." % load_project(folder)["visual"])
    shots, scenes, problems = plan(folder, a.draft)
    serious = [x for x in problems if "repeats the media" not in x]
    for x in problems:
        print("Note:", x)
    if a.check:
        print("Ready to assemble." if not serious else "%d pending item(s)." % len(serious))
        sys.exit(1 if serious else 0)
    if not shots or (serious and not a.draft):
        die("Solve the items above first. To see how it looks now, use --draft.")
    W, H = load_project(folder)["size"]
    if a.draft:
        W, H = W // 3 // 2 * 2, H // 3 // 2 * 2
    render = folder / "render"
    cache = render / ("shots_draft" if a.draft else "shots")
    cache.mkdir(parents=True, exist_ok=True)
    print("Assembling %d shots in %dx%d" % (len(shots), W, H), flush=True)
    done = []
    with ThreadPoolExecutor(a.processes) as ex:
        try:
            for path in ex.map(lambda k: render_shot(folder, shots, k, W, H, cache, a.draft), range(len(shots))):
                done.append(path)
                if len(done) % 10 == 0:
                    print("  %d of %d" % (len(done), len(shots)), flush=True)
        except RuntimeError as e:
            ex.shutdown(cancel_futures=True)
            die("Shot failed: " + str(e))
    for old in cache.glob("*.mp4"):
        if old not in done:
            old.unlink()
    name, dur = "draft" if a.draft else "final", scenes[-1]["end"] / FPS
    (render / "list.txt").write_text("".join("file '%s/%s'\n" % (cache.name, f.name) for f in done), encoding="utf-8")
    text = write_screen_text(scenes, render / "screen_text.ass", W, H)
    # runs inside render/ because the subtitle filter does not accept "C:" in the path
    code, log = run_ffmpeg(["-y", "-f", "concat", "-safe", 0, "-i", "list.txt", "-i", folder / "audio" / "narration.wav",
                            "-vf", ("ass=screen_text.ass," if text else "") + "format=yuv420p", "-af", "aresample=48000,aformat=channel_layouts=stereo,apad",
                            "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "ultrafast" if a.draft else "veryfast", "-crf", 28 if a.draft else 18,
                            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-r", FPS, "-c:a", "aac", "-b:a", "192k",
                            "-t", "%.3f" % dur, "-movflags", "+faststart", name + ".tmp.mp4"], cwd=render)
    if code:
        die("Could not join the shots: " + "\n".join(log.strip().splitlines()[-4:]))
    os.replace(render / (name + ".tmp.mp4"), render / (name + ".mp4"))
    ok = True
    if not a.draft:
        import animate as A                                      # word timing lives there
        write_srt(render, name, A.subtitles(folder, A.times(folder)))
        ok = inspect(folder, render / "final.mp4", scenes, problems, W, H)
    print("Ready: %s" % (render / (name + ".mp4")))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    sys.modules["assemble"] = sys.modules["__main__"]            # animate.py imports this same module
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "animation"))
    main()
