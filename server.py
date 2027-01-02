"""MoonGen with local FLUX.2 Klein: mix, restyle, style sweeps, turnarounds, poses and expressions.

Run .\\run.ps1 in PowerShell or ./run.sh in Bash, then open http://127.0.0.1:8795
Images and their recipes are kept in out/ (log.jsonl has the family tree, rounds.jsonl what each round asked for).
The history keeps the newest pictures (100 unless changed on the page); saved ones stay in gallery/ for good.
"""
import contextlib
import io
import itertools
import json
import os
import queue
import random
import re
import shutil
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

VERSION = "0.2.0"


def option(name, default=None):
    # Existing launchers and saved environments can keep their old names.
    return os.environ.get("MOONGEN_" + name, os.environ.get("BREED_" + name, default))


PORT = int(option("PORT", 8795))
SIZE = 512
TOKENS = 256          # prompt padding; the default 512 is slower on the CPU
HERE = Path(__file__).resolve().parent
HOME = Path(os.environ.get("MOONGEN_HOME") or HERE).resolve()
DESKTOP = os.environ.get("MOONGEN_DESKTOP") == "1"
CPU = bool(option("CPU", (Path(sys.prefix) / "moongen-cpu").is_file()))
DEVICE = "cpu" if CPU else "cuda"
OUT = HOME / "out"
PHOTOS = OUT / "photos"
PHOTOS.mkdir(parents=True, exist_ok=True)

# Mutation genes. This is where the "surprise" comes from: edit freely.
GENES = {
    "material": ["carved from cracked jade", "woven from wicker and dried flowers", "made of folded paper",
                 "made of stained glass", "built from rusted clockwork", "formed from curling smoke",
                 "knitted from thick wool", "cast in liquid chrome", "grown from coral and barnacles",
                 "made of melting candle wax", "stitched from old maps", "shaped from river stones and moss"],
    "medium": ["a 1970s sci-fi paperback cover", "a woodblock print", "a faded polaroid", "a medieval manuscript illustration",
               "a charcoal sketch with one bright colour", "a claymation film still", "a botanical plate",
               "a risograph poster in two inks", "a thick impasto oil painting", "an infrared photograph",
               "a Soviet-era matchbox label", "a macro photograph of a tiny diorama"],
    "light": ["lit only by fireflies", "in the green light before a storm", "backlit by a burning sunset",
              "under a single bare bulb", "in deep underwater light", "in hard noon sun with black shadows",
              "glowing from the inside", "in cold blue moonlight through fog"],
    "place": ["in a flooded cathedral", "on a salt flat that mirrors the sky", "inside a teacup", "in an abandoned shopping mall",
              "among giant mushrooms", "on the surface of the moon", "in a field of red poppies", "in a crowded night market",
              "at the bottom of a dry swimming pool", "in a library with no ceiling"],
    "twist": ["enormous, with a village on its back", "with far too many legs", "half dissolved into birds",
              "seen from directly above", "seen from very close up", "as a pair, mirrored", "wearing something ceremonial",
              "with a landscape visible inside its silhouette", "tiny in an enormous empty scene", "unravelling into thread"],
}

# Klein copies the first parent's composition unless told otherwise, so every child gets a new view.
VIEWS = ["seen from behind, looking back over its shoulder", "seen from low on the ground, towering overhead",
         "lying down, curled up", "charging straight at the viewer", "seen from high above", "extreme close-up of the face",
         "small and far away in a wide panorama", "rearing up in mid-motion", "facing the opposite direction in full profile",
         "leaning in from the edge of the frame", "head lowered to the ground", "leaping through the air"]

items = {}            # id -> public record
jobs = queue.Queue()
photos = {}           # Openverse id -> title and credit
searches = {}         # query -> list of ids
state = {"ready": False, "error": None, "v": 0}


PHOTO_HOSTS = {"pixabay.com", "cdn.pixabay.com", "images.pexels.com", "images.unsplash.com", "api.openverse.org",
               "upload.wikimedia.org", "thumb.wikimedia.org"}
# New keys live outside the app. Keep using existing per-installation files in place.
CONFIG = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "moongen"
KEY_FILES = {}
for provider in ("Pexafy", "Pixabay", "Pexels"):
    filename = provider.lower() + ".key"
    candidates = [HOME / filename, CONFIG / filename, CONFIG.parent / "breed" / filename]
    KEY_FILES[provider] = next((p for p in candidates if p.is_file()), CONFIG / filename)
MEMORY = OUT / "photos.json"         # remembered searches, so repeats never cost a request
resting = {}                         # source -> time we may ask it again
search_lock = threading.Lock()
if MEMORY.exists():
    _m = json.loads(MEMORY.read_text())
    photos.update(_m["photos"])
    searches.update(_m["searches"])


class SearchError(Exception):
    pass


class KeyRejected(SearchError):
    pass


def remember():
    tmp = MEMORY.with_suffix(".tmp")
    tmp.write_text(json.dumps({"photos": photos, "searches": searches}))
    tmp.replace(MEMORY)


def key_for(name):
    try:
        return KEY_FILES[name].read_text().strip()
    except (OSError, UnicodeError):
        # Unavailable search credentials must not prevent the Studio from loading.
        return ""


def keyed():
    return [n for n in KEY_FILES if key_for(n)]


def save_pexafy_key(key):
    path = KEY_FILES["Pexafy"]
    if key is None:  # Only an explicit removal clears a saved key.
        path.unlink(missing_ok=True)
        return
    if not isinstance(key, str) or not re.fullmatch(r"[!-~]{1,512}", key.strip()):
        raise ValueError("Paste a single Pexafy key without spaces.")
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    # NamedTemporaryFile is owner-only from creation, even before the atomic rename.
    f = tempfile.NamedTemporaryFile("w", dir=path.parent, suffix=".key", delete=False)
    tmp = Path(f.name)
    try:
        with f:
            f.write(key.strip() + "\n")
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)
    resting.pop("Pexafy", None)


def fetch(url, headers=None):
    if not settings["online"]:
        raise ValueError("Online image search is off.")
    req = urllib.request.Request(url, headers={"User-Agent": f"MoonGen/{VERSION}"})
    for name, value in (headers or {}).items():
        req.add_unredirected_header(name, value)
    with urllib.request.urlopen(req, timeout=12) as res:
        return res.read(20_000_000)


def record(source, key, title, by, licence, url, src):
    return {"id": uuid.uuid5(uuid.NAMESPACE_URL, f"{source}:{key}").hex, "title": title or "untitled", "by": by,
            "license": licence, "url": url, "src": src, "source": source}


def from_pexels(q):
    d = json.loads(fetch("https://api.pexels.com/v1/search?" + urllib.parse.urlencode({"query": q, "per_page": 12}),
                         {"Authorization": key_for("Pexels")}))
    return [record("Pexels", x["id"], x.get("alt"), x.get("photographer"), "Pexels licence", x["url"], x["src"]["large"])
            for x in d["photos"]]


