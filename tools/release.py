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
    "docs/screenshots/setup.png", "docs/screenshots/studio.png", "docs/screenshots/style-sweep.png",
)


TARGETS = {"linux-x64": LINUX, "windows-x64": WINDOWS}
EXECUTABLES = {"run.sh", "MoonGen", "runtime/uv"}


def check_versions():
    cargo = (ROOT / "src-tauri/Cargo.toml").read_text("utf-8")
    native = re.search(r'^version = "([^"]+)"$', cargo, re.M)[1]
    config = json.loads((ROOT / "src-tauri/tauri.conf.json").read_text("utf-8"))
    if not native == config["version"] == TAG[1:]:
        raise ValueError("server.py, Cargo.toml and tauri.conf.json must have the same version")


def source(name, base=ROOT):
    path = base / name
    if path.resolve() != path or not path.is_file():
        raise ValueError(f"Missing or linked release input {name}")
    return path.read_bytes()


def inputs(target=None):
    files = {name: ROOT for name in FILES}
    if len(files) != len(FILES):
        raise ValueError("Duplicate release path")
    if target:
        base = ROOT / "dist/native" / target
        ext = ".exe" if target == "windows-x64" else ""
        for name in ("MoonGen" + ext, "runtime/uv" + ext, "NATIVE-NOTICES.txt",
                     "runtime/uv-LICENSE-APACHE", "runtime/uv-LICENSE-MIT"):
            files[name] = base
        binary = source("MoonGen" + ext, base)
        magic = b"MZ" if ext else b"\x7fELF"
        if not binary.startswith(magic) or not source("runtime/uv" + ext, base).startswith(magic):
            raise ValueError(f"Wrong executable format for {target}")
        if ext and b"WebView2Loader.dll\x00" in binary:
            files["WebView2Loader.dll"] = base
    return files


def checksum(name):
    return f"{hashlib.sha256((DIST / name).read_bytes()).hexdigest()}  {name}\n"


def build(target=None):
    check_versions()
    DIST.mkdir(parents=True, exist_ok=True)
    files = inputs(target)
    if target != "windows-x64":
        with tarfile.open(DIST / LINUX, "w:xz", format=tarfile.USTAR_FORMAT) as tar:
            for name, base in files.items():
                data = source(name, base)
                member = tarfile.TarInfo(f"MoonGen/{name}")
                member.size = len(data)
                member.mode = 0o755 if name in EXECUTABLES else 0o644
                tar.addfile(member, io.BytesIO(data))
    if target != "linux-x64":
        with zipfile.ZipFile(DIST / WINDOWS, "w") as z:
            for name, base in files.items():
                item = zipfile.ZipInfo(f"MoonGen/{name}")
                item.create_system = 3
                item.external_attr = (0o100755 if name in EXECUTABLES else 0o100644) << 16
                z.writestr(item, source(name, base), compress_type=zipfile.ZIP_DEFLATED)
    for name in ([TARGETS[target]] if target else (LINUX, WINDOWS)):
        (DIST / (name + ".sha256")).write_text(checksum(name), encoding="ascii", newline="\n")
    (DIST / VERSION_FILE).write_text(json.dumps({"tag_name": TAG}) + "\n", encoding="ascii", newline="\n")


def verify(target=None):
    check_versions()
    files = inputs(target)
    expected = ["MoonGen/" + name for name in files]
    if json.loads((DIST / VERSION_FILE).read_text("ascii")) != {"tag_name": TAG}:
        raise ValueError("Version file does not match the server")
    for name in ([TARGETS[target]] if target else (LINUX, WINDOWS)):
        if (DIST / (name + ".sha256")).read_text("ascii") != checksum(name):
            raise ValueError("Checksum mismatch for " + name)
    if target != "windows-x64":
        with tarfile.open(DIST / LINUX, "r:xz") as tar:
            for member, name in zip(tar, files, strict=True):
                if (not member.isfile() or member.mode != (0o755 if name in EXECUTABLES else 0o644)
                        or member.name != f"MoonGen/{name}" or tar.extractfile(member).read() != source(name, files[name])):
                    raise ValueError("Unexpected tar entry " + member.name)
    if target != "linux-x64":
        with zipfile.ZipFile(DIST / WINDOWS) as z:
            if z.namelist() != expected:
                raise ValueError("Unexpected zip contents")
            for name, base in files.items():
                item = z.getinfo("MoonGen/" + name)
                if (item.external_attr >> 16) != (0o100755 if name in EXECUTABLES else 0o100644) or z.read(item) != source(name, base):
                    raise ValueError("Unexpected zip entry " + name)
    print(f"Verified {TAG} {target or 'browser archives'}, {len(files)} files per archive and SHA-256.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="check existing downloads instead of building")
    parser.add_argument("--desktop", choices=TARGETS, help="include the native window and Python installer for one platform")
    parser.add_argument("--tag", default=TAG, help="require the supplied Git tag to match the server version")
    args = parser.parse_args()
    if args.tag != TAG:
        parser.error(f"server.py requires tag {TAG}, received {args.tag}")
    if not args.verify:
        if args.desktop:
            import desktop
            check_versions()
            desktop.build(args.desktop)
        build(args.desktop)
    verify(args.desktop)
