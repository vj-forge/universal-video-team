# -*- coding: utf-8 -*-
"""Searches, downloads and catalogs free media for each scene, always with its license.

  python tools/media/search.py find videos/001-name c001 "solar panel roof" --type video
  python tools/media/search.py get videos/001-name c001 3 5
  python tools/media/search.py frames videos/001-name/media/c001_a.mp4
  python tools/media/search.py register videos/001-name c014 media/ai/c014.png --origin ai
  python tools/media/search.py status videos/001-name

Sources: the team library and Wikimedia (no key), NASA (no key, only with --sources nasa), Pexels and Pixabay (free key in keys/).
"""
import argparse, html, re, shutil, sys, time, urllib.error, urllib.parse
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import IMAGE_EXT, TEAM, VIDEO_EXT, api_key, die, download, http_json, load_project, media_info, read_json, run_ffmpeg, write_json

LIBRARY = TEAM / "library"
FREE = re.compile(r"^(cc0|cc[- ]by([- ]sa)?([- ]\d.*)?|public domain|pd\b.*)$", re.I)


def clean(t):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t or ""))).strip()


def query(d):
    return urllib.parse.urlencode(d)


def big_enough(w, h, size):
    """Covers the frame without growing more than about 10%."""
    return bool(w and h) and max(size[0] / w, size[1] / h) <= 1.1


# ---------------------------------------------------------------- sources
def nasa(term, kind, n, size):
    r = http_json("https://images-api.nasa.gov/search?" + query({"q": term, "media_type": kind, "page_size": n}))
    for it in r["collection"]["items"][:n]:
        d = it["data"][0]
        owner = clean(d.get("secondary_creator") or d.get("photographer") or "")
        third = re.search(r"©|copyright|getty|spacex|all rights", " ".join([d.get("description") or "", owner]), re.I)
        yield {"origin": "nasa", "id": d["nasa_id"], "title": d.get("title", ""), "type": kind, "file_url": None,
               "preview": next((l["href"] for l in it.get("links", []) if l.get("render") == "image"), ""),
               "url": "https://images.nasa.gov/details/" + urllib.parse.quote(d["nasa_id"]), "author": "NASA" + (" / " + owner if owner else ""),
               "license": "NASA media (no logo, no suggestion of endorsement)", "risk": "medium" if third else "low"}


def nasa_file(nid, kind):
    r = http_json("https://images-api.nasa.gov/asset/" + urllib.parse.quote(nid))
    ext = VIDEO_EXT if kind == "video" else {".jpg", ".jpeg", ".png"}
    links = [i["href"].replace("http://", "https://") for i in r["collection"]["items"]]
    links = [l for l in links if Path(urllib.parse.urlsplit(l).path).suffix.lower() in ext]
    for mark in ("~large", "~orig", "~medium", ""):          # ~large is enough for 1080p; an ~orig video may have many GB
        for l in links:
            if mark in l:
                return l
    raise ValueError("NASA offers no usable file")


def wiki_json(url):
    """Wikimedia limits requests in a row: wait what it asks and try again, instead of saying that nothing exists."""
    for wait in (5, 15, 30, None):
        try:
            r = http_json(url)
            if "error" not in r:
                return r
            reason = r["error"].get("info", "error")
        except urllib.error.HTTPError as e:
            if e.code not in (429, 503):
                raise
            reason, asked = "too many requests", e.headers.get("Retry-After", "")
            if wait and asked.isdigit():
                wait = min(60, max(wait, int(asked)))
        if wait is None:
            raise ValueError("Wikimedia is busy (%s). Wait a few minutes." % reason)
        print("Wikimedia asked to wait %d s (%s)" % (wait, reason), flush=True)
        time.sleep(wait)


def wikimedia(term, kind, n, size):
    r = wiki_json("https://commons.wikimedia.org/w/api.php?" + query({
        "action": "query", "format": "json", "generator": "search", "gsrnamespace": 6, "gsrlimit": n * 3,
        "gsrsearch": ("filetype:video " if kind == "video" else "filetype:bitmap filew:>%d " % (size[0] - 1)) + term,
        "prop": "imageinfo", "iiprop": "url|size|mime|extmetadata", "iiurlwidth": 480}))
    count = 0
    for p in sorted((r.get("query") or {}).get("pages", {}).values(), key=lambda p: p.get("index", 0)):
        i = (p.get("imageinfo") or [{}])[0]
        m = {k: clean(str(v.get("value", ""))) for k, v in (i.get("extmetadata") or {}).items()}
        name = m.get("LicenseShortName", "")
        if not i.get("url") or not FREE.match(name) or (kind == "image" and not big_enough(i.get("width"), i.get("height"), size)):
            continue
        yield {"origin": "wikimedia", "id": str(p["pageid"]), "title": p["title"].replace("File:", ""), "type": kind,
               "preview": i.get("thumburl", ""), "url": i.get("descriptionurl", ""), "file_url": i["url"], "author": m.get("Artist", "")[:120],
               "license": name, "license_url": m.get("LicenseUrl", ""), "risk": "low"}
        count += 1
        if count == n:
            return