def from_pexafy(q):
    """Pexafy searches several free stock libraries at once, and understands whole sentences."""
    d = json.loads(fetch("https://api.pexafy.com/api/v1/search/photos?" + urllib.parse.urlencode({"q": q, "per_page": 12}),
                         {"x-api-key": key_for("Pexafy")}))
    return [record("Pexafy", x["photo_id"], x.get("alt_description") or x.get("description"), x.get("photographer_full_name")
                   or x.get("photographer_username"), f"{x.get('source') or 'free'} licence, via Pexafy", x.get("source_image_url"),
                   x["urls"].get("small") or x["urls"].get("regular") or x["image_url"]) for x in d.get("data") or []]


def from_pixabay(q):
    d = json.loads(fetch("https://pixabay.com/api/?" + urllib.parse.urlencode(
        {"key": key_for("Pixabay"), "q": q, "per_page": 12, "safesearch": "true"})))
    return [record("Pixabay", x["id"], x.get("tags"), x.get("user"), "Pixabay licence", x["pageURL"], x["webformatURL"])
            for x in d["hits"]]


def from_openverse(q):
    d = json.loads(fetch("https://api.openverse.org/v1/images/?" + urllib.parse.urlencode({"q": q, "page_size": 12})))
    return [record("Openverse", x["id"], x.get("title"), x.get("creator"), x.get("license"), x.get("foreign_landing_url"),
                   f"https://api.openverse.org/v1/images/{x['id']}/thumb/") for x in d["results"]]


def from_wikimedia(q):
    url = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(
        {"action": "query", "format": "json", "generator": "search", "gsrsearch": q + " filetype:bitmap", "gsrnamespace": 6,
         "gsrlimit": 12, "prop": "imageinfo", "iiprop": "url|user", "iiurlwidth": 500})
    for attempt in range(2):          # its search is often briefly "too busy"
        d = json.loads(fetch(url))
        if "error" not in d:
            pages = sorted(d.get("query", {}).get("pages", {}).values(), key=lambda x: x["index"])
            return [record("Wikimedia Commons", x["title"], re.sub(r"^File:|\.\w+$", "", x["title"]), i.get("user"), "see page",
                           i["descriptionurl"], i["thumburl"]) for x in pages for i in x["imageinfo"] if i.get("thumburl")]
        time.sleep(1.5)
    raise SearchError("busy")


LOOKS = ["a clear photograph on a plain background", "a vintage photograph, unusual ornate version",
         "a dramatic outdoor photograph", "a colourful extreme close-up photograph"]
made = {}             # query -> pictures Klein made because no photo source answered


def make_refs(q):
    if not made.get(q):
        done = queue.Queue()
        jobs.put(("refs", q, done))
        made[q] = done.get(timeout=int(option("REF_WAIT", 60)))
        with search_lock:
            photos.update({p["id"]: p for p in made[q]})
            remember()
    return made[q]


def search(q):
    """Real photos if any source answers, otherwise references made on this GPU."""
    q = " ".join(re.findall(r"[\w'-]+", q.lower()))[:80]
    if not settings["online"] or not q:
        return []
    try:
        found = search_photos(q)
    except KeyRejected:
        raise
    except SearchError as e:
        print("photo search:", e, flush=True)
        found = []
    if found or not state["ready"] or not settings["online"]:
        return found
    try:
        return make_refs(q)
    except queue.Empty:
        raise SearchError("Klein is busy. Try again in a moment.")


def search_photos(q):
    q = " ".join(re.findall(r"[\w'-]+", q.lower()))[:80]
    with search_lock:
        known = [photos[i] for i in searches.get(q, [])]
        # Once there's a key, look again for anything remembered from the weaker sources.
        better = [n for n in keyed() if resting.get(n, 0) <= time.time()]
        if not q or (known and (not better or known[0]["source"] in KEY_FILES)):
            return known
        sources = [(n, {"Pexafy": from_pexafy, "Pixabay": from_pixabay, "Pexels": from_pexels}[n]) for n in keyed()]
        sources += [("Openverse", from_openverse), ("Wikimedia Commons", from_wikimedia)]
        answered = False
        for name, ask in sources:
            if resting.get(name, 0) > time.time():
                continue
            try:
                found = ask(q)
                if len(found) < 3 and " " in q:                 # thin: try once more without the first word
                    found = ask(q.split(" ", 1)[1]) + found     # and rank the stray match last
                answered = True
            except urllib.error.HTTPError as e:
                if e.code == 429:                               # respect the source's own waiting time
                    wait = e.headers.get("retry-after") or "60"
                    resting[name] = time.time() + (int(wait) if wait.isdigit() else 60)
                elif name in KEY_FILES and e.code in (400, 401, 403):
                    where = "Settings" if name == "Pexafy" else KEY_FILES[name].name
                    raise KeyRejected(f"{name} didn't accept the key. Check it in {where}.")
                continue
            except (SearchError, OSError, ValueError, KeyError):
                resting[name] = time.time() + 60
                continue
            if found:
                found = list({p["id"]: p for p in found}.values())[:12]
                photos.update({p["id"]: p for p in found})
                searches[q] = [p["id"] for p in found]
                remember()
                return found
        if answered:
            return []
        raise SearchError("no source answered")


def save_photo(data, f):
    with Image.open(io.BytesIO(data)) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
        im.thumbnail((SIZE, SIZE))
        tmp = f.with_suffix(f".{uuid.uuid4().hex}.tmp")
        im.save(tmp, "JPEG", quality=92)
    tmp.replace(f)


def add_own(data):
    p = {"id": uuid.uuid4().hex, "title": "your picture", "by": "you", "license": "yours", "url": None, "source": "you"}
    save_photo(data, PHOTOS / f"{p['id']}.jpg")
    with search_lock:
        photos[p["id"]] = p
        remember()
    return p


def photo_file(pid):
    f = PHOTOS / f"{pid}.jpg"
    if not f.exists():
        p = photos.get(pid, {})
        url = urllib.parse.urlparse(p.get("src") or "")
        if url.hostname not in PHOTO_HOSTS and not (p.get("source") == "Pexafy" and url.scheme == "https"):
            raise ValueError("unknown photo")
        save_photo(fetch(p["src"]), f)
    return f

class Nope(Exception):
    """A request that can't be done, with a message for the person."""


def clean_lock(x):
    """A locked region: {"id": image, "box": [left, top, right, bottom] from 0 to 1, "name": what it is}."""
    box = [min(1.0, max(0.0, float(v))) for v in x["box"]]
    if items.get(x["id"], {}).get("status") != "done":
        raise Nope("A locked part comes from a picture that's no longer in your history. Unlock it and lock it again.")
    assert len(box) == 4 and box[2] - box[0] >= 0.05 and box[3] - box[1] >= 0.05
    return {"id": x["id"], "box": box, "name": " ".join(str(x.get("name") or "").split())[:60]}


