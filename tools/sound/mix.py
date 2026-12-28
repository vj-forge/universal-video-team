# -*- coding: utf-8 -*-
"""Last step: music and effects over the finished video. The voice rules: music goes down by itself during speech.

  python tools/sound/mix.py videos/001-name      render/captioned.mp4 or final.mp4 -> render/publish.mp4

sound.json (paths from the folder of the video; volume in dB; only "file" and "start_s" are required):
{"music":   [{"file": "../../music/theme.mp3", "start_s": 0, "length_s": 95, "volume": -16}],
 "effects": [{"file": "music/click.wav", "start_s": 62.4, "from_s": 0, "length_s": 2, "volume": -10}]}
Without sound.json the video goes out with the voice only.
"""
import argparse, os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import TEAM, die, load_project, media_info, read_json, read_text, run_ffmpeg


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("folder")
    folder = Path(p.parse_args().folder).resolve()
    render, project = folder / "render", load_project(folder)
    video, captioned = render / "final.mp4", render / "captioned.mp4"
    if not video.is_file():
        die("render/final.mp4 not found.")
    if captioned.is_file():
        if captioned.stat().st_mtime < video.stat().st_mtime:
            die("captioned.mp4 is older than final.mp4. Run tools/edit/captions.py again (or delete captioned.mp4).")
        video = captioned
    plan = read_json(folder / "sound.json", {}) or {}
    total, silent = media_info(video)["dur"], project["voice"] == "none"
    inputs, f = ["-i", video], ["[0:a]aresample=48000,aformat=channel_layouts=stereo,asplit=2[voice][key]"]
    groups, k, licenses = {"music": [], "effects": []}, 0, TEAM / "music" / "licenses.txt"
    noted = read_text(licenses) if licenses.is_file() else ""
    for name, default in (("music", -18), ("effects", -12)):
        for x in plan.get(name, []):
            path, start = (folder / x["file"]).resolve(), float(x["start_s"])
            if not path.is_file():
                die("%s not found" % path)
            if (TEAM / "music") in path.parents and path.name not in noted:
                print("Note: %s has no license written in music/licenses.txt" % path.name)
            skip = float(x.get("from_s", 0))
            n = min(float(x.get("length_s", 1e9)), media_info(path)["dur"] - skip, total - start)
            if n <= 0:
                die("%s starts after the end of the sound or of the video" % x["file"])
            k += 1
            inputs += ["-i", path]
            fade = min(1.5 if name == "music" else .08, n / 3)
            f.append("[%d:a]atrim=%.3f:%.3f,asetpts=PTS-STARTPTS,aresample=48000,aformat=channel_layouts=stereo,afade=t=in:d=%.3f,afade=t=out:st=%.3f:d=%.3f,volume=%.1fdB,adelay=%d:all=1[f%d]" % (
                k, skip, skip + n, fade, n - fade, fade, float(x.get("volume", default)), round(start * 1000), k))
            groups[name].append("[f%d]" % k)
    mix = ["[voice]"]
    if groups["music"]:
        f.append("%samix=inputs=%d:normalize=0:duration=longest,apad[mus]" % ("".join(groups["music"]), len(groups["music"])))
        f.append("[mus][key]sidechaincompress=threshold=0.03:ratio=6:attack=40:release=500[low]")
        mix.append("[low]")
    else:
        f.append("[key]anullsink")
    mix += groups["effects"]
    # a video with no sound at all cannot be leveled
    level = "" if silent and not k else "loudnorm=I=-14:TP=-1.5:LRA=11,"
    f.append("%samix=inputs=%d:normalize=0:duration=first,%saresample=48000[out]" % ("".join(mix), len(mix), level))
    out, tmp = render / "publish.mp4", render / "publish.tmp.mp4"
    code, log = run_ffmpeg(["-y", *inputs, "-filter_complex", ";".join(f), "-map", "0:v", "-map", "[out]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                            "-t", "%.3f" % total, "-movflags", "+faststart", tmp])
    if code:
        die("Mix failed: " + log[-600:])
    os.replace(tmp, out)
    print("Ready: %s (%.1f s, %s)" % (out, media_info(out)["dur"], "%d track(s)" % k if k else "no music or effects"))


if __name__ == "__main__":
    main()
