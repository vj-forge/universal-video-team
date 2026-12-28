# -*- coding: utf-8 -*-
"""Turns recorded footage (interview, vlog, screen recording, podcast) into scenes, keeping the original sound.

  python tools/footage/cut.py map videos/001-name/footage/take1.mp4     where people talk + sheet of frames
  python tools/footage/cut.py apply videos/001-name                     reads cuts.json and creates everything the edit needs

cuts.json, in the order of the final video (times in seconds of the original file):
[{"file": "footage/take1.mp4", "from_s": 12.4, "to_s": 31.0, "beat": "hook", "said": "what is said in this passage"}]
Optional in each cut: "visual", "on_screen_text", "mood".

"apply" writes media/cut_cNNN.mp4, audio/narration.wav, audio/timings.json, cue_sheet.json, narration.txt and media_manifest.json.
"""
import argparse, os, re, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import FPS, TEAM, die, load_project, media_info, read_json, run_ffmpeg, write_json

AIR = .5         # seconds of picture left after each cut, for the fades


def map_file(path):
    if not path.is_file():
        die("%s not found" % path)
    i = media_info(path)
    print("%s: %.1f s, %dx%d, %g fps%s" % (path.name, i["dur"], i["w"], i["h"], i["fps"], "" if i["audio"] else ", NO SOUND"))
    if i["audio"]:
        _, log = run_ffmpeg(["-i", path, "-vn", "-af", "silencedetect=n=-35dB:d=0.6", "-f", "null", "-"])
        quiet = list(zip([float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", log)],
                         [float(x) for x in re.findall(r"silence_end: ([\d.]+)", log)] + [i["dur"]]))
        pos, talk = 0.0, []
        for a, b in quiet:
            if a - pos > .4:
                talk.append((pos, a))
            pos = b
        if i["dur"] - pos > .4:
            talk.append((pos, i["dur"]))
        print("Passages with sound:")
        for a, b in talk:
            print("  %8.2f to %8.2f  (%.1f s)" % (a, b, b - a))
    transcripts = [p.name for e in (".srt", ".vtt", ".txt") for p in [path.with_suffix(e)] if p.is_file()]
    print("Transcript: " + (", ".join(transcripts) or "none. Ask the owner to export one (.srt) and save it next to the video, with the same name"))
    if i["w"]:
        sys.stdout.flush()
        subprocess.run([sys.executable, str(TEAM / "tools" / "edit" / "frames.py"), str(path)])


def apply(folder):
    p = load_project(folder)
    if p["voice"] != "original":
        die("project.json says voice '%s'. Footage with its own sound needs voice 'original'." % p["voice"])
    cuts = read_json(folder / "cuts.json")
    if not cuts:
        die("cuts.json is missing or empty.")
    infos = {}
    for n, c in enumerate(cuts, 1):
        path = (folder / c.get("file", "")).resolve()
        if not path.is_file():
            die("cut %d: %s not found" % (n, c.get("file")))
        i = infos.setdefault(path, media_info(path))
        a, b = float(c.get("from_s", -1)), float(c.get("to_s", -1))
        if not 0 <= a < b <= i["dur"] + .05:
            die("cut %d: from %.2f to %.2f does not fit in %s (%.2f s)" % (n, a, b, path.name, i["dur"]))
        if b - a < .7:
            die("cut %d: shorter than 0.7 s" % n)
        if not i["w"] or not i["audio"]:
            die("cut %d: %s needs picture and sound" % (n, path.name))
    audio, media = folder / "audio", folder / "media"
    audio.mkdir(exist_ok=True)
    media.mkdir(exist_ok=True)
    for old in media.glob("cut_c*.mp4"):
        old.unlink()
    cue, times, manifest, waves, pos = [], [], [], [], 0
    for n, c in enumerate(cuts, 1):
        sid, src = "c%03d" % n, (folder / c["file"]).resolve()
        a, frames = float(c["from_s"]), round((float(c["to_s"]) - float(c["from_s"])) * FPS)
        dur, out, wav = frames / FPS, media / ("cut_%s.mp4" % sid), audio / ("cut_%s.tmp.wav" % sid)
        code, log = run_ffmpeg(["-y", "-ss", "%.3f" % a, "-i", src, "-t", "%.3f" % (dur + AIR), "-an", "-vf", "fps=%d,format=yuv420p,scale=trunc(iw/2)*2:trunc(ih/2)*2" % FPS,
                                "-c:v", "libx264", "-preset", "veryfast", "-crf", 16, out])
        # tiny fades on the sound avoid clicks between cuts
        code2, log2 = run_ffmpeg(["-y", "-ss", "%.3f" % a, "-i", src, "-t", "%.4f" % dur, "-vn", "-af",
                                  "aresample=48000,aformat=sample_fmts=s16:channel_layouts=mono,apad=whole_dur=%.4f,afade=t=in:d=0.015,afade=t=out:st=%.4f:d=0.015" % (dur, dur - .015), wav])
        if code or code2:
            die("cut %d failed: %s" % (n, (log if code else log2)[-400:]))
        waves.append(wav)
        cue.append({"scene": sid, "beat": c.get("beat") or "main", "narration": c.get("said", ""), "media_type": "footage", "visual": c.get("visual") or "original footage",
                    "seconds": round(dur, 2), **{k: c[k] for k in ("on_screen_text", "mood") if c.get(k)}})
        times.append({"scene": sid, "start_s": round(pos / FPS, 3), "end_s": round((pos + frames) / FPS, 3), "confidence": "high"})
        manifest.append({"scene": sid, "file": "media/" + out.name, "origin": "own", "title": src.name, "url": "", "license": "recorded by the owner", "author": "", "risk": "low", "adjust": {}, "notes": ""})
        pos += frames
    (audio / "cuts.txt").write_text("".join("file '%s'\n" % w.name for w in waves), encoding="utf-8")
    code, log = run_ffmpeg(["-y", "-f", "concat", "-safe", 0, "-i", "cuts.txt", "-af", "loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000", "-t", "%.4f" % (pos / FPS), "-ac", 1, "-c:a", "pcm_s16le", "narration.tmp.wav"], cwd=audio)
    if code:
        die("Could not join the sound: " + log[-400:])
    os.replace(audio / "narration.tmp.wav", audio / "narration.wav")
    for w in waves + [audio / "cuts.txt"]:
        w.unlink()
    write_json(audio / "timings.json", times)
    write_json(folder / "cue_sheet.json", cue)
    keep = [m for m in read_json(folder / "media_manifest.json", []) if not Path(m["file"]).name.startswith("cut_c")]
    write_json(folder / "media_manifest.json", manifest + keep)
    (folder / "narration.txt").write_text("\n\n".join(c["narration"] or "(no speech)" for c in cue) + "\n", encoding="utf-8")
    print("Ready: %d cuts, %.1f s" % (len(cue), pos / FPS))
    if any(not c["narration"] for c in cue):
        print("Note: some cuts have no 'said'. They will have no subtitles.")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="cmd", required=True)
    m = s.add_parser("map"); m.add_argument("file")
    x = s.add_parser("apply"); x.add_argument("folder")
    a = p.parse_args()
    if a.cmd == "map":
        map_file(Path(a.file).resolve())
    else:
        apply(Path(a.folder).resolve())


if __name__ == "__main__":
    main()