def fit(im, side):
    """Scale so the longer side is `side`, keeping the shape. Klein wants multiples of 16."""
    k = side / max(im.size)
    return im.resize([max(64, round(d * k / 16) * 16) for d in im.size], Image.LANCZOS)


def lock_image(lock):
    with Image.open(OUT / f"{lock['id']}.png") as im:
        im = im.convert("RGB")
        im = im.crop([round(v * im.size[i % 2]) for i, v in enumerate(lock["box"])])
    return fit(im, 448)


def genes(n, skip=()):
    keys = [k for k in GENES if k not in skip]
    return [random.choice(GENES[k]) for k in random.sample(keys, min(n, len(keys)))]


# Styles for restyling and style sweeps. Each is how Klein is asked to draw it: edit freely.
STYLES = {
    "Flat vector": "a flat vector illustration: clean bold outlines, flat solid colour fills, no gradients, no texture, simple shapes",
    "Cel-shaded cartoon": "a cel-shaded cartoon: crisp ink outlines, hard-edged two-tone shading, bright saturated colours",
    "Line art": "clean black line art on white: crisp even outlines, no colour, no shading, like a colouring book page",
    "Sticker": "a die-cut sticker: a thick white border around the subject, glossy flat colours, on a plain background",
    "Chibi": "a chibi: oversized head, tiny body, huge shiny eyes, soft simple shading",
    "Pixel art": "16-bit pixel art: chunky visible square pixels, a limited palette, no anti-aliasing",
    "Comic book": "a comic book panel: heavy black ink lines, halftone dot shading, bold flat colours",
    "Storybook": "a children's storybook illustration in gouache: soft warm colours, gentle brush texture",
    "Watercolour": "a loose watercolour painting: soft bleeding washes, visible paper grain, unpainted white highlights",
    "Pencil sketch": "a graphite pencil sketch: loose construction lines and cross-hatching on cream paper",
    "Oil painting": "a thick impasto oil painting: bold visible brush strokes, rich deep colour",
    "Claymation": "a claymation figure: handmade plasticine with fingerprints, soft studio light",
    "3D vinyl toy": "a glossy 3D-rendered vinyl toy: smooth plastic, soft studio light, a gentle rim light",
    "Low poly": "low-poly 3D: faceted flat-shaded triangles, a simple pastel palette",
    "Cut paper": "layered cut paper: stacked matte paper shapes with soft drop shadows between the layers",
    "Woodblock print": "a woodblock print: carved flowing lines, flat ink colours, visible wood grain",
    "Stained glass": "stained glass: bold black lead lines around jewel-toned translucent glass",
    "Screen print": "a 1960s screen-printed poster: three flat inks, slight misregistration, grainy texture",
    "Neon": "glowing neon tubes on a dark wall: bright outlines of light, nothing filled in",
    "Blueprint": "a technical blueprint: fine white line drawing on deep blue paper",
}
SHAPES = {"square": (512, 512), "portrait": (512, 768), "landscape": (768, 512)}
MAKES = {"breed": "Mix", "restyle": "Restyle", "sweep": "Style sweep", "turnaround": "Turnaround", "poses": "Poses",
         "expressions": "Expressions"}
TURNS = [("front view", "Front view: standing straight, facing the viewer, arms relaxed a little away from the body."),
         ("three-quarter view", "Three-quarter view: body turned 45 degrees to the side, standing straight."),
         ("side view", "Side view: a strict side profile facing left, only one eye visible, standing straight."),
         ("back view", "Back view: seen from directly behind, standing straight.")]
# The first pose is always made: it's the one a rig wants. Three of the rest are picked at random.
POSES = [("rig pose", "a neutral A-pose for rigging: facing the viewer, arms held straight and angled down 45 degrees away "
                      "from the body, legs slightly apart, hands open"),
         ("walking", "walking mid-stride, seen from the side"), ("running", "running fast, leaning forward, seen from the side"),
         ("jumping", "leaping high in the air, arms flung up"), ("waving", "waving hello with one hand"),
         ("sitting", "sitting on the ground, knees up, arms around them"), ("pointing", "pointing ahead dramatically"),
         ("crouching", "crouching low, ready to spring"), ("dancing", "dancing, one leg kicked high"),
         ("thinking", "standing with a hand on the chin, thinking")]
EXPRESSIONS = [("happy", "laughing with joy, eyes squeezed shut"), ("angry", "furious, scowling, teeth clenched"),
               ("surprised", "shocked, eyes wide, mouth open"), ("sad", "sad, teary eyes, frowning"),
               ("sly", "a sly sideways smirk"), ("scared", "terrified, trembling"), ("sleepy", "sleepy, half-closed eyes, yawning"),
               ("determined", "determined, jaw set, eyes narrowed"), ("smitten", "blushing with a dreamy smile"),
               ("disgusted", "disgusted, nose wrinkled, tongue out")]
END = " One single unified picture, no collage, no split screen, no text."
PLAIN = " Isolated on a plain flat white background: no scenery, no props, no ground shadow."


GALLERY = HOME / "gallery"            # saved favourites: copies with readable names, plus gallery.json
GALLERY.mkdir(exist_ok=True)
gallery = json.loads((GALLERY / "gallery.json").read_text()) if (GALLERY / "gallery.json").exists() else {}
gallery_lock = threading.Lock()

# The history keeps the newest pictures. Older ones are deleted, unless saved: those leave the history but stay in the gallery.
SETTINGS = OUT / "settings.json"
settings = {"keep": 100, "hidden": [], "online": False}
if SETTINGS.exists():
    settings.update(json.loads(SETTINGS.read_text()))
CUTS = OUT / "cut"                    # cut-outs with a transparent background, made when first asked for
CUTS.mkdir(exist_ok=True)
ROUNDS = OUT / "rounds.jsonl"         # the request behind each round, so Again can repeat it
rounds = {}
details = {}                          # id -> prompt and seed: shown in the viewer, kept out of /state
lock = threading.RLock()              # items change in the worker and the request threads
_version = itertools.count(1)
_boot = uuid.uuid4().hex[:6]


def bump():
    """Tell pages polling /state that something changed."""
    state["v"] = f"{_boot}.{next(_version)}"


def write_settings(**changes):
    updated = {**settings, **changes, "hidden": [p for p in settings["hidden"] if p in items]}
    tmp = SETTINGS.with_suffix(".tmp")
    tmp.write_text(json.dumps(updated))
    tmp.replace(SETTINGS)
    settings.update(updated)


def public_settings():
    providers = keyed()
    return {"keep": settings["keep"], "online": settings["online"],
            "limited": not providers, "hasPexafyKey": "Pexafy" in providers}


def update_settings(req):
    if not isinstance(req, dict) or not req or req.keys() - {"keep", "online", "pexafyKey"}:
        raise ValueError("Unknown setting.")
    changes = {}
    if "online" in req:
        if not isinstance(req["online"], bool):
            raise ValueError("Choose whether to use online image search.")
        changes["online"] = req["online"]
    if "keep" in req:
        try:
            changes["keep"] = max(20, min(2000, int(req["keep"])))
        except (TypeError, ValueError, OverflowError):
            raise ValueError("Keep needs a number.") from None
    with lock:
        if "pexafyKey" in req:
            save_pexafy_key(req["pexafyKey"])
        if changes:
            write_settings(**changes)
        bump()
        if "keep" in req:
            trim()
        return public_settings()