def pexels(term, kind, n, size):
    key, (W, H) = api_key("pexels"), size
    if not key:
        return
    r = http_json("https://api.pexels.com/v1/" + ("videos/search?" if kind == "video" else "search?") + query(
        {"query": term, "per_page": n, "orientation": "landscape" if W > H else "portrait" if H > W else "square"}), {"Authorization": key})
    for v in r.get("videos" if kind == "video" else "photos", []):
        if kind == "video":
            fs = [f for f in v["video_files"] if big_enough(f.get("width"), f.get("height"), size) and f.get("file_type") == "video/mp4"]
            if not fs:
                continue
            link, preview, author = min(fs, key=lambda f: f["width"])["link"], v.get("image", ""), v["user"]["name"]
        else:
            link, preview, author = v["src"]["original"], v["src"]["medium"], v["photographer"]
        yield {"origin": "pexels", "id": str(v["id"]), "title": v.get("alt") or v["url"].rstrip("/").split("/")[-1], "type": kind, "preview": preview,
               "url": v["url"], "file_url": link, "author": author, "license": "Pexels License", "risk": "low", "duration_s": v.get("duration")}


def pixabay(term, kind, n, size):
    key = api_key("pixabay")
    if not key or kind != "video":      # through the API, Pixabay pictures come in 1280 px: too small
        return
    r = http_json("https://pixabay.com/api/videos/?" + query({"key": key, "q": term[:100], "per_page": max(3, n)}))
    for v in r.get("hits", [])[:n]:
        f = next((x for x in (v["videos"].get(s, {}) for s in ("medium", "large")) if x.get("url") and big_enough(x.get("width"), x.get("height"), size)), None)
        if f:
            yield {"origin": "pixabay", "id": str(v["id"]), "title": v.get("tags", ""), "type": kind, "url": v["pageURL"], "preview": f.get("thumbnail", ""),
                   "file_url": f["url"], "author": v.get("user", ""), "license": "Pixabay Content License", "risk": "low", "duration_s": v.get("duration")}


SOURCES = {"nasa": nasa, "wikimedia": wikimedia, "pexels": pexels, "pixabay": pixabay}


def from_library(term, kind, n, video):
    ps, found = set(re.findall(r"\w{3,}", term.lower())), []
    for a in read_json(LIBRARY / "index.json", []):
        s = len(ps & set(re.findall(r"\w{3,}", (a["title"] + " " + " ".join(a["terms"])).lower())))
        if s and a["type"] == kind and s * 2 >= len(ps) and video not in a["used_in"]:
            found.append((len(a["used_in"]), -s, a))
    for _, _, a in sorted(found, key=lambda x: x[:2])[:n]:
        yield {**a, "library": True, "title": a["title"] + " [library, used %dx]" % len(a["used_in"])}


