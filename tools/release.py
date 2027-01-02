"""Build and verify deterministic MoonGen archives without importing the app or scanning user files."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import tarfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist/releases"
TAG = "v" + re.search(r'^VERSION = "([0-9]+\.[0-9]+\.[0-9]+)"$', (ROOT / "server.py").read_text("utf-8"), re.M)[1]
PREFIX = "MoonGen-" + TAG
LINUX = PREFIX + "-linux-x64.tar.xz"
WINDOWS = PREFIX + "-windows-x64.zip"
VERSION_FILE = "moongen-version.json"
# Every path must be public. Never bundle a checkout, a model cache, local keys or artwork.
FILES = (
    "README.md", "requirements.txt", "setup_moongen.py", "model_files.py", "run.ps1", "run.sh",
    "server.py", "index.html", "ui.js", "ui.css", "updates.js", "dm-sans.woff2", "dm-sans-OFL.txt",
    "brand/cow.svg", "brand/favicon.ico", "brand/favicon.svg", "brand/icon.ico", "brand/icon.png",
    "brand/logo-on-dark.svg", "brand/logo-on-light.svg", "brand/mark.svg", "brand/wordmark.svg",
    "brand/moontools.css", "brand/moontools.js",
    "docs/examples/sea-dragon.png", "docs/examples/willow-pony.png", "docs/examples/wicker-sea-dragon.png",
    "docs/screenshots/gallery.png", "docs/screenshots/mashup.png", "docs/screenshots/settings.png",
    "docs/screenshots/studio.png", "docs/screenshots/style-sweep.png",
)


def source(name):
    path = ROOT / name
    if path.resolve() != path or not path.is_file():
        raise ValueError(f"Missing or linked release input {name}")
    return path.read_bytes()


def checksum(name):
    return f"{hashlib.sha256((DIST / name).read_bytes()).hexdigest()}  {name}\n"


def build():
    DIST.mkdir(parents=True, exist_ok=True)
    with tarfile.open(DIST / LINUX, "w:xz", format=tarfile.USTAR_FORMAT) as tar, zipfile.ZipFile(DIST / WINDOWS, "w") as z:
        for name in FILES:
            data = source(name)
            member = tarfile.TarInfo(f"MoonGen/{name}")
            member.size = len(data)
            member.mode = 0o755 if name == "run.sh" else 0o644
            tar.addfile(member, io.BytesIO(data))
            item = zipfile.ZipInfo(member.name)
            item.create_system = 3
            item.external_attr = (0o100000 | member.mode) << 16
            z.writestr(item, data, compress_type=zipfile.ZIP_DEFLATED)
    for name in (LINUX, WINDOWS):
        (DIST / (name + ".sha256")).write_text(checksum(name), encoding="ascii", newline="\n")
    (DIST / VERSION_FILE).write_text(json.dumps({"tag_name": TAG}) + "\n", encoding="ascii", newline="\n")


def verify():
    expected = ["MoonGen/" + name for name in FILES]
    if len(set(expected)) != len(expected):
        raise ValueError("Duplicate release path")
    if json.loads((DIST / VERSION_FILE).read_text("ascii")) != {"tag_name": TAG}:
        raise ValueError("Version file does not match the server")
    for name in (LINUX, WINDOWS):
        if (DIST / (name + ".sha256")).read_text("ascii") != checksum(name):
            raise ValueError("Checksum mismatch for " + name)
    with tarfile.open(DIST / LINUX, "r:xz") as tar, zipfile.ZipFile(DIST / WINDOWS) as z:
        if tar.getnames() != expected or z.namelist() != expected:
            raise ValueError("Unexpected archive contents")
        for member, name in zip(tar, FILES, strict=True):
            if not member.isfile() or member.mode != (0o755 if name == "run.sh" else 0o644):
                raise ValueError("Unexpected tar entry " + member.name)
            if not (tar.extractfile(member).read() == z.read(member.name) == source(name)):
                raise ValueError("Different contents for " + member.name)
    print(f"Verified {TAG}, {len(FILES)} files in each archive and both SHA-256 checksums.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="check existing downloads instead of building")
    parser.add_argument("--tag", default=TAG, help="require the supplied Git tag to match the server version")
    args = parser.parse_args()
    if args.tag != TAG:
        parser.error(f"server.py requires tag {TAG}, received {args.tag}")
    if not args.verify:
        build()
    verify()