def clean_tags(tags):
    tags = [" ".join(re.sub(r"[,#]", " ", str(t)).lower().split())[:30] for t in tags]
    return list(dict.fromkeys(t for t in tags if t))[:20]


def write_gallery():
    tmp = GALLERY / "gallery.tmp"
    tmp.write_text(json.dumps(gallery, indent=1))
    tmp.replace(GALLERY / "gallery.json")


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", str(text).lower()).strip("-")[:50] or "picture"


def save_to_gallery(pid, name, tags):
    """Save a picture, or update its name and tags. The copy's file name follows the name you give it."""
    it = items[pid]
    assert it["status"] == "done"
    name = " ".join(str(name or "").split())[:60]
    file = f"{slug(name or it['concept'])}-{pid[:6]}.png"
    with gallery_lock:
        old = gallery.get(pid, {})
        if old.get("file") and old["file"] != file and (GALLERY / old["file"]).exists():
            (GALLERY / old["file"]).rename(GALLERY / file)
        elif not (GALLERY / file).exists():
            shutil.copyfile(OUT / f"{pid}.png", GALLERY / file)
        gallery[pid] = {"name": name, "tags": clean_tags(tags), "at": old.get("at") or time.time(), "file": file}
        write_gallery()
    bump()


def drop_from_gallery(pid, *, delete_last=False):
    """Require explicit confirmation if history has dropped the image since the last poll."""
    with lock, gallery_lock:
        hidden = items.get(pid, {}).get("hidden")
        if hidden and not delete_last:
            return False
        old = gallery.pop(pid, None)
        if old:
            (GALLERY / old["file"]).unlink(missing_ok=True)
            write_gallery()
        if hidden:
            forget(pid)
            write_settings()
        bump()
        return True


def delete_files(pid):
    for f in (OUT / f"{pid}.png", CUTS / f"{pid}.png"):
        f.unlink(missing_ok=True)


def forget(pid):
    """Take a picture out of the history. A saved one stays in the gallery; anything else is deleted. Call with the lock held."""
    it = items.get(pid)
    if not it:
        return
    if it["status"] in ("waiting", "growing"):
        it["status"] = "cancelled"            # the worker skips it, or throws it away when it's done
        del items[pid]
    elif pid in gallery:
        it["hidden"] = True
        if pid not in settings["hidden"]:
            settings["hidden"].append(pid)
    else:
        del items[pid]
        details.pop(pid, None)
        delete_files(pid)


def busy_ids():
    """Pictures that waiting children still need."""
    out = set()
    for i in items.values():
        if i["status"] in ("waiting", "growing"):
            out.update(i["parents"])
            out.update(x["id"] for x in i["locks"])
    return out


def trim():
    """Keep the newest settings["keep"] pictures in the history."""
    with lock:
        shown = [i for i in items.values() if not i.get("hidden")]
        extra = len(shown) - settings["keep"]
        if extra <= 0:
            return
        busy = busy_ids()
        for i in shown:
            if extra <= 0:
                break
            if i["status"] in ("waiting", "growing") or i["id"] in busy:
                continue
            forget(i["id"])
            extra -= 1
        write_settings()
        bump()


def look_of(what):
    """Borrow the style of something without drawing the thing itself."""
    return (f"Restyle the whole picture, the subject included, with the look of {what}: its colours, light, texture and mood. "
            f"Do not show {what} itself anywhere.")


def touches(r, look, style=True, plain=True, whole=False):
    """What the style, steer and background choices add to a prompt. `whole` pushes the style over everything already drawn."""
    s = ""
    if style and r["style"]:
        s = f" Redraw the whole picture, the subject included, as {STYLES[r['style']]}." if whole else f" Draw it as {STYLES[r['style']]}."
    if r["steer"]:
        s += f" {look_of(r['steer'])}" if look else f" Important: {r['steer']}."
    return s + (PLAIN if plain and r["plain"] else "")


def recipe(r):
    """Four children: (label, prompt, [(parent id, reference side)])."""
    concept, parents, look = r["concept"], r["parents"], r["mode"] == "look"
    skip = (["medium"] if r["style"] else []) + (["place", "light"] if r["plain"] else [])
    make = r["make"]

    if make == "breed" and not parents:
        s = touches(r, look)
        return [("seed: " + ", ".join(g), f"{concept}, {', '.join(g)}.{s}{END}", []) for g in (genes(2, skip) for _ in range(4))]

    views = random.sample(VIEWS, 4)
    first = parents[0]

    if make == "restyle":                 # the first pick keeps its drawing; any others lend their style
        donors = parents[1:]
        refs = [(first, SIZE)] + [(d, 384) for d in donors]
        names = " and ".join(f"image {i}" for i in range(2, len(donors) + 2))
        src = lambda what: (f" Redraw it in the exact art style of {names}: its {what}. Take nothing else from {names}: "
                            "no objects, characters or scenery.") if donors else ""
        s = src("line work, shading, colours and texture") + touches(r, True, whole=True)
        keep = f"The same picture as image 1, {concept}: same subject, same pose, same composition."
        technique = r["style"] or donors
        return [
            ("restyled", keep + s + END, refs),
            ("restyled, keeps its colours", keep + src("line work, shading and texture") + touches(r, True, whole=True) + " Keep the colours "
             "of image 1 exactly; change only the drawing technique, line work and texture." + END, refs)
            if technique else ("restyled, again", keep + s + END, refs),
            ("restyled, bold", f"A bold reinterpretation of image 1, {concept}: keep the subject recognisable and in the same pose, "
             "but let the new style reshape its proportions, lines and details." + s + END, refs),
            ("restyled, new pose", f"The same {concept} as image 1, the same character design, in a new pose: "
             f"{random.choice(POSES[1:])[1]}." + s + END, refs),
        ]

    if make == "sweep":                   # one picture, four styles
        names = [r["style"]] if r["style"] else []
        names += random.sample([n for n in STYLES if n not in names], 4 - len(names))
        s = touches(r, True, style=False)
        return [("style: " + n, f"The same picture as image 1, {concept}: same subject, same pose, same composition. Redraw the "
                 f"whole picture, the subject included, as {STYLES[n]}.{s}{END}", [(first, SIZE)]) for n in names]

    if make in ("turnaround", "poses", "expressions"):
        same = (f"The same character as image 1, {concept}: identical face, design, colours, outfit and proportions"
                + ("." if r["style"] else ", and the same drawing style."))
        s = touches(r, look, plain=False)
        body = " Full body from head to feet, centred, nothing cropped."
        if make == "turnaround":
            kids = [(label, f" {how}{body}") for label, how in TURNS]
        elif make == "poses":
            kids = [("pose: " + label, f" Pose: {how}.{body}") for label, how in [POSES[0]] + random.sample(POSES[1:], 3)]
        else:
            kids = [("face: " + label, f" Head and shoulders close-up, facing the viewer. Expression: {how}.")
                    for label, how in random.sample(EXPRESSIONS, 4)]
        return [(label, same + how + PLAIN + s + END, [(first, SIZE)]) for label, how in kids]

    # Mix. Klein copies the first parent's composition unless told otherwise, so every child gets a new view.
    s = touches(r, look)

    def blend(order, view):
        v = f" Completely change the pose, camera angle and framing: {view}."
        if len(order) == 1:
            return f"A new picture of {concept}: a sibling of image 1, same spirit, different details.{v}"
        rest = " and ".join(f"image {i}" for i in range(2, len(order) + 1))
        return (f"A new picture of {concept}. Fuse the reference images into one new hybrid: take the subject's identity "
                f"and features from image 1, and the materials, colours, light and mood from {rest}.{v}")

    a = parents[:]
    random.shuffle(a)
    b = a[1:] + a[:1]
    refs = lambda order: [(p, SIZE if i == 0 else 384) for i, p in enumerate(order)]
    m, w = genes(1, skip), genes(2, skip)
    one = ("blend", blend(a, views[0]) + s + END, refs(a))
    two = ("blend, other way round" if len(a) > 1 else "sibling", blend(b, views[1]) + s + END, refs(b))
    if look:                              # style transfer: keep the picked picture and only repaint it
        paint = lambda p: ("repainted", f"The same picture as image 1, {concept}: same subject, same pose, same composition.{s}{END}",
                           [(p, SIZE)])
        one = paint(parents[0])
        if len(parents) > 1:
            two = paint(parents[1])
    scene = "composition" if r["plain"] else "scene and composition"
    return [
        one,
        two,
        ("mutant: " + m[0], blend(a, views[2]) + f" Mutation: {m[0]}." + s + END, refs(a)),
        ("wild card: " + ", ".join(w),
         f"{concept}, {', '.join(w)}, {views[3]}. A completely new {scene}; borrow only a hint of the colour palette "
         f"from image 1.{s}{END}", [(random.choice(a), 96)]),
    ]


