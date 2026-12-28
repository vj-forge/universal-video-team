# -*- coding: utf-8 -*-
"""Voice of the video, from any source. Always delivers audio/narration.wav, narration.mp3 and timings.json.

  python tools/voice/narrator.py videos/001-name                      narration with Gemini TTS
  python tools/voice/narrator.py videos/001-name --test               short sample: audio/voice_test.mp3
  python tools/voice/narrator.py videos/001-name --redo 3             generate block 3 again
  python tools/voice/narrator.py videos/001-name --import my_voice.m4a   a person recorded narration.txt
  python tools/voice/narrator.py videos/001-name --silent             no voice: uses 'seconds' of the cue sheet
  python tools/voice/narrator.py --voices                             lists the voices of the channel language

Voice, style and model come from channel.md. One paragraph of narration.txt = one scene.
"""
import argparse, base64, hashlib, json, os, re, sys, time, unicodedata
import urllib.error, urllib.parse, urllib.request, wave
from io import BytesIO
from pathlib import Path

import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import api_key, channel, paragraphs, read_json, read_text, run_ffmpeg, write_json

API = os.environ.get("NARRATOR_API", "https://generativelanguage.googleapis.com/v1beta")
SR = 24000
MAX_CHARS = 1800
BLOCK_PAUSE = 0.45       # seconds between blocks
TARGET_LUFS = -16.0
CEILING = 10 ** (-1.5 / 20)


class NarratorError(Exception):
    pass