# ---------------------------------------------------------------- pictures to look at
def sheet(files, labels, out, cols=4, w=360):
    from PIL import Image, ImageDraw, ImageFont
    h = round(w * 9 / 16)
    f = Image.new("RGB", (cols * w, -(-len(files) // cols) * (h + 26)), "#111")
    d, font = ImageDraw.Draw(f), ImageFont.load_default(15)
    for i, (a, r) in enumerate(zip(files, labels)):
        x, y = i % cols * w, i // cols * (h + 26)
        try:
            im = Image.open(a).convert("RGB")
            im.thumbnail((w - 6, h))
            f.paste(im, (x + (w - im.width) // 2, y))
        except Exception:
            d.text((x + 10, y + h // 2), "no preview", fill="#888", font=font)
        d.text((x + 6, y + h + 4), r[:46], fill="white", font=font)
    f.save(out, quality=88)


def one_frame(src, out, t=0):
    run_ffmpeg(["-y", "-ss", t, "-i", src, "-frames:v", 1, "-vf", "scale=480:-2", out])


# ---------------------------------------------------------------- commands
def find(a):
    folder = Path(a.folder)
    size, box = load_project(folder)["size"], folder / "media" / "_candidates" / a.scene
    found = list(from_library(a.terms, a.type, 3, folder.resolve().name))
    for name in a.sources.split(","):
        if name not in SOURCES:
            die("Unknown source %s. Use: %s" % (name, ", ".join(SOURCES)))
        try:
            found += list(SOURCES[name](a.terms, a.type, a.max, size))
        except Exception as e:
            print("Note: %s failed: %s" % (name, e))
    used, unique = {(m.get("origin"), str(m.get("id"))) for m in read_json(folder / "media_manifest.json", [])}, {}
    for c in found:
        k = (c["origin"], str(c["id"]))
        if k not in used:
            unique.setdefault(k, c)
    missing = [n for n in ("pexels", "pixabay") if n in a.sources and not api_key(n)]
    if missing:
        print("No key for %s (optional): skipped." % " and ".join(missing))
    if not unique:
        die("Nothing found. Try simpler terms in English, or the other --type.")
    box.mkdir(parents=True, exist_ok=True)
    for old in box.iterdir():
        old.unlink()
    items, files = list(unique.values()), []
    for i, c in enumerate(items, 1):
        c["n"], c["terms_used"] = i, a.terms
        p = box / ("%02d.jpg" % i)
        try:
            if c.get("library"):
                one_frame(LIBRARY / c["file"], p)
            elif c["preview"]:
                download(c["preview"], p, 15)
        except Exception:
            pass
        files.append(p)
        print("%2d  %-9s %-6s %s%s" % (i, c["origin"], c["risk"], c["title"][:80], " (%ss)" % c["duration_s"] if c.get("duration_s") else ""))
    write_json(box / "list.json", items)
    sheet(files, ["%d %s" % (c["n"], c["title"]) for c in items], box / "sheet.jpg")
    print("\nLook at %s and download with: get %s %s <numbers>" % (box / "sheet.jpg", a.folder, a.scene))


def note(folder, rec):
    m = [x for x in read_json(folder / "media_manifest.json", []) if x["file"] != rec["file"]] + [rec]
    m.sort(key=lambda x: (x["scene"], x["file"]))
    write_json(folder / "media_manifest.json", m)
    ls = [clean("%s, by %s (%s) %s %s" % (x.get("title") or "Media", x["author"], x["license"], x.get("license_url", ""), x["url"]))
          for x in m if x.get("author") and x["origin"] not in ("ai", "own")]
    (folder / "credits.txt").write_text("\n".join(dict.fromkeys(ls)) + "\n", encoding="utf-8")


def warn_size(path, size):
    i = media_info(path)
    if i["w"] and not big_enough(i["w"], i["h"], size):
        print("Note: %s has %dx%d; it will look soft in %dx%d." % (path.name, i["w"], i["h"], *size))
    return i


def fetch(c, index):
    """Brings a candidate to the library. Returns (file, library record)."""
    if c.get("library"):
        return LIBRARY / c["file"], next(x for x in index if x["file"] == c["file"])
    url = c["file_url"] or nasa_file(c["id"], c["type"])
    ext = Path(urllib.parse.urlsplit(url).path).suffix.lower() or (".mp4" if c["type"] == "video" else ".jpg")
    if ext not in VIDEO_EXT | IMAGE_EXT:
        raise ValueError("unexpected file type " + ext)
    src = LIBRARY / c["type"] / (re.sub(r"[^\w-]+", "_", "%s_%s" % (c["origin"], c["id"]))[:80] + ext)
    if not src.is_file():
        download(url, src)
    if not media_info(src)["w"]:
        src.unlink()
        raise ValueError("the downloaded file is not valid media")
    rel = src.relative_to(LIBRARY).as_posix()
    rec = next((x for x in index if x["file"] == rel), None)
    if not rec:
        rec = {k: c.get(k, "") for k in ("origin", "id", "title", "url", "author", "license", "license_url", "risk", "type")}
        rec.update(file=rel, terms=[], used_in=[])
        index.append(rec)
    return src, rec


def get(a):
    folder, failed = Path(a.folder), False
    size = load_project(folder)["size"]
    items = {c["n"]: c for c in read_json(folder / "media" / "_candidates" / a.scene / "list.json", [])}
    if not items:
        die("Search first for scene " + a.scene)
    index = read_json(LIBRARY / "index.json", [])
    for n in a.numbers:
        if n not in items:
            print("Note: there is no number %d." % n)
            failed = True
            continue
        c = items[n]
        try:
            src, rec = fetch(c, index)
        except Exception as e:
            print("Note: could not get %d (%s)." % (n, e))
            failed = True
            continue
        for k, v in (("terms", c["terms_used"]), ("used_in", folder.resolve().name)):
            if v not in rec[k]:
                rec[k].append(v)
        write_json(LIBRARY / "index.json", index)
        taken = {p.stem for p in (folder / "media").glob(a.scene + "_*")}
        letter = next((l for l in "abcdefghijklmnopqrstuvwxyz" if a.scene + "_" + l not in taken), None) or die("Too much media in " + a.scene)
        target = folder / "media" / (a.scene + "_" + letter + src.suffix)
        shutil.copyfile(src, target)
        i = warn_size(target, size)
        note(folder, {"scene": a.scene, "file": "media/" + target.name, **{k: rec.get(k, "") for k in ("origin", "id", "title", "url", "license", "license_url", "author", "risk")},
                      "adjust": {}, "notes": ""})
        print("ok  media/%s  %dx%d%s" % (target.name, i["w"], i["h"], "  %.0f s" % i["dur"] if target.suffix in VIDEO_EXT else ""))
        if target.suffix in VIDEO_EXT and i["dur"] > 15:
            print("    long video: run 'frames' and write adjust.start_s in the manifest")
    sys.exit(1 if failed else 0)


def frames(a):
    path = Path(a.file)
    d = media_info(path)["dur"] if path.is_file() else 0
    if not d:
        die("Could not read the video.")
    box = path.parent / "_frames"
    box.mkdir(exist_ok=True)
    files, labels = [], []
    for i in range(16):
        t = d * (i + .5) / 16
        p = box / ("%s_%02d.jpg" % (path.stem, i))
        one_frame(path, p, "%.2f" % t)
        files.append(p)
        labels.append("%.1f s" % t)
    sheet(files, labels, box / (path.stem + ".jpg"))
    for p in files:
        p.unlink(missing_ok=True)
    print("Look at %s and choose the first second (adjust.start_s)." % (box / (path.stem + ".jpg")))


def register(a):
    folder = Path(a.folder).resolve()
    path = (folder / a.file).resolve()
    if not path.is_file() or folder not in path.parents:
        die("%s must be inside the folder of the video" % a.file)
    warn_size(path, load_project(folder)["size"])
    note(folder, {"scene": a.scene, "file": path.relative_to(folder).as_posix(), "origin": a.origin, "id": "", "title": a.title, "url": a.url,
                  "license": a.license or {"ai": "AI generated", "own": "made by the owner"}.get(a.origin, "no license (risk)"),
                  "author": a.author, "risk": a.risk or ("low" if a.origin in ("ai", "own") else "high"), "adjust": {}, "notes": ""})
    print("Registered.")


def status(a):
    folder = Path(a.folder)
    cue = read_json(folder / "cue_sheet.json")
    if cue is None:
        die("cue_sheet.json is missing.")
    man, missing = read_json(folder / "media_manifest.json", []), 0
    for c in cue:
        if c.get("media_type") != "animation" and not any(m["scene"] == c["scene"] and (folder / m["file"]).is_file() for m in man):
            missing += 1
            print("%s: nothing yet  [%s] %s" % (c["scene"], c.get("media_type"), c.get("visual", "")[:70]))
    risky = [m for m in man if m["risk"] != "low"]
    print("\n%d scenes, %d without media. %d files, %d with medium or high risk." % (len(cue), missing, len(man), len(risky)))
    for m in risky:
        print("  risk %s: %s %s" % (m["risk"], m["file"], m["url"]))
    sys.exit(1 if missing else 0)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="cmd", required=True)
    b = s.add_parser("find"); b.add_argument("folder"); b.add_argument("scene"); b.add_argument("terms")
    b.add_argument("--type", choices=["image", "video"], default="image")
    b.add_argument("--sources", default="wikimedia,pexels,pixabay"); b.add_argument("--max", type=int, default=6); b.set_defaults(f=find)
    b = s.add_parser("get"); b.add_argument("folder"); b.add_argument("scene"); b.add_argument("numbers", type=int, nargs="+"); b.set_defaults(f=get)
    b = s.add_parser("frames"); b.add_argument("file"); b.set_defaults(f=frames)
    b = s.add_parser("register"); b.add_argument("folder"); b.add_argument("scene"); b.add_argument("file")
    b.add_argument("--origin", required=True, choices=["ai", "own", "web", "other"])
    for o in ("url", "title", "author", "license"):
        b.add_argument("--" + o, default="")
    b.add_argument("--risk", choices=["low", "medium", "high"]); b.set_defaults(f=register)
    b = s.add_parser("status"); b.add_argument("folder"); b.set_defaults(f=status)
    a = p.parse_args()
    if not re.fullmatch(r"c\d{3}", getattr(a, "scene", "c000")):
        die("The scene must look like c001")
    a.f(a)


if __name__ == "__main__":
    main()
