# -*- coding: utf-8 -*-
"""Shared helpers. Every tool reads the channel, the format card and the project through this file."""
import json, os, re, shutil, subprocess, sys, urllib.parse, urllib.request
from pathlib import Path

TEAM = Path(__file__).resolve().parent.parent
USER_AGENT = "UniversalVideoTeam/1.0 (Python urllib)"
FPS = 30
SIZES = {"16:9": (1920, 1080), "9:16": (1080, 1920), "1:1": (1080, 1080), "4:5": (1080, 1350)}
VIDEO_EXT = {".mp4", ".mov", ".webm", ".m4v", ".mkv", ".ogv"}
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff"}
ANTON_URL = "https://raw.githubusercontent.com/google/fonts/main/ofl/anton/Anton-Regular.ttf"

for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")


def die(msg):
    print("ERROR:", msg, file=sys.stderr)
    sys.exit(1)


# ---------------------------------------------------------------- files
def read_text(path):
    return Path(path).read_text(encoding="utf-8-sig")


def read_json(path, default=None):
    path = Path(path)
    if not path.is_file():
        return default
    try:
        return json.loads(read_text(path))
    except ValueError as e:
        die("%s is not valid JSON: %s" % (path.name, e))


def write_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def paragraphs(text):
    text = text.replace("\r\n", "\n").strip("\ufeff\n ")
    return [" ".join(p.split()) for p in re.split(r"\n\s*\n", text) if p.strip()]


def count_words(text):
    return len(re.findall(r"\w+(?:[-.,'’]\w+)*", text))


# ---------------------------------------------------------------- channel, format, project
CHANNEL_DEFAULTS = {
    "channel": "My channel", "language": "en", "default_format": "explainer",
    "voice_mode": "gemini", "voice": "", "voice_style": "clear, warm, natural pace",
    "voice_model": "gemini-3.8-flash-tts", "words_per_minute": "145",
    "color_background": "#0e1117", "color_primary": "#2f6bff", "color_secondary": "#7a3cff",
    "color_accent": "#ffc64a", "color_text": "#ffffff", "font": "", "packs": "",
    "search_languages": "en", "search_terms": "",
}


def read_settings(text):
    """Collects '- key: value' lines. Everything else in the file is prose for the agents."""
    return {m[1]: m[2].strip() for m in re.finditer(r"(?m)^- ([a-z_]+):[ \t]*(.*)$", text)}


def channel():
    for name in ("channel.md", "channel.example.md"):
        if (TEAM / name).is_file():
            found = read_settings(read_text(TEAM / name))
            return {**CHANNEL_DEFAULTS, **{k: v for k, v in found.items() if v}}
    return dict(CHANNEL_DEFAULTS)


def format_names():
    return sorted(p.stem for p in (TEAM / "formats").glob("*.md") if not p.stem.startswith("_"))


def load_format(name):
    path = TEAM / "formats" / (str(name) + ".md")
    if not re.fullmatch(r"[a-z0-9-]+", str(name)) or not path.is_file():
        die("Unknown format '%s'. Available: %s" % (name, ", ".join(format_names())))
    m = re.match(r"---\n(.*?)\n---\n", read_text(path).replace("\r\n", "\n"), re.S)
    if not m:
        die("%s has no header between --- lines." % path.name)
    card = {}
    for line in m[1].splitlines():
        k, _, v = line.partition(":")
        v = v.strip()
        card[k.strip()] = int(v) if re.fullmatch(r"-?\d+", v) else v
    return card


def load_project(folder):
    """project.json over the defaults of its format card. 'size' is (width, height)."""
    raw = read_json(Path(folder) / "project.json")
    if raw is None:
        die("%s has no project.json. Create it with: python tools/project.py new <name> --format <format>" % folder)
    card = load_format(raw.get("format"))
    p = {**card, **raw, "card": card}
    if p["aspect"] not in SIZES:
        die("Unknown aspect %s. Use: %s" % (p["aspect"], ", ".join(SIZES)))
    p["size"] = SIZES[p["aspect"]]
    return p


