# -*- coding: utf-8 -*-
"""Says if this computer has everything the team uses.   python tools/check_setup.py"""
import importlib, sys
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent / "edit"), str(Path(__file__).resolve().parent / "animation")]
from common import TEAM, api_key, channel, display_font, ffmpeg, format_names, http_json, load_format, packs, run_ffmpeg, theme


def main():
    missing = 0

    def line(ok, name, help="", optional=False):
        nonlocal missing
        print("%-9s %s%s" % ("ok" if ok else "optional" if optional else "MISSING", name, "" if ok else "  ->  " + help))
        missing += not ok and not optional

    def attempt(name, f, help="", optional=False):
        try:
            line(f() is not False, name, help, optional)
        except (Exception, SystemExit) as e:
            line(False, name, help or str(e), optional)
    line(sys.version_info >= (3, 9), "Python %d.%d" % sys.version_info[:2], "install Python 3.10 or newer")
    for mod, pkg in (("PIL", "pillow"), ("numpy", "numpy"), ("cv2", "opencv-python-headless"), ("yt_dlp", "yt-dlp")):
        attempt(pkg, lambda: bool(importlib.import_module(mod)), "pip install -r requirements.txt")
    attempt("ffmpeg", lambda: bool(ffmpeg()), "pip install -r requirements.txt")
    attempt("ffmpeg with captions (libass)", lambda: " ass " in run_ffmpeg(["-filters"])[1], "install a full ffmpeg")
    attempt("ffmpeg with H.264", lambda: "libx264" in run_ffmpeg(["-encoders"])[1], "install a full ffmpeg")

    def find_browser():
        import animate
        return bool(animate.browser())
    attempt("Edge, Chrome or Chromium (animation)", find_browser, "install one, or set BROWSER_PATH")
    attempt("caption font", lambda: bool(display_font()))
    attempt("format cards (%d)" % len(format_names()), lambda: all(load_format(f) for f in format_names()))
    attempt("colors and packs of the channel", lambda: bool(theme()) and packs() is not None)
    line((TEAM / "channel.md").is_file(), "channel.md", "run /setup in Claude Code (until then the example is used)", True)
    line(bool(api_key("gemini")), "Gemini key (AI voice)", "keys/gemini.txt or GEMINI_API_KEY. Without it, use your own voice or no voice", channel()["voice_mode"] != "gemini" or not (TEAM / "channel.md").is_file())
    for n, u in (("pexels", "pexels.com/api"), ("pixabay", "pixabay.com/api/docs")):
        line(bool(api_key(n)), n + " key (more free media)", "free at %s; save it in keys/%s.txt" % (u, n), True)
    attempt("access to Wikimedia", lambda: bool(http_json("https://commons.wikimedia.org/w/api.php?action=query&meta=siteinfo&format=json")), "check the internet", True)
    print("\nEverything ready." if not missing else "\n%d item(s) to solve." % missing)
    sys.exit(1 if missing else 0)


if __name__ == "__main__":
    main()