def clean(req):
    """Check a round's request and fill in the defaults. Raises Nope with a message for the person."""
    concept = " ".join(str(req.get("concept") or "").split())[:200]
    if not concept:
        raise Nope("Type a concept first, like: horse.")
    steer = str(req.get("steer") or "").strip().rstrip(".")[:300]
    make = req.get("make") if req.get("make") in MAKES else "breed"
    style = req.get("style") if req.get("style") in STYLES else ""
    parents = list(dict.fromkeys(str(p) for p in req.get("parents") or []))
    if len(parents) > 4:
        raise Nope("Four parents is the limit.")
    if any(items.get(p, {}).get("status") != "done" for p in parents):
        raise Nope("A picked picture is gone or still growing. Pick again.")
    if make != "breed" and not parents:
        raise Nope(f"{MAKES[make]} works from a picture. Pick one first.")
    found = [p for p in dict.fromkeys(req.get("photos") or []) if p in photos][:4]
    if make == "restyle" and not (style or steer or found or len(parents) > 1):
        raise Nope("Restyle needs a look: choose a style, type one, borrow a photo, or pick a second picture to copy its style.")
    look = make in ("restyle", "sweep") or (req.get("mode") == "look" and bool(steer or found or style))
    pinned = bool(req.get("pinned"))      # picked photos go to every child; otherwise one each
    if look and steer and not pinned:
        found = []                        # words alone carry a style best; photos drag their objects in
    return {"concept": concept, "steer": steer, "make": make, "style": style, "plain": bool(req.get("plain")),
            "shape": req.get("shape") if req.get("shape") in SHAPES else "square", "parents": parents, "photos": found,
            "pinned": pinned, "mode": "look" if look else "thing",
            "locks": [clean_lock(x) for x in (req.get("locks") or [])[:2]]}


def new_round(req, kids):
    """Queue children [(item fields, prompt, refs)] as one round."""
    gen = uuid.uuid4().hex[:8]
    with lock:
        for fields, prompt, refs in kids:
            it = {"id": uuid.uuid4().hex[:12], "gen": gen, "status": "waiting", **fields}
            items[it["id"]] = it
            jobs.put((it, prompt, refs))
        rounds[gen] = req
        with open(ROUNDS, "a") as f:
            f.write(json.dumps({"gen": gen, "req": req}) + "\n")
        bump()
    return gen


def start(r):
    w, h = SHAPES[r["shape"]]
    found = [photos[p] for p in r["photos"]]
    kids = []
    for n, (label, prompt, refs) in enumerate(recipe(r)):
        # a repaint keeps the whole picture already; a lock would only hold back the new colours
        held = r["locks"] if r["make"] not in ("restyle", "sweep") and label != "repainted" else []
        kids.append(({"concept": r["concept"], "steer": r["steer"], "parents": r["parents"], "mode": r["mode"], "make": r["make"],
                      "style": r["style"], "shape": r["shape"], "plain": r["plain"], "w": w, "h": h, "locks": held,
                      "photos": found[:2] if r["pinned"] else found[n % len(found):][:1] if found else [], "label": label},
                     prompt, refs))
    return new_round(r, kids)


def start_big(pid):
    """Redraw one picture at twice the size."""
    src = items.get(pid)
    if not src or src["status"] != "done":
        raise Nope("That picture is gone or still growing.")
    with Image.open(OUT / f"{pid}.png") as im:
        sw, sh = im.size
    if max(sw, sh) > 800:
        raise Nope("That one is already big.")
    w, h = sw * 2, sh * 2
    prompt = (f"The same picture as image 1, {src['concept']}: exactly the same subject, pose, composition, colours and drawing "
              f"style. Redraw it sharp and clean at high resolution, with crisp edges and fine detail. Change nothing else.{END}")
    fields = {"concept": src["concept"], "steer": "", "parents": [pid], "mode": "thing", "make": "big", "style": "",
              "shape": src.get("shape", "square"), "plain": False, "w": w, "h": h, "locks": [], "photos": [],
              "label": f"2× ({w}×{h})"}
    return new_round({"big": pid}, [(fields, prompt, [(pid, max(sw, sh))])])


def shift_any(m):
    """Pixels with a 4-way neighbour in m."""
    g = np.zeros_like(m)
    g[1:] |= m[:-1]
    g[:-1] |= m[1:]
    g[:, 1:] |= m[:, :-1]
    g[:, :-1] |= m[:, 1:]
    return g