# ---------------------------------------------------------------- Gemini
def call(path, body=None, timeout=300):
    key = api_key("gemini")
    if not key:
        raise NarratorError("No Gemini key. Set GEMINI_API_KEY or save it in keys/gemini.txt. "
                            "Without a key, record your own voice (--import) or make a silent video (--silent).")
    req = urllib.request.Request(API + path, data=None if body is None else json.dumps(body).encode("utf-8"),
                                 headers={"x-goog-api-key": key, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def error_detail(e):
    try:
        return json.loads(e.read()).get("error", {})
    except Exception:
        return {}


def list_voices(language):
    data = call("/voices?" + urllib.parse.urlencode({"language_code": language, "page_size": 1000}), timeout=30)
    return sorted((v["id"], v.get("display_name") or v["id"]) for v in data.get("voices", []) if v.get("id"))


def synthesize(text, cfg, say):
    """One request, with retries. Returns float32 samples."""
    part = {"text": text}
    if cfg["style"]:
        part["speech_metadata"] = {"style": cfg["style"]}
    body = {"contents": [{"role": "user", "parts": [part]}],
            "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": {"voiceConfig": {"voice": cfg["voice"]}}}}
    path, reason = "/models/%s:generateContent" % urllib.parse.quote(cfg["model"]), ""
    for attempt in range(5):
        wait = min(60, 5 * 2 ** attempt)
        try:
            return decode(call(path, body))
        except urllib.error.HTTPError as e:
            err = error_detail(e)
            msg = err.get("message", "")
            if e.code == 429:
                raw = json.dumps(err)
                if re.search(r"per_?day", raw, re.I):
                    raise NarratorError("The daily Gemini quota is over. Finished blocks are saved: run the same command "
                                        "after the quota renews and it continues from there.")
                m = re.search(r'"retryDelay":\s*"(\d+)', raw)
                wait, reason = min(120, int(m[1]) + 2) if m else max(wait, 20), "rate limit"
            elif e.code >= 500:
                reason = "Gemini is unstable (%d)" % e.code
            elif e.code in (401, 403) or "API key" in msg:
                raise NarratorError("Gemini refused the key. " + msg[:300])
            else:
                raise NarratorError("Gemini refused the request (%d). Check voice and model in channel.md. %s" % (e.code, msg[:300]))
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            reason = "connection failed (%s)" % e
        except ValueError as e:
            reason = str(e)
        if attempt < 4:
            say("  %s; trying again in %d s" % (reason, wait))
            time.sleep(wait)
    raise NarratorError("Could not generate this block: %s. Finished blocks are saved." % reason)


def decode(resp):
    cand = (resp.get("candidates") or [{}])[0]
    end = cand.get("finishReason", "STOP")
    chunks = [p["inlineData"] for p in cand.get("content", {}).get("parts", []) if "inlineData" in p]
    if not chunks:
        raise ValueError("answer without audio (%s)" % end)
    if end not in ("STOP", "FINISH_REASON_UNSPECIFIED"):
        raise ValueError("audio interrupted (%s)" % end)
    out = []
    for c in chunks:
        b = base64.b64decode(c["data"])
        if b[:4] == b"RIFF":
            with wave.open(BytesIO(b)) as w:
                if (w.getframerate(), w.getnchannels(), w.getsampwidth()) != (SR, 1, 2):
                    raise NarratorError("Gemini returned an unexpected audio format.")
                b = w.readframes(w.getnframes())
        out.append(np.frombuffer(b[:len(b) // 2 * 2], "<i2"))
    return np.concatenate(out).astype(np.float32) / 32768


# ---------------------------------------------------------------- text
def split_long(text, limit):
    """Splits a scene over the limit at sentence ends (or at words, as a last resort)."""
    if len(text) <= limit:
        return [text]
    out, cur = [], ""
    for sent in re.split(r"(?<=[.!?…])\s+", text):
        for part in ([sent] if len(sent) <= limit else re.findall(r".{1,%d}(?:\s|$)|\S{%d}" % (limit - 1, limit), sent)):
            part = part.strip()
            if cur and len(cur) + 1 + len(part) > limit:
                out.append(cur)
                cur = ""
            cur = (cur + " " + part).strip()
    return out + ([cur] if cur else [])


def make_blocks(scenes, limit):
    """Each block is a list of (scene index, text), balanced in size and never cutting a sentence."""
    units = [(i, t) for i, c in enumerate(scenes) for t in split_long(c, limit)]
    total = sum(len(t) + 2 for _, t in units)
    goal = min(limit, total / max(1, -(-total // limit)) * 1.06)
    blocks, cur, size = [], [], 0
    for u in units:
        n = len(u[1]) + 2
        if cur and size + n > goal:
            blocks.append(cur)
            cur, size = [], 0
        cur.append(u)
        size += n
    return blocks + ([cur] if cur else [])


def load_scenes(folder):
    path = folder / "narration_tts.txt"
    if not path.is_file():
        path = folder / "narration.txt"
    if not path.is_file():
        raise NarratorError("narration.txt not found in %s" % folder)
    scenes = paragraphs(unicodedata.normalize("NFC", read_text(path)))
    if not scenes:
        raise NarratorError("%s is empty." % path.name)
    cue = read_json(folder / "cue_sheet.json")
    if cue is not None and len(cue) != len(scenes):
        raise NarratorError("cue_sheet.json has %d scenes and %s has %d paragraphs. They must match." % (len(cue), path.name, len(scenes)))
    return scenes, [c["scene"] for c in cue] if cue else ["c%03d" % (i + 1) for i in range(len(scenes))]


# ---------------------------------------------------------------- audio
def lufs(x):
    """Perceived loudness (ITU-R BS.1770), with the K curve applied in the frequency domain."""
    n, step = int(.4 * SR), int(.1 * SR)
    if len(x) < n:
        x = np.pad(x, (0, n - len(x)))
    s = 2j * np.pi * np.fft.rfftfreq(n, 1 / SR)

    def biquad(f0, q, num):
        w = 2 * np.pi * f0
        return num(s / w, q) / ((s / w) ** 2 + (s / w) / q + 1)
    vh = 10 ** (3.99984385 / 20)
    vb = vh ** .4996667741545416
    h = biquad(1681.974450955533, .7071752369554196, lambda z, q: vh * z * z + vb * z / q + 1)
    h = h * biquad(38.13547087602444, .5003270373238773, lambda z, q: z * z)
    weight = np.abs(h) ** 2 * 2
    weight[0] /= 2
    weight[-1] /= 2
    power = np.array([np.sum(np.abs(np.fft.rfft(x[i:i + n])) ** 2 * weight) / n ** 2 for i in range(0, len(x) - n + 1, step)])
    db = lambda p: -0.691 + 10 * np.log10(np.maximum(p, 1e-12))
    power = power[db(power) > -70]
    if not len(power):
        return -70.0
    power = power[db(power) > db(power.mean()) - 10]
    return float(db(power.mean()))


def limit_peaks(x):
    if np.abs(x).max(initial=0) <= CEILING:
        return x
    j = SR // 200
    n = -(-len(x) // j)
    peaks = np.abs(np.pad(x, (0, n * j - len(x)))).reshape(n, j).max(1)
    g = np.minimum(1, CEILING / np.maximum(peaks, 1e-9))
    p = np.pad(g, 4, mode="edge")
    g = np.min([p[i:i + n] for i in range(9)], axis=0)
    p = np.pad(g, 3, mode="edge")
    g = np.mean([p[i:i + n] for i in range(7)], axis=0)
    curve = np.interp(np.arange(len(x)), np.arange(n) * j + j / 2, g).astype(np.float32)
    return np.clip(x * curve, -CEILING, CEILING)


def level(x):
    now = lufs(x)
    return x if now <= -69 else limit_peaks(x * 10 ** ((TARGET_LUFS - now) / 20))


def energy(x):
    j = SR // 100
    n = len(x) // j
    return 20 * np.log10(np.sqrt((x[:n * j].reshape(n, j) ** 2).mean(1)) + 1e-9)


def trim(x):
    """Removes silence at both ends, leaving some air."""
    e = energy(x)
    if not len(e):
        return x
    speech = np.flatnonzero(e > max(-55, np.percentile(e, 95) - 40))
    if not len(speech):
        return x
    x = x[max(0, speech[0] - 5) * SR // 100: (speech[-1] + 13) * SR // 100].copy()
    k = min(len(x), SR // 200)
    x[:k] *= np.linspace(0, 1, k)
    x[-k:] *= np.linspace(1, 0, k)
    return x


def pauses(x):
    """(center, length) of the inner pauses, in seconds."""
    e = energy(x)
    quiet = np.concatenate([[0], (e < np.percentile(e, 95) - 32).astype(int), [0]])
    d = np.diff(quiet)
    a, b = np.flatnonzero(d == 1), np.flatnonzero(d == -1)
    return [((i + j) / 200, (j - i) / 100) for i, j in zip(a, b) if j - i >= 12 and i > 0 and j < len(e)]


def boundaries(x, block):
    """Where each scene ends inside a block: text length plus the most likely real pause.
    Returns [(second, confidence)] for the inner divisions."""
    k = len(block) - 1
    if k < 1:
        return []
    dur = len(x) / SR
    weight = np.array([len(re.sub(r"\W", "", t)) + 4 * len(re.findall(r"[.!?…:;,]", t)) + 3 for _, t in block], float)
    guess = np.cumsum(weight)[:-1] / weight.sum() * dur
    ps = pauses(x)
    if len(ps) < k:
        return [(float(p), "low") for p in guess]
    c = np.array([p[0] for p in ps])
    d = np.minimum([p[1] for p in ps], 1.2)
    m, tol = len(ps), 1.5 + .04 * dur
    # distance from the guess, with a bonus for long pauses; the sequence always grows
    cost = ((c[None] - guess[:, None]) / tol) ** 2 - 2.5 * d[None]
    # the gap between neighbours also counts, so one mistake does not push the following ones
    expected = np.diff(guess)
    best, back = cost[0].copy(), []
    for i in range(1, k):
        new, src = np.full(m, np.inf), np.zeros(m, int)
        for j in range(i, m):
            t = best[:j] + ((c[j] - c[:j] - expected[i - 1]) / (.6 + .25 * expected[i - 1])) ** 2
            src[j] = int(np.argmin(t))
            new[j] = t[src[j]] + cost[i, j]
        best = new
        back.append(src)
    j = int(np.argmin(best))
    ids = [j]
    for src in reversed(back):
        j = int(src[j])
        ids.append(j)
    ids.reverse()
    return [(float(c[j]), "medium" if d[j] >= .3 and abs(c[j] - guess[i]) < tol else "low") for i, j in enumerate(ids)]


def write_wav(path, x):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())


def read_wav(path):
    with wave.open(str(path)) as w:
        return np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.float32) / 32768


def deliver(folder, pieces, ids, extra=()):
    """pieces: [(samples, block)]. Joins them, writes the audio files and timings.json."""
    parts, times, pos = [], {}, 0.0
    for x, block in pieces:
        cuts = [(0.0, "high")] + boundaries(x, block) + [(len(x) / SR, "high")]
        for i, (scene, _) in enumerate(block):
            t = times.setdefault(scene, {"start": pos + cuts[i][0], "conf": []})
            t["conf"] += [cuts[i][1], cuts[i + 1][1]]
        gap = np.zeros(int(BLOCK_PAUSE * SR), np.float32)
        parts += [x, gap]
        pos += (len(x) + len(gap)) / SR
    final = np.concatenate(parts[:-1])
    dur, timings = len(final) / SR, []
    for i, name in enumerate(ids):
        end = times[i + 1]["start"] if i + 1 in times else dur         # no holes between scenes
        conf = next((c for c in ("low", "medium") if c in times[i]["conf"]), "high")
        timings.append({"scene": name, "start_s": round(times[i]["start"], 2), "end_s": round(end, 2), "confidence": conf})
    save_audio(folder, final, timings)
    alerts, low = list(extra), sum(t["confidence"] == "low" for t in timings)
    if low:
        alerts.append("%d of %d scenes have low-confidence times (see timings.json)." % (low, len(timings)))
    return dur, alerts


def save_audio(folder, samples, timings):
    audio = folder / "audio"
    audio.mkdir(exist_ok=True)
    for name in ("narration.wav", "timings.json"):
        if (audio / name).exists():
            os.replace(audio / name, audio / (Path(name).stem + "_previous" + Path(name).suffix))
    write_wav(audio / "narration.wav", samples)
    run_ffmpeg(["-y", "-i", audio / "narration.wav", "-b:a", "128k", audio / "narration.mp3"])
    write_json(audio / "timings.json", timings)


# ---------------------------------------------------------------- the three modes
def suspicious(text, x):
    pace = len(text) / max(.1, len(x) / SR)
    if len(text) > 150 and pace > 26:
        return "too short for its text; it may have skipped a passage"
    if len(text) > 150 and pace < 9:
        return "too long for its text; it may have repeated or frozen"
    return ""


def generate(folder, cfg, redo=(), say=print):
    scenes, ids = load_scenes(folder)
    blocks = make_blocks(scenes, MAX_CHARS)
    if any(not 1 <= n <= len(blocks) for n in redo):
        raise NarratorError("That block does not exist: the script has %d." % len(blocks))
    cache = folder / "audio" / "blocks"
    cache.mkdir(parents=True, exist_ok=True)
    pieces, alerts = [], []
    for n, block in enumerate(blocks, 1):
        text = "\n\n".join(t for _, t in block)
        mark = json.dumps([text, cfg["voice"], cfg["model"], cfg["style"]], ensure_ascii=False)
        path = cache / (hashlib.sha256(mark.encode()).hexdigest()[:20] + ".wav")
        if not path.is_file() or n in redo:
            say("Generating block %d of %d" % (n, len(blocks)))
            tmp = path.with_suffix(".tmp")
            write_wav(tmp, synthesize(text, cfg, say))
            os.replace(tmp, path)
        x = trim(read_wav(path))
        s = suspicious(text, x)
        if s:
            alerts.append("Block %d (from %s): %s. Redo it with --redo %d" % (n, ids[block[0][0]], s, n))
        pieces.append((level(x), block))
    return deliver(folder, pieces, ids, alerts)


def import_recording(folder, source):
    if not source.is_file():
        raise NarratorError("%s not found" % source)
    scenes, ids = load_scenes(folder)
    (folder / "audio").mkdir(exist_ok=True)
    tmp = folder / "audio" / "import.tmp.wav"
    code, log = run_ffmpeg(["-y", "-i", source, "-vn", "-ac", 1, "-ar", SR, "-c:a", "pcm_s16le", tmp])
    if code:
        raise NarratorError("Could not read the recording: " + log[-300:])
    x = level(trim(read_wav(tmp)))
    tmp.unlink()
    text = " ".join(scenes)
    s = suspicious(text, x)
    alerts = ["The recording is %s. Was every paragraph read, in order?" % s] if s else []
    return deliver(folder, [(x, list(enumerate(scenes)))], ids, alerts)


def silent(folder):
    cue = read_json(folder / "cue_sheet.json")
    if not cue:
        raise NarratorError("cue_sheet.json not found in %s" % folder)
    pos, timings = 0.0, []
    for c in cue:
        s = float(c.get("seconds") or 0)
        if s <= 0:
            raise NarratorError("%s: a silent video needs 'seconds' in every scene" % c.get("scene"))
        timings.append({"scene": c["scene"], "start_s": round(pos, 2), "end_s": round(pos + s, 2), "confidence": "high"})
        pos += s
    save_audio(folder, np.zeros(round(pos * SR), np.float32), timings)
    return pos, []


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder", nargs="?")
    ap.add_argument("--test", action="store_true")
    ap.add_argument("--redo", type=int, nargs="+", default=[], metavar="N")
    ap.add_argument("--import", dest="recording", metavar="FILE")
    ap.add_argument("--silent", action="store_true")
    ap.add_argument("--voices", action="store_true")
    ap.add_argument("--voice"); ap.add_argument("--style"); ap.add_argument("--model")
    a = ap.parse_args()
    ch = channel()
    cfg = {"voice": a.voice or ch["voice"], "style": a.style if a.style is not None else ch["voice_style"], "model": a.model or ch["voice_model"]}
    try:
        if a.voices:
            for vid, name in list_voices(ch["language"]):
                print(vid, "-", name)
            return 0
        if not a.folder:
            ap.error("give the folder of the video")
        folder = Path(a.folder).resolve()
        if a.silent:
            dur, alerts = silent(folder)
        elif a.recording:
            dur, alerts = import_recording(folder, Path(a.recording))
        else:
            if not cfg["voice"]:
                raise NarratorError("No voice chosen. See the options with --voices and write the id in channel.md (- voice: ...).")
            if a.test:
                scenes, _ = load_scenes(folder)
                x = level(trim(synthesize("\n\n".join(t for _, t in make_blocks(scenes, 600)[0]), cfg, print)))
                (folder / "audio").mkdir(exist_ok=True)
                wav = folder / "audio" / "voice_test.wav"
                write_wav(wav, x)
                run_ffmpeg(["-y", "-i", wav, "-b:a", "128k", wav.with_suffix(".mp3")])
                wav.unlink()
                print("Ready: %s" % wav.with_suffix(".mp3"))
                return 0
            dur, alerts = generate(folder, cfg, a.redo)
        print("Ready: %s (%.1f s)" % (folder / "audio" / "narration.wav", dur))
        for x in alerts:
            print("Note:", x)
        return 0
    except urllib.error.HTTPError as e:
        print("ERROR:", error_detail(e).get("message", e), file=sys.stderr)
    except (NarratorError, OSError) as e:
        print("ERROR:", e, file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