def theme():
    c = channel()
    t = {k: c["color_" + k].lower() for k in ("background", "primary", "secondary", "accent", "text")}
    for k, v in t.items():
        if not re.fullmatch(r"#[0-9a-f]{6}", v):
            die("color_%s in channel.md must look like #1a2b3c, not %s" % (k, v))
    t["font"] = c["font"].replace('"', "")
    return t


def packs():
    out = []
    for name in filter(None, re.split(r"[,\s]+", channel()["packs"])):
        path = TEAM / "tools" / "animation" / "packs" / (name + ".js")
        if not re.fullmatch(r"[a-z0-9-]+", name) or not path.is_file():
            die("Pack '%s' (channel.md) not found in tools/animation/packs/" % name)
        out.append(path)
    return out


def api_key(name):
    """Environment variable NAME_API_KEY, or keys/<name>.txt (ignored by git)."""
    v = os.environ.get(name.upper() + "_API_KEY", "").strip()
    path = TEAM / "keys" / (name.lower() + ".txt")
    return v or (read_text(path).strip() if path.is_file() else "")


# ---------------------------------------------------------------- ffmpeg
def ffmpeg():
    found = shutil.which("ffmpeg")
    if found:
        return found
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        die("ffmpeg not found. Run: pip install -r requirements.txt")


def run_ffmpeg(args, cwd=None):
    r = subprocess.run([ffmpeg(), "-hide_banner", "-nostdin"] + [str(a) for a in args], cwd=cwd,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return r.returncode, (r.stdout + r.stderr).decode("utf-8", "replace")


def open_ffmpeg(args, **k):
    return subprocess.Popen([ffmpeg(), "-hide_banner", "-nostdin"] + [str(a) for a in args],
                            stderr=subprocess.DEVNULL, **k)


def media_info(path):
    """Duration, width, height, fps and whether there is sound, read by ffmpeg itself."""
    _, t = run_ffmpeg(["-i", path])
    d = re.search(r"Duration: (\d+):(\d+):([\d.]+)", t)
    v = re.search(r"Video:.*?\b(\d{2,5})x(\d{2,5})\b", t)
    f = re.search(r"([\d.]+) fps", t)
    return {"dur": int(d[1]) * 3600 + int(d[2]) * 60 + float(d[3]) if d else 0.0,
            "w": int(v[1]) if v else 0, "h": int(v[2]) if v else 0,
            "fps": float(f[1]) if f else 0.0, "audio": "Audio:" in t}


# ---------------------------------------------------------------- web
def http(url, headers=None, timeout=40):
    url = urllib.parse.quote(url, safe=":/?&=%#+,;@!$'()*~[]")     # some APIs return URLs with spaces
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, **(headers or {})})
    return urllib.request.urlopen(req, timeout=timeout)


def http_json(url, headers=None):
    with http(url, headers) as r:
        return json.loads(r.read())


def download(url, target, limit_mb=400):
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp, total = target.with_name(target.name + ".part"), 0
    try:
        with http(url, timeout=120) as r, open(tmp, "wb") as f:
            while True:
                b = r.read(1 << 20)
                if not b:
                    break
                total += len(b)
                if total > limit_mb << 20:
                    raise ValueError("file larger than %d MB" % limit_mb)
                f.write(b)
        os.replace(tmp, target)
    finally:
        if tmp.exists():
            tmp.unlink()
    return target


def display_font():
    """Anton (SIL Open Font License), downloaded on first use. Falls back to a bold system font."""
    path = TEAM / "tools" / "fonts" / "Anton.ttf"
    if not path.is_file():
        try:
            download(ANTON_URL, path, 5)
        except Exception:
            for f in ("C:/Windows/Fonts/impact.ttf", "/System/Library/Fonts/Supplemental/Impact.ttf",
                      "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
                if Path(f).is_file():
                    return Path(f)
            die("Could not download the Anton font. Put a bold .ttf at %s" % path)
    return path
