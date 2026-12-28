# -*- coding: utf-8 -*-
"""Renders the scenes of videos/NNN-name/scenes.js, in time with the voice. The drawing functions are in engine.js.

  python tools/animation/animate.py videos/001-name --sample 3 12.5 40     one sheet with those seconds
  python tools/animation/animate.py videos/001-name --range 0 30           only a passage, with sound
  python tools/animation/animate.py videos/001-name                        whole video: render/final.mp4

Uses an installed Edge, Chrome or Chromium to draw each frame (or set BROWSER_PATH).
"""
import argparse, json, os, re, shutil, subprocess, sys, tempfile, threading, time, wave
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse
import cv2
import numpy as np
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent / "edit")]
import assemble as M
from common import FPS, die, load_project, media_info, open_ffmpeg, packs, read_json, read_text, run_ffmpeg, theme


# ---------------------------------------------------------------- when each word is said
def silences(wav, minimum=.13):
    """[(start, end)] of the silences. After the end of the file also counts as silence."""
    with wave.open(str(wav)) as w:
        r, c, b = w.getframerate(), w.getnchannels(), w.getsampwidth()
        if b != 2:
            return []
        x = np.frombuffer(w.readframes(w.getnframes()), np.int16).reshape(-1, c).mean(1) / 32768
    n = r // 100
    e = 20 * np.log10(np.sqrt((x[:len(x) // n * n].reshape(-1, n) ** 2).mean(1)) + 1e-6)
    q = np.r_[e < np.percentile(e, 90) - 28, np.ones(100, bool)]
    out, i = [], 0
    while i < len(q):
        if q[i]:
            j = i
            while j < len(q) and q[j:j + 4].any():      # a click of up to 30 ms does not break the pause
                j += 1
            if (j - i) / 100 >= minimum:
                out.append((i / 100, j / 100))
            i = j
        else:
            i += 1
    return out


def by_hand(folder, scenes):
    """audio/words.json, optional: {"c012": [109.87, 110.43, ...]}, the second of each word. Wins over the estimate."""
    m = read_json(folder / "audio" / "words.json", {})
    for c in scenes:
        t = m.get(c["scene"])
        if t is None:
            continue
        n = len(c.get("narration", "").split())
        if len(t) != n:
            die("audio/words.json: %s has %d times and the narration has %d words." % (c["scene"], len(t), n))
        if t != sorted(t) or t[0] < c["start"] / FPS - .5 or t[-1] > c["end"] / FPS:
            die("audio/words.json: the times of %s do not fit the scene. Did the voice change?" % c["scene"])
    return m


def times(folder):
    _, scenes, problems = M.plan(folder, True)
    if not scenes:
        die("; ".join(problems))
    spoken = M.spoken_texts(folder, scenes) or [c.get("narration", "") for c in scenes]
    hand, ps, out = by_hand(folder, scenes), silences(folder / "audio" / "narration.wav"), []
    for c, said in zip(scenes, spoken):
        a, b, ws = c["start"] / FPS, c["end"] / FPS, c.get("narration", "").split()
        if load_silent(folder):
            ws = []
        if c["scene"] in hand:
            t = [[w, x] for w, x in zip(ws, hand[c["scene"]])]
        else:
            t = [[w, round(x, 3)] for w, x in zip(ws, word_times(ws, M.as_spoken(ws, said), a, b, ps))] if ws else []
        out.append({"id": c["scene"], "start": a, "end": b, "beat": c.get("beat"), "words": t})
    return {"scenes": out, "end": out[-1]["end"]}


def load_silent(folder):
    return load_project(folder)["voice"] == "none"


def word_times(ws, said, a, b, ps):
    """Second in which each word starts, in a scene from a to b: length of the text, tied to the real pauses at the punctuation."""
    va = max([y for x, y in ps if x <= a + .05 <= y + .1 and y < b] + [a])                        # where the voice starts
    vb = min([x for x, y in ps if x > va + .1 and (x <= b <= y + .1 or abs(x - b) < .3)] + [b])   # and where it stops
    weight = [len(re.sub(r"\W", "", d)) + 1.5 for d in said]
    mark = [4 if re.search(r"[.!?…]$", w) else 2 if re.search(r"[,;:]$", w) else 0 for w in ws]
    inside = [q for q in ps if q[0] > va + .2 and q[1] < vb - .1]
    k = [i for i in range(len(ws) - 1) if mark[i]]
    pace = max(.05, vb - va - sum(y - x for x, y in inside)) / sum(weight)
    guess = np.cumsum(weight) * pace                                  # seconds of voice only, without the pauses
    voice = lambda t: t - va - sum(min(t, y) - x for x, y in inside if x < t)
    # pairs punctuation with pauses, in order, with the smallest error; a long pause left alone costs a lot
    n, m = len(k), len(inside)
    cost = np.full((n + 1, m + 1), 1e9)
    cost[0, :] = np.cumsum([0] + [(y - x) * 1.5 for x, y in inside])
    back = {}
    for i in range(1, n + 1):
        for j in range(m + 1):
            op = [(cost[i - 1, j] + (1.6 if mark[k[i - 1]] == 4 else .35), 0)]
            if j:
                x, y = inside[j - 1]
                op += [(cost[i, j - 1] + (y - x) * 1.5, 1), (cost[i - 1, j - 1] + abs(guess[k[i - 1]] - voice(x)), 2)]
            cost[i, j], back[i, j] = min(op)
    anchors, i, j = [], n, m
    while i:
        v = back[i, j]
        if v == 2:
            anchors.append((k[i - 1], inside[j - 1]))
            i, j = i - 1, j - 1
        elif v == 1:
            j -= 1
        else:
            i -= 1
    t, first, t0 = [], 0, va
    for last, (x, y) in anchors[::-1] + [(len(ws) - 1, (vb, b))]:
        s, u = sum(weight[first:last + 1]), t0
        for q in range(first, last + 1):
            t.append(float(u))
            u += (x - t0) * weight[q] / s
        first, t0 = last + 1, y
    return t


def subtitles(folder, tp):
    """[start, end, text] of each subtitle, in the time of the words. Disappears when the voice stops."""
    ps, out = silences(folder / "audio" / "narration.wav"), []
    for c in tp["scenes"]:
        i = 0
        for p in M.pieces(" ".join(w for w, _ in c["words"])):
            out.append([c["words"][i][1], tp["end"], p])
            i += len(p.split())
    for l, nxt in zip(out, [x[0] for x in out[1:]] + [tp["end"]]):
        stop = [x for x, y in ps if l[0] < x < nxt + .05 and y >= nxt - .12]
        l[1] = min(stop[-1] + .25, nxt) if stop else nxt
        if nxt - l[1] < .35:
            l[1] = nxt
    return out


# ---------------------------------------------------------------- browser
def browser():
    found = [os.environ.get("BROWSER_PATH", "")]
    for base in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
        found += [os.path.join(os.environ.get(base, ""), r) for r in ("Microsoft/Edge/Application/msedge.exe", "Google/Chrome/Application/chrome.exe")]
    found += ["/Applications/%s.app/Contents/MacOS/%s" % (n, n) for n in ("Google Chrome", "Microsoft Edge", "Chromium")]
    found += [shutil.which(n) or "" for n in ("google-chrome", "chromium", "chromium-browser", "microsoft-edge")]
    return next((f for f in found if f and Path(f).is_file()), None) or die("No Edge, Chrome or Chromium found. Install one or set BROWSER_PATH.")


def kill(process):
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(process.pid)], capture_output=True)
    else:
        process.terminate()
        try:
            process.wait(5)
        except subprocess.TimeoutExpired:
            process.kill()


def draw(folder, jobs, receive):
    """One browser per list of frames; receive(w, n, jpeg) is called in order inside each list."""
    W, H = load_project(folder)["size"]
    static = {"/times.json": ("application/json", json.dumps(times(folder), ensure_ascii=False)),
              "/theme.js": ("text/javascript", "const THEME=%s,W=%d,H=%d;" % (json.dumps(theme()), W, H)),
              "/packs.js": ("text/javascript", "\n".join(read_text(p) for p in packs())),
              "/": ("text/html", read_text(HERE / "page.html")),
              "/engine.js": ("text/javascript", read_text(HERE / "engine.js")),
              "/scenes.js": ("text/javascript", read_text(folder / "scenes.js"))}
    media, clips = (folder / "media").resolve(), folder / "render" / "clips"
    locks, errors, ended, general = {}, [], set(), threading.Lock()

    def inside_media(name):
        path = (media / name).resolve()
        return path if media in path.parents and path.is_file() else None

    def clip_frames(name):
        source = inside_media(name)
        if not source:
            return None, 0
        with general:
            lock = locks.setdefault(name, threading.Lock())
        d = clips / re.sub(r"\W", "_", name)
        with lock:
            stamp = "%d %d %d" % (source.stat().st_mtime_ns, W, H)
            done = read_json(d / "ok.json", {})
            if done.get("stamp") != stamp:
                if media_info(source)["dur"] > 180:
                    raise ValueError("%s is longer than 3 minutes: cut the passage first (tools/footage/cut.py)" % name)
                shutil.rmtree(d, ignore_errors=True)
                d.mkdir(parents=True)
                run_ffmpeg(["-y", "-i", source, "-an", "-vf", "fps=%d,scale=%d:%d:force_original_aspect_ratio=increase" % (FPS, W, H), "-q:v", 3, d / "%05d.jpg"])
                done = {"stamp": stamp, "n": len(list(d.glob("*.jpg")))}
                (d / "ok.json").write_text(json.dumps(done), encoding="utf-8")
        return d, done["n"]

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *a):
            pass

        def reply(self, b, kind="application/json", code=200):
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def do_GET(self):
            u = urlparse(self.path)
            q, path = parse_qs(u.query), unquote(u.path)
            try:
                if path in static:
                    kind, body = static[path]
                    return self.reply(body.encode("utf-8"), kind + "; charset=utf-8")
                if path == "/work":
                    return self.reply(json.dumps(jobs[int(q["w"][0])]).encode())
                if path.startswith("/clip/"):
                    d, n = clip_frames(path[6:])
                    if not n:
                        return self.reply(b"", code=404)
                    return self.reply((d / ("%05d.jpg" % min(int(q["n"][0]), n))).read_bytes(), "image/jpeg")   # holds the last frame
                found = inside_media(path[7:]) if path.startswith("/media/") else None
                if not found:
                    return self.reply(b"", code=404)
                self.reply(found.read_bytes(), {".png": "image/png", ".webp": "image/webp"}.get(found.suffix.lower(), "image/jpeg"))
            except ConnectionError:
                pass
            except (OSError, ValueError, KeyError) as e:
                errors.append(str(e))

        def do_POST(self):
            u = urlparse(self.path)
            q = parse_qs(u.query)
            w, b = int(q["w"][0]), self.rfile.read(int(self.headers.get("Content-Length") or 0))
            try:
                if u.path == "/frame":
                    receive(w, int(q["n"][0]), b)
                elif u.path == "/end":
                    ended.add(w)
                else:
                    errors.append(b.decode("utf-8", "replace"))
                self.reply(b"{}")
            except Exception as e:
                errors.append(repr(e))
                self.reply(b"{}", code=500)

    class Server(ThreadingHTTPServer):
        daemon_threads = True
        request_queue_size = 128             # the default (5) refuses connections when several browsers open together

        def handle_error(self, *a):          # the browser drops connections when it ends
            pass

    srv = Server(("127.0.0.1", 0), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    tmp, running, exe = tempfile.mkdtemp(prefix="animate_"), [], browser()
    try:
        for w in range(len(jobs)):
            running.append(subprocess.Popen([exe, "--headless=new", "--no-first-run", "--disable-extensions", "--disable-background-timer-throttling",
                                             "--mute-audio", "--disable-renderer-backgrounding", "--user-data-dir=" + os.path.join(tmp, str(w)),
                                             "--window-size=%d,%d" % (W, H), "http://127.0.0.1:%d/?w=%d" % (srv.server_port, w)],
                                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
        while len(ended) < len(jobs) and not errors:
            time.sleep(.2)
            if all(x.poll() is not None for x in running) and len(ended) < len(jobs):
                errors.append("the browser closed too early")
    finally:
        for x in running:
            kill(x)
        srv.shutdown()
        time.sleep(.5)
        shutil.rmtree(tmp, ignore_errors=True)
    if errors:
        die("Drawing failed: " + errors[0][:1500])


# ---------------------------------------------------------------- output
def sample(folder, seconds, columns, out):
    last = M.plan(folder, True)[1][-1]["end"] - 1
    ns = sorted({min(last, max(0, round(t * FPS))) for t in seconds})
    P, got = min(4, len(ns)), {}
    draw(folder, [ns[w::P] for w in range(P)], lambda w, n, b: got.__setitem__(n, cv2.imdecode(np.frombuffer(b, np.uint8), 1)))
    W, H = load_project(folder)["size"]
    columns = columns or (5 if W >= H else 7)
    L = 1920 // columns
    tiles = []
    for n in ns:
        q = cv2.resize(got[n], (L, L * H // W), interpolation=cv2.INTER_AREA)
        cv2.putText(q, "%.1f" % (n / FPS), (6, 20), 0, .55, (0, 0, 0), 4, cv2.LINE_AA)
        cv2.putText(q, "%.1f" % (n / FPS), (6, 20), 0, .55, (0, 255, 0), 1, cv2.LINE_AA)
        tiles.append(q)
    while len(tiles) % columns:
        tiles.append(np.zeros_like(tiles[0]))
    sheet = np.vstack([np.hstack(tiles[i:i + columns]) for i in range(0, len(tiles), columns)])
    out.write_bytes(cv2.imencode(".png", sheet)[1].tobytes())
    print("Sample:", out)


def render(folder, passage, processes):
    _, scenes, problems = M.plan(folder, True)
    W, H = load_project(folder)["size"]
    out, total = folder / "render", scenes[-1]["end"]
    n0, n1 = (round(x * FPS) for x in passage) if passage else (0, total)
    n1 = min(n1, total)
    if n1 <= n0:
        die("Empty range: the video has %.1f s." % (total / FPS))
    P = min(processes, n1 - n0)
    cuts = [n0 + (n1 - n0) * i // P for i in range(P + 1)]
    tmp = out / "parts"
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir()
    enc = [open_ffmpeg(["-v", "error", "-y", "-f", "image2pipe", "-c:v", "mjpeg", "-framerate", FPS, "-i", "-",
                        "-vf", "scale=in_range=pc:out_range=tv:out_color_matrix=bt709,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", 17,
                        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-video_track_timescale", 15360,
                        tmp / ("%d.mp4" % w)], stdin=subprocess.PIPE) for w in range(P)]
    done, begin, told = [0] * P, time.time(), [0]

    def receive(w, n, b):
        enc[w].stdin.write(b)
        done[w] += 1
        if sum(done) // 1500 > told[0]:
            told[0] = sum(done) // 1500
            print("  %d of %d frames, %.0f s" % (sum(done), n1 - n0, time.time() - begin), flush=True)
    draw(folder, [list(range(cuts[w], cuts[w + 1])) for w in range(P)], receive)
    for e in enc:
        e.stdin.close()
    if any([e.wait() for e in enc]) or sum(done) != n1 - n0:
        die("Could not write the parts of the video. Is the disk full?")
    (tmp / "list.txt").write_text("".join("file '%d.mp4'\n" % w for w in range(P)), encoding="utf-8")
    name, part = "range" if passage else "final", tmp / "joined.mp4"
    code, log = run_ffmpeg(["-y", "-f", "concat", "-safe", 0, "-i", tmp / "list.txt", "-ss", "%.3f" % (n0 / FPS), "-i", folder / "audio" / "narration.wav",
                            "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-af", "aresample=48000,aformat=channel_layouts=stereo,apad",
                            "-c:a", "aac", "-b:a", "192k", "-t", "%.3f" % ((n1 - n0) / FPS), "-movflags", "+faststart", part])
    if code:
        die("Could not join the parts: " + log[-400:])
    os.replace(part, out / (name + ".mp4"))
    shutil.rmtree(tmp, ignore_errors=True)
    ok = True
    if not passage:
        M.write_srt(out, "final", subtitles(folder, times(folder)))
        ok = M.inspect(folder, out / "final.mp4", scenes, problems, W, H)
    print("Ready: %s (%.0f s of work)" % (out / (name + ".mp4"), time.time() - begin))
    sys.exit(0 if ok else 1)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("folder")
    p.add_argument("--sample", nargs="+", type=float)
    p.add_argument("--range", nargs=2, type=float)
    p.add_argument("--out"); p.add_argument("--columns", type=int, default=0)
    p.add_argument("--processes", type=int, default=max(1, min(6, (os.cpu_count() or 2) // 2)))
    a = p.parse_args()
    folder = Path(a.folder).resolve()
    if not (folder / "scenes.js").is_file():
        die("scenes.js is missing in the folder of the video.")
    (folder / "render").mkdir(exist_ok=True)
    if a.sample:
        sample(folder, a.sample, a.columns, Path(a.out or folder / "render" / "sample.png"))
    else:
        render(folder, a.range, a.processes)


if __name__ == "__main__":
    main()