def cut_background(im):
    """Make the background transparent: grow inward from the edges through pixels close to the edge colour."""
    a = np.asarray(im.convert("RGB"), dtype=np.float32)
    edge = np.concatenate([a[0], a[-1], a[:, 0], a[:, -1]])
    bg = np.median(edge, axis=0)
    dist = np.sqrt(((a - bg) ** 2).sum(-1))
    lo, hi = 18.0, 52.0
    near = dist < hi
    m = np.zeros(near.shape, bool)
    m[[0, -1], :] = near[[0, -1], :]
    m[:, [0, -1]] |= near[:, [0, -1]]
    while True:
        before = m
        for _ in range(16):
            m = (m | shift_any(m)) & near
        if (m == before).all():
            break
    alpha = np.where(m, np.clip((dist - lo) / (hi - lo), 0, 1), 1.0)
    # The first ring of the subject is often a blend of background and an outline. If a pixel's colour lies on the way
    # from the background to its strongest neighbour, it's that blend: halfway there means half see-through.
    ring = ~m & shift_any(m)
    best, far = dist.copy(), a.copy()
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            d, c = np.roll(dist, (dy, dx), (0, 1)), np.roll(a, (dy, dx), (0, 1))
            more = d > best
            best, far = np.where(more, d, best), np.where(more[..., None], c, far)
    v, u = far - bg, a - bg
    k = np.clip((u * v).sum(-1) / np.maximum((v * v).sum(-1), 1), 0, 1)
    blend = ring & (np.sqrt(((u - k[..., None] * v) ** 2).sum(-1)) < 40)
    alpha = np.where(blend, np.minimum(alpha, k), alpha)
    soft = (alpha > 0) & (alpha < 1)      # edge pixels: take the background colour back out so no pale fringe is left
    k = alpha[soft][:, None]
    a[soft] = np.clip((a[soft] - (1 - k) * bg) / np.maximum(k, 0.05), 0, 255)
    out = np.dstack([a, alpha * 255]).round().astype(np.uint8)
    return Image.fromarray(out, "RGBA")


def cutout(pid):
    f = CUTS / f"{pid}.png"
    if not f.exists():
        with Image.open(OUT / f"{pid}.png") as im:
            cut = cut_background(im)
        tmp = f.with_suffix(f".{uuid.uuid4().hex}.tmp")
        cut.save(tmp, "PNG")
        tmp.replace(f)
    with Image.open(f) as im:
        removed = 1 - float(np.asarray(im.getchannel("A"), dtype=np.float32).mean()) / 255
    return f, removed


def file_name(pid, suffix=""):
    g = gallery.get(pid, {})
    return f"{slug(g.get('name') or items[pid]['concept'])}-{pid[:6]}{suffix}.png"


def gallery_zip(ids):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as z:
        for pid in ids or list(gallery):
            g = gallery.get(pid)
            if g and (GALLERY / g["file"]).exists():
                z.write(GALLERY / g["file"], g["file"])
    return buf.getvalue()


def warm_cache(model):
    """Read the text encoder straight through before the first render."""
    for f in sorted((model / "text_encoder").glob("*.safetensors")):
        with open(f, "rb", buffering=0) as h:
            while h.read(16 << 20):
                pass


def worker():
    try:
        # Only the explicit setup download needs access to the model hub.
        os.environ["HF_HUB_OFFLINE"] = "1"
        import torch
        from diffusers import Flux2KleinPipeline
        from model_files import model_path
        torch.set_num_threads(16)
        if not CPU and not torch.cuda.is_available():
            cpu_command = r".\run.ps1 -Cpu" if os.name == "nt" else "MOONGEN_CPU=1 ./run.sh"
            raise RuntimeError(f"CUDA is unavailable. Use {cpu_command} for CPU mode or install CUDA-enabled PyTorch.")
        model = model_path()
        warm_cache(model)
        pipe = Flux2KleinPipeline.from_pretrained(str(model), torch_dtype=torch.bfloat16, local_files_only=True)
        if not CPU and option("LOWVRAM"):   # slow; only for testing beside another copy
            torch.cuda.set_per_process_memory_fraction(0.095)
            pipe.transformer.enable_group_offload(onload_device=torch.device("cuda"), offload_device=torch.device("cpu"),
                                                  offload_type="block_level", num_blocks_per_group=1)
        elif not CPU:
            pipe.transformer.to("cuda")
        if not CPU:
            pipe.vae.to("cuda")           # text encoder stays on the CPU so this fits beside other programs
        pipe.set_progress_bar_config(disable=True)
    except Exception as e:
        state["error"] = f"{type(e).__name__}: {e}"[:300]
        bump()
        raise
    state["ready"] = True
    bump()
    print("ready", flush=True)
    while True:
        it, prompt, refs = jobs.get()
        if it == "refs":
            out = []
            try:
                for look in LOOKS:
                    with torch.no_grad():
                        emb = pipe.encode_prompt(f"{prompt}, {look}. No text.", device=torch.device("cpu"),
                                                 max_sequence_length=TOKENS)[0].to(DEVICE)
                    img = pipe(prompt_embeds=emb, width=SIZE, height=SIZE, guidance_scale=1.0, num_inference_steps=4,
                               generator=torch.Generator(DEVICE).manual_seed(random.randrange(2**31))).images[0]
                    p = {"id": uuid.uuid4().hex, "title": f"{prompt}, {look}", "by": "Klein", "license": "made here",
                         "url": None, "source": "Klein"}
                    img.save(PHOTOS / f"{p['id']}.jpg", "JPEG", quality=92)
                    out.append(p)
                print(f"made {len(out)} references for: {prompt}", flush=True)
            except Exception as e:
                torch.cuda.empty_cache()
                print("references failed:", e, flush=True)
            refs.put(out)
            continue
        with lock:
            if it["status"] == "cancelled":
                continue
            it["status"] = "growing"
            bump()
        try:
            t = time.time()
            extra = []
            for p in it["photos"]:
                try:
                    with Image.open(photo_file(p["id"])) as im:
                        im.thumbnail((384, 384), Image.LANCZOS)
                        extra.append(im.resize([max(64, round(d / 16) * 16) for d in im.size]))
                except (OSError, ValueError):
                    continue          # a dead photo shouldn't cost the child
            it["photos"] = it["photos"] if len(extra) == len(it["photos"]) else []
            extra = extra if it["photos"] else []
            what = it["steer"] or "main subject"
            look = it.get("mode") == "look"
            for n in range(len(refs) + 1, len(refs) + 1 + len(extra)):
                if look:
                    prompt += f" Image {n} is a style reference only: borrow its colours, light and texture, never its objects or scene."
                    if not it["steer"]:
                        prompt += f" {look_of(f'image {n}')}"
                    continue
                prompt += (f" Image {n} is a reference photo for '{what}'. Take only the {what} from image {n} "
                           f"and work it boldly into the picture, redrawn in the picture's own style. Ignore everything else in image {n}.")
            locked = [lock_image(x) for x in it["locks"]]
            for n, x in enumerate(it["locks"], len(refs) + len(extra) + 1):
                what = x["name"] or "part"
                if look and (it["steer"] or extra):
                    prompt += (f" LOCKED: image {n} is a close-up of the {what} to keep. The new picture must show the same {what} as "
                               f"image {n}, with identical shapes and features, but recoloured and relit: image {n} shows the old "
                               f"colours, which must all change to the look of {it['steer'] or 'the style reference'}.")
                    continue
                prompt += (f" LOCKED: image {n} is a close-up of the {what} to keep. The new picture must show exactly the same "
                           f"{what} as image {n}: same shapes, colours, details and drawing style, unchanged. "
                           f"Change everything else around it.")
            length = TOKENS if len(pipe.tokenizer(prompt).input_ids) < TOKENS - 20 else 512
            with torch.no_grad():
                emb = pipe.encode_prompt(prompt, device=torch.device("cpu"), max_sequence_length=length)[0].to(DEVICE)
            t_text = time.time() - t
            images = []
            for pid, side in refs:
                with Image.open(OUT / f"{pid}.png") as im:
                    images.append(fit(im.convert("RGB"), side))
            images += extra
            seed = random.randrange(2**31)
            images += locked
            img = pipe(prompt_embeds=emb, image=images or None, width=it["w"], height=it["h"], guidance_scale=1.0,
                       num_inference_steps=4, generator=torch.Generator(DEVICE).manual_seed(seed)).images[0]
            with lock:
                if it["status"] == "cancelled":       # removed while it grew
                    continue
                img.save(OUT / f"{it['id']}.png")
                it.update(status="done", seconds=round(time.time() - t, 1))
                details[it["id"]] = {"prompt": prompt, "seed": seed}
                with open(OUT / "log.jsonl", "a") as f:
                    f.write(json.dumps({**it, "prompt": prompt, "seed": seed}) + "\n")
                bump()
            print(f"{it['seconds']}s (text {t_text:.1f}s) {len(refs)} parents, {len(extra)} photos, {len(locked)} locks | {it['label']}", flush=True)
            trim()
        except Exception as e:
            torch.cuda.empty_cache()
            msg = "GPU is full. Close something using it and try again." if isinstance(e, torch.OutOfMemoryError) \
                else f"{type(e).__name__}: {e}"[:200]
            with lock:
                it.update(status="failed", error=msg)
                bump()
            print("failed:", e, flush=True)


