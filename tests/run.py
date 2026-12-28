# -*- coding: utf-8 -*-
"""Tests of the team, without keys and without internet.

  python tests/run.py            cards, agents and script check (seconds)
  python tests/run.py --video    also cuts, assembles, animates, captions and mixes small videos (a few minutes)
"""
import json, re, subprocess, sys, tempfile, unittest, wave
from pathlib import Path
import numpy as np
TEAM = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(TEAM / "tools"), str(TEAM / "tools" / "script")]
import common, project
import check as script_check
VIDEO = "--video" in sys.argv
ANY = common.format_names()[0]        # a specialized team may keep only some formats
CHOICES = {"origin": {"script", "footage"}, "aspect": set(common.SIZES), "visual": {"animated", "media", "mixed"}, "thumbnail": {"yes", "no"},
           "voice": {"channel", "gemini", "recorded", "original", "none"}, "research": {"deep", "light", "none"}, "captions": {"srt", "burned", "none"}}
NUMBERS = ("seconds", "seconds_min", "seconds_max", "scene_min_s", "scene_max_s", "opening_max_words", "ai_max_pct")


def tool(name, *args, ok=True):
    r = subprocess.run([sys.executable, str(TEAM / "tools" / name), *map(str, args)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    text = r.stdout.decode("utf-8", "replace")
    if ok and r.returncode:
        raise AssertionError("%s failed:\n%s" % (name, text[-1500:]))
    return r.returncode, text


def make(folder, **p):
    folder.mkdir(parents=True, exist_ok=True)
    common.write_json(folder / "project.json", p)
    return folder


def speech(path, pieces, rate=24000):
    """Sound with bursts of tone in place of the sentences: [seconds of voice, seconds of pause, ...]."""
    out = []
    for i, s in enumerate(pieces):
        t = np.arange(int(s * rate)) / rate
        out.append(.3 * np.sin(2 * np.pi * 180 * t) * (.6 + .4 * np.sin(2 * np.pi * 4 * t)) if i % 2 == 0 else np.zeros(len(t)))
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
        w.writeframes((np.concatenate(out) * 32767).astype(np.int16).tobytes())


class Files(unittest.TestCase):
    def test_format_cards(self):
        self.assertTrue(common.format_names())
        for name in common.format_names() + ["_template"]:
            card = common.load_format(name) if name != "_template" else None
            text = (TEAM / "formats" / (name + ".md")).read_text(encoding="utf-8")
            for h in ("When to use", "Beats", "Versions", "Picture", "Sound", "Reviewer looks for"):
                self.assertIn("## " + h, text, name)
            if card is None:
                continue
            for k, options in CHOICES.items():
                self.assertIn(card.get(k), options, "%s: %s" % (name, k))
            for k in NUMBERS:
                self.assertIsInstance(card.get(k), int, "%s: %s" % (name, k))
            self.assertTrue(card["seconds_min"] <= card["seconds"] <= card["seconds_max"], name)
            self.assertLess(card["scene_min_s"], card["scene_max_s"], name)

    def test_agents_and_commands(self):
        agents = {p.stem for p in (TEAM / ".claude" / "agents").glob("*.md")}
        for p in (TEAM / ".claude" / "agents").glob("*.md"):
            head = p.read_text(encoding="utf-8").split("---")[1]
            self.assertRegex(head, r"(?m)^name: %s$" % p.stem)
            self.assertRegex(head, r"(?m)^description: .{30,}")
        for p in (TEAM / ".claude" / "commands").glob("*.md"):
            self.assertRegex(p.read_text(encoding="utf-8"), r"(?s)^---\ndescription: .+?\n---\n")
        for name in common.format_names():        # every agent named by a stage exists
            with tempfile.TemporaryDirectory() as t:
                make(Path(t), format=name, voice="none")
                for _, agent, _ in project.stages(Path(t)):
                    self.assertIn(agent, agents | {"coordinator"})

    def test_tools_named_in_the_texts_exist(self):
        for p in [*TEAM.glob("*.md"), *TEAM.glob("docs/*.md"), *TEAM.glob("formats/*.md"), *TEAM.glob(".claude/*/*.md")]:
            for name in re.findall(r"python ((?:tools|tests)/[\w/]+\.py)", p.read_text(encoding="utf-8")):
                self.assertTrue((TEAM / name).is_file(), "%s mentions %s" % (p.name, name))

    def test_nothing_private_would_be_published(self):
        ignored = (TEAM / ".gitignore").read_text(encoding="utf-8")
        for name in ("channel.md", "keys/*", "videos/", "results/", "library/"):
            self.assertIn(name, ignored)


class Script(unittest.TestCase):
    def test_titles_and_verdicts(self):
        with tempfile.TemporaryDirectory() as t:
            f = make(Path(t), format=ANY, voice="recorded", research="light")
            done = lambda i: project.stages(f)[i][2]
            (f / "titles.md").write_text("Chosen: (empty until the owner decides)\nPromise: x", encoding="utf-8")
            self.assertFalse(done(2))
            (f / "titles.md").write_text("Chosen:\nPromise: x", encoding="utf-8")
            self.assertFalse(done(2))
            (f / "titles.md").write_text("**Chosen:** Why ice floats", encoding="utf-8")
            self.assertTrue(done(2))
            (f / "review.md").write_text("Verdict: ADJUST", encoding="utf-8")
            self.assertFalse(done(4))
            (f / "review.md").write_text("**Verdict:** APPROVED", encoding="utf-8")
            self.assertTrue(done(4))

    def test_check_finds_mistakes(self):
        with tempfile.TemporaryDirectory() as t:
            f = make(Path(t), format=ANY, voice="recorded", seconds=15, visual="media")
            cue = [{"scene": "c001", "beat": "hook", "narration": "One two three.", "media_type": "animation", "visual": "x"}]
            common.write_json(f / "cue_sheet.json", cue)
            (f / "narration.txt").write_text("One two four.\n\nExtra.", encoding="utf-8")
            errors = " ".join(script_check.check(f)[1])
            for piece in ("does not fit visual", "without 'action'", "differs from paragraph", "2 paragraphs", "add about"):
                self.assertIn(piece, errors)


@unittest.skipUnless(VIDEO, "use --video")
class Video(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True) if sys.version_info >= (3, 10) else tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)

    def finished(self, f, seconds, name="publish.mp4", tolerance=.15):
        i = common.media_info(f / "render" / name)
        self.assertAlmostEqual(i["dur"], seconds, delta=tolerance)
        self.assertEqual((i["w"], i["h"]), common.load_project(f)["size"])
        self.assertTrue(i["audio"])
        self.assertNotIn("**FIX**", (f / "qa_report.md").read_text(encoding="utf-8"))

    def test_recorded_voice_pictures_captions_music(self):
        f = make(self.base / "001-media", format=ANY, origin="script", aspect="9:16", voice="recorded", seconds=15, visual="media")
        text = ["The kettle is not lying to you.", "Water boils sooner on a mountain, because the air is thin.", "So the pasta needs more time."]
        cue = [{"scene": "c%03d" % (i + 1), "beat": "b%d" % i, "narration": n, "media_type": "footage", "visual": "x", "on_screen_text": "thin air" if i == 1 else ""} for i, n in enumerate(text)]
        common.write_json(f / "cue_sheet.json", cue)
        (f / "narration.txt").write_text("\n\n".join(text), encoding="utf-8")
        speech(f / "take.wav", [2, .7, 3.6, .7, 2])
        tool("voice/narrator.py", f, "--import", f / "take.wav")
        times = common.read_json(f / "audio" / "timings.json")
        self.assertAlmostEqual(times[1]["start_s"], 2.5, delta=.5)
        self.assertAlmostEqual(times[2]["start_s"], 6.8, delta=.5)
        (f / "media").mkdir()
        for i, color in enumerate(("orange", "teal")):
            common.run_ffmpeg(["-y", "-f", "lavfi", "-i", "color=%s:s=1200x2000" % color, "-frames:v", 1, f / "media" / ("p%d.png" % i)])
        common.run_ffmpeg(["-y", "-f", "lavfi", "-i", "testsrc2=s=1080x1920:d=2:r=25", "-pix_fmt", "yuv420p", f / "media" / "v.mp4"])
        for s, name in (("c001", "p0.png"), ("c002", "v.mp4"), ("c003", "p1.png")):
            tool("media/search.py", "register", f, s, "media/" + name, "--origin", "own")
        tool("media/search.py", "status", f)
        tool("edit/assemble.py", f, "--check")
        tool("edit/assemble.py", f)
        tool("edit/captions.py", f)
        speech(f / "music.wav", [12])
        common.write_json(f / "sound.json", {"music": [{"file": "music.wav", "start_s": 0}], "effects": [{"file": "music.wav", "start_s": 3, "length_s": .5}]})
        tool("sound/mix.py", f)
        self.finished(f, common.media_info(f / "render" / "final.mp4")["dur"])
        self.assertIn("kettle", (f / "render" / "final.srt").read_text(encoding="utf-8"))
        self.assertIn("KETTLE", (f / "render" / "captions.ass").read_text(encoding="utf-8-sig"))

    def test_footage_keeps_sound_and_sync(self):
        f = make(self.base / "002-footage", format=ANY, origin="footage", visual="media", aspect="16:9", voice="original", seconds=6)
        (f / "footage").mkdir()
        # the picture turns white at second 6, together with the tone
        common.run_ffmpeg(["-y", "-f", "lavfi", "-i", "color=black:s=1280x720:d=12:r=25", "-f", "lavfi", "-i", "sine=440:d=12", "-vf", "drawbox=c=white:t=fill:enable='gte(t,6)'",
                           "-af", "volume=0:enable='lt(t,6)'", "-pix_fmt", "yuv420p", "-c:a", "aac", f / "footage" / "a.mp4"])
        self.assertRegex(tool("footage/cut.py", "map", f / "footage" / "a.mp4")[1], r"6\.0\d to +12\.0")
        common.write_json(f / "cuts.json", [{"file": "footage/a.mp4", "from_s": 5, "to_s": 8, "beat": "hook", "said": "Now it begins."}, {"file": "footage/a.mp4", "from_s": 9, "to_s": 12, "beat": "end"}])
        tool("footage/cut.py", "apply", f)
        tool("script/check.py", f)
        tool("edit/assemble.py", f)
        tool("sound/mix.py", f)
        self.finished(f, 6)
        log = common.run_ffmpeg(["-i", f / "render" / "publish.mp4", "-vf", "blackdetect=d=0.5", "-af", "silencedetect=n=-40dB:d=0.5", "-f", "null", "-"])[1]
        black, quiet = float(re.search(r"black_end:([\d.]+)", log)[1]), float(re.search(r"silence_end: ([\d.]+)", log)[1])
        self.assertAlmostEqual(black, 1, delta=.08)
        self.assertAlmostEqual(quiet, 1, delta=.08)

    def test_animation_16x9(self):
        self.animation("16:9")

    def test_animation_9x16(self):
        self.animation("9:16")

    def test_animation_1x1(self):
        self.animation("1:1")

    def test_animation_4x5_whole_video(self):
        self.animation("4:5")

    def animation(self, aspect):
        f = make(self.base / ("003-" + aspect.replace(":", "x")), format=ANY, origin="script", visual="mixed", voice="recorded", seconds=6, aspect=aspect)
        text = ["Açúcar melts, slowly.", "Then you wait."]
        common.write_json(f / "cue_sheet.json", [{"scene": "c%03d" % (i + 1), "beat": "x", "narration": n, "media_type": "animation", "visual": "x", "action": "x"} for i, n in enumerate(text)])
        (f / "narration.txt").write_text("\n\n".join(text), encoding="utf-8")
        speech(f / "take.wav", [2, .6, 1.6])
        tool("voice/narrator.py", f, "--import", f / "take.wav")
        (f / "media").mkdir()
        common.run_ffmpeg(["-y", "-f", "lavfi", "-i", "testsrc2=s=640x480:d=1:r=25", "-pix_fmt", "yuv420p", f / "media" / "v.mp4"])
        (f / "scenes.js").write_text("""S('c001', [0, (t, d, q) => { background(); big('A', W / 2, H / 2, 200, t - q('melts')) }]);
S('c002', [0, (t, d) => { clip('v.mp4', t, d); framed('v.mp4', W / 2, H / 2, W * .5, H * .3, t, { style: 'phone' }); lowerThird('Name', 'Role', t); focusRing(200, 200, 60, t); cursor(300, 300, t, .5) }, 'left']);""", encoding="utf-8")
        tool("animation/animate.py", f, "--sample", 1, 3)
        self.assertTrue((f / "render" / "sample.png").is_file())
        if aspect == "4:5":
            tool("animation/animate.py", f)
            tool("sound/mix.py", f)
            self.finished(f, common.media_info(f / "render" / "final.mp4")["dur"])
            (f / "scenes.js").write_text("S('c001', [0, () => { background('nope') }]); S('c002', [0, () => {}])", encoding="utf-8")
            code, log = tool("animation/animate.py", f, "--sample", 1, ok=False)
            self.assertTrue(code and "unknown tone" in log, log)

    def test_every_drawing_function_runs(self):
        f = make(self.base / "004-all", format=ANY, origin="script", visual="animated", aspect="16:9", voice="none", seconds=6)
        common.write_json(f / "cue_sheet.json", [{"scene": "c001", "beat": "x", "media_type": "animation", "visual": "x", "action": "x", "seconds": 6}])
        tool("voice/narrator.py", f, "--silent")
        calls = ["quote('Text here', 'Author', t)", "code('a = 1\\nprint(a)', W / 2, 300, 700, t, { mark: 1 })", "list(['one', 'two'], 100, 500, 600, t, { check: true })", "list(['one', 'two'], 900, 500, 600, t, { current: 1 })",
                 "arrow(100, 100, 300, 200, 1)", "cross(400, 100, 30, t)", "check(500, 100, 30, t)", "waves(600, 100, 10, 80, t)", "clock(800, 120, 80, 3.5, t)", "calendar(1000, 200, .4, 'MAY', t)", "gauge(1250, 160, 100, .7, t)",
                 "bulb(1450, 120, 40, 1)", "person(1650, 200, .8, t)", "route([[100, 900, 'A'], [500, 800, 'B'], [900, 950, 'C']], t / 2)", "glow(1700, 800, 100, COLOR.accent)", "tag('tag', 1500, 700, t)"]
        (f / "scenes.js").write_text("S('c001', [0, (t, d) => { background('alert', t); %s }], [4, (t) => { background('plain', t) }, 'fade'])" % "; ".join(calls), encoding="utf-8")
        tool("animation/animate.py", f, "--sample", 2, 4.1, 5, "--out", self.base / "all.png")

    def test_thumbnails(self):
        from PIL import Image
        for i, c in enumerate(("navy", "red")):
            Image.new("RGB", (1500, 900), c).save(self.base / ("%d.png" % i))
        tool("thumbnail/thumb.py", self.base / "0.png", self.base / "a.jpg", "--text", "SAVE|NOW", "--pos", "left", "--highlight", "NOW", "--arrow", "500,300,700,350")
        tool("thumbnail/grid.py", self.base / "b.jpg", "--items", "%s=One|%s=Two" % (self.base / "0.png", self.base / "1.png"), "--columns", 2, "--rows", 1)
        for n in "ab":
            with Image.open(self.base / (n + ".jpg")) as im:
                self.assertEqual(im.size, (1280, 720))

    def test_derived_team_works_alone(self):
        new = self.base / "cooking-team"
        tool("derive.py", new, "--formats", "tutorial,short")
        names = {p.relative_to(new).as_posix() for p in new.rglob("*")}
        self.assertFalse([n for n in names if re.match(r"(videos|results|library|topics|channel\.md|keys/.*\.txt)", n)])
        r = subprocess.run([sys.executable, str(new / "tests" / "run.py")], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        self.assertEqual(r.returncode, 0, r.stdout.decode("utf-8", "replace")[-1500:])


if __name__ == "__main__":
    unittest.main(argv=[a for a in sys.argv if a != "--video"], verbosity=2)