ID = r"([0-9a-f]{12})"
# Only serve the UI assets by name. This directory also contains private keys.
UI_ASSETS = {
    "/ui.css": "text/css; charset=utf-8",
    "/ui.js": "text/javascript; charset=utf-8",
    "/brand/favicon.svg": "image/svg+xml",
    "/brand/mark.svg": "image/svg+xml",
    "/brand/wordmark.svg": "image/svg+xml",
    "/brand/moontools.css": "text/css; charset=utf-8",
    "/brand/moontools.js": "text/javascript; charset=utf-8",
    "/updates.js": "text/javascript; charset=utf-8",
    "/dm-sans.woff2": "font/woff2",
}


def latest_version(daily):
    # Use fixed public endpoints. No library, settings or request data leaves the machine.
    url = ("https://github.com/hazlema/moongen/releases/latest/download/moongen-version.json" if daily
           else "https://api.github.com/repos/hazlema/moongen/releases/latest")
    req = urllib.request.Request(url, headers={"User-Agent": f"MoonGen/{VERSION}"})
    with urllib.request.urlopen(req, timeout=8) as res:
        payload = json.loads(res.read(256 * 1024))
    if not isinstance(payload, dict) or payload.get("draft") or payload.get("prerelease"):
        raise ValueError("No stable release")
    tag = payload.get("tag_name")
    if not isinstance(tag, str) or not re.fullmatch(r"v(0|[1-9][0-9]{0,8})(\.(0|[1-9][0-9]{0,8})){2}", tag):
        raise ValueError("Invalid release tag")
    return {"tag_name": tag}


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def handle(self):
        # A tab reload can close a keep-alive socket while the server is polling.
        try:
            super().handle()
        except (BrokenPipeError, ConnectionResetError):
            pass

    def log_message(self, *a):
        pass

    def local_request(self):
        host = self.headers.get("Host", "").lower()
        origin = self.headers.get("Origin")
        return (re.fullmatch(r"(127\.0\.0\.1|localhost)(:\d+)?", host)
                and (origin is None or origin == "http://" + host)
                and self.headers.get("Sec-Fetch-Site") in (None, "same-origin", "none"))

    def app_request(self):
        # Every desktop launch has a fresh, unguessable URL. Never expose a setup
        # command or credentials to the loopback server.
        prefix = getattr(self.server, "desktop_prefix", None)
        if not prefix:
            return True
        if (not self.path.startswith(prefix)
                or self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}"
                or (self.command == "POST" and not self.local_request())):
            self.close_connection = True
            self.send(404, {"error": "Not found"})
            return False
        self.path = self.path[len(prefix) - 1:]
        return True

    def send(self, code, body, ctype="application/json", headers=None):
        if not isinstance(body, bytes):
            body = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        if self.close_connection:
            self.send_header("Connection", "close")
        self.send_header("Referrer-Policy", "no-referrer")
        if getattr(self.server, "desktop_prefix", None):
            self.send_header("X-Frame-Options", "DENY")
            if "Cache-Control" not in (headers or {}):
                self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def send_png(self, f, name, query, headers=None):
        h = {"Cache-Control": "max-age=31536000, immutable", **(headers or {})}
        if "dl" in urllib.parse.parse_qs(query):
            h["Content-Disposition"] = f'attachment; filename="{name}"'
        return self.send(200, f.read_bytes(), "image/png", h)

    def do_GET(self):
        if not self.app_request():
            return
        path, _, query = self.path.partition("?")
        args = urllib.parse.parse_qs(query)
        if path == "/search":
            if not self.local_request():
                return self.send(403, {"error": "Open MoonGen on localhost to search."})
            q = args.get("q", [""])[0]
            try:
                return self.send(200, {"photos": search(q)})
            except SearchError as e:
                return self.send(502, {"error": str(e)})
        m = re.fullmatch(r"/photo/([0-9a-f-]{32,36})\.jpg", path)
        if m:
            try:
                return self.send(200, photo_file(m[1]).read_bytes(), "image/jpeg")
            except (OSError, ValueError):
                return self.send(404, {"error": "Photo unavailable"})
        if path == "/":
            page = (HERE / "index.html").read_bytes().replace(b"{{VERSION}}", VERSION.encode())
            if getattr(self.server, "desktop_prefix", None):
                page = page.replace(b"<html ", b"<html data-desktop ", 1)
            page = page.replace(b"<!--cow-->", (HERE / "brand/cow.svg").read_bytes())
            return self.send(200, page, "text/html; charset=utf-8")
        if path == "/favicon.ico":
            return self.send(200, (HERE / "brand/favicon.ico").read_bytes(), "image/x-icon")
        if path in UI_ASSETS:
            return self.send(200, (HERE / path[1:]).read_bytes(), UI_ASSETS[path])
        if path == "/state":
            if args.get("v", [""])[0] == str(state["v"]):
                return self.send(200, {"same": True})
            with lock:
                body = json.dumps({**state, **public_settings(), "styles": list(STYLES),
                                   "gallery": dict(gallery), "items": list(items.values())}).encode()
            return self.send(200, body)
        m = re.fullmatch(rf"/item/{ID}", path)
        if m and m[1] in items:
            return self.send(200, {**details.get(m[1], {}), **items[m[1]]})
        m = re.fullmatch(rf"/img/{ID}\.png", path)
        if m and (OUT / f"{m[1]}.png").exists():
            return self.send_png(OUT / f"{m[1]}.png", file_name(m[1]) if m[1] in items else f"{m[1]}.png", query)
        m = re.fullmatch(rf"/cutout/{ID}\.png", path)
        if m and items.get(m[1], {}).get("status") == "done":
            try:
                f, removed = cutout(m[1])
            except OSError:
                return self.send(404, {"error": "Not found"})
            return self.send_png(f, file_name(m[1], "-cutout"), query, {"X-Removed": f"{removed:.3f}"})
        if path == "/gallery.zip":
            ids = [i for i in args.get("ids", [""])[0].split(",") if i]
            return self.send(200, gallery_zip(ids), "application/zip",
                             {"Content-Disposition": 'attachment; filename="moongen-gallery.zip"'})
        self.send(404, {"error": "Not found"})

    def do_POST(self):
        if not self.app_request():
            return
        size = int(self.headers.get("Content-Length", 0))
        if size > 30_000_000:
            self.close_connection = True
            return self.send(413, {"error": "That picture is too big. 30 MB is the limit."})
        raw = self.rfile.read(size)
        if self.path == "/photo" and (self.headers.get("Content-Type") or "").startswith("image/"):
            try:
                return self.send(200, add_own(raw))
            except Exception:
                return self.send(400, {"error": "Couldn't read that picture. Try a PNG or JPEG."})
        # Requiring JSON keeps other web pages from posting here.
        if self.headers.get("Content-Type") != "application/json":
            return self.send(404, {"error": "Not found"})
        try:
            req = json.loads(raw)
        except ValueError:
            return self.send(400, {"error": "That request wasn't readable."})
        if self.path in ("/updates", "/updates/daily"):
            if not self.local_request():
                return self.send(403, {"error": "Open MoonGen on localhost to check for updates."})
            try:
                release = latest_version(self.path == "/updates/daily")
            except (OSError, ValueError):
                return self.send(502, {"error": "Could not check for updates."})
            return self.send(200, release)
        if self.path in ("/save", "/unsave"):
            try:
                pid = str(req["id"])
                if self.path == "/save":
                    save_to_gallery(pid, req.get("name"), req.get("tags") or [])
                elif not drop_from_gallery(pid, delete_last=req.get("deleteLast") is True):
                    return self.send(409, {"error": "This image just left history. Unstar it again to confirm deleting its last copy."})
                return self.send(200, {"gallery": dict(gallery)})
            except Exception as e:
                print("gallery:", repr(e), flush=True)
                return self.send(400, {"error": "Couldn't save that picture."})
        if self.path == "/forget":
            with lock:
                ids = [str(i) for i in req.get("ids") or []]
                ids += [i["id"] for i in list(items.values()) if req.get("gen") and i["gen"] == req["gen"] and not i.get("hidden")]
                for pid in ids:
                    forget(pid)
                write_settings()
                bump()
            return self.send(200, {"ok": True})
        if self.path == "/cancel":
            with lock:
                for i in list(items.values()):
                    if i["status"] == "waiting":
                        forget(i["id"])
                bump()
            return self.send(200, {"ok": True})
        if self.path == "/settings":
            if not self.local_request():
                return self.send(403, {"error": "Open MoonGen on localhost to change settings."})
            try:
                return self.send(200, update_settings(req))
            except ValueError as e:
                return self.send(400, {"error": str(e)})
            except OSError:
                return self.send(500, {"error": "Couldn’t save settings. Check local file permissions."})
        if self.path not in ("/breed", "/again", "/big"):
            return self.send(404, {"error": "Not found"})
        if not state["ready"]:
            return self.send(503, {"error": state["error"] or "Klein is still waking up."})
        try:
            if self.path == "/big":
                gen = start_big(str(req.get("id")))
            elif self.path == "/again":
                old = rounds.get(str(req.get("gen")))
                if not old:
                    raise Nope("That round's recipe wasn't kept, so it can't be made again.")
                gen = start_big(old["big"]) if "big" in old else start(clean(old))
            else:
                gen = start(clean(req))
        except Nope as e:
            return self.send(400, {"error": str(e)})
        except Exception as e:
            print("MoonGen:", repr(e), flush=True)
            return self.send(400, {"error": "Needs a concept and at most 4 finished parents."})
        self.send(200, {"gen": gen})


def load_history():
    if (OUT / "log.jsonl").exists():
        for line in open(OUT / "log.jsonl"):
            r = json.loads(line)
            if (OUT / f"{r['id']}.png").exists():
                details[r["id"]] = {"prompt": r.get("prompt"), "seed": r.get("seed")}
                items[r["id"]] = {"make": "breed", "style": "", "shape": "square", "plain": False, "w": SIZE, "h": SIZE,
                                  **{k: v for k, v in r.items() if k not in ("prompt", "seed", "hidden")}}
    for p in settings["hidden"]:
        if p in items:
            items[p]["hidden"] = True
    if ROUNDS.exists():
        for line in open(ROUNDS):
            r = json.loads(line)
            rounds[r["gen"]] = r["req"]
    trim()
    bump()


@contextlib.contextmanager
def library_lock():
    # The desktop parent has this same file locked from setup through shutdown.
    if DESKTOP:
        yield
        return
    handle = None
    try:
        handle = (HOME / ".moongen.lock").open("a+b")
        if os.name == "nt":
            import msvcrt
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as exc:
        if handle is not None:
            handle.close()
        raise SystemExit("Cannot lock the library. Close any other MoonGen window or server and check folder permissions.") from exc
    with handle:
        yield


def serve():
    # Reserve the port before opening history. A second launch must never
    # start another worker or trim history belonging to the running app.
    try:
        httpd = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    except OSError:
        if DESKTOP:
            print("MOONGEN_STAGE port_busy", flush=True)
        raise
    with httpd, library_lock():
        load_history()
        prefix = "/"
        if DESKTOP:
            prefix = httpd.desktop_prefix = f"/{uuid.uuid4().hex}/"

            def watch_parent():
                # The launcher is the only writer. EOF also covers a crashed window.
                sys.stdin.buffer.read()
                httpd.shutdown()

            threading.Thread(target=watch_parent, daemon=True).start()
        threading.Thread(target=worker, daemon=True).start()
        url = f"http://127.0.0.1:{httpd.server_port}{prefix}"
        print("MOONGEN_URL" if DESKTOP else f"MoonGen v{VERSION}", url, flush=True)
        try:
            httpd.serve_forever(poll_interval=0.2)
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    serve()
