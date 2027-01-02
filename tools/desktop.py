"""Stage MoonGen's native launcher and a pinned Python installer. No user libraries are inputs."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
TAURI = ROOT / "src-tauri"
STAGE = ROOT / "dist/native"
UV = "0.14.0"
# These are the published PyPI wheels. Verify the whole wheel before reading any member.
WHEELS = {
    "linux-x64": (
        "82/2e/71128f4d8235d7d82560f0c9ab305f26880a2122e4402f464dff7aae14f1/"
        "uv-0.14.0-py3-none-manylinux2014_x86_64.manylinux_2_17_x86_64.whl",
        "db600d1278ae358b79cad74f956e1e147a9d234303dbf67c2749bb9f0446bb66",
    ),
    "windows-x64": (
        "bf/58/06a44d31faa6c149eb8ff52b5f8788a1a7ab49a99600d648c49c96d0f53d/"
        "uv-0.14.0-py3-none-win_amd64.whl",
        "bf2aa77b0798ddc74520593c4a89f37deca603761eec08a792587a934f42ecb3",
    ),
}


def stage_uv(target, folder):
    location, digest = WHEELS[target]
    wheel = ROOT / "dist/.runtime" / Path(location).name
    if not wheel.is_file():
        wheel.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen("https://files.pythonhosted.org/packages/" + location, timeout=90) as response:
            data = response.read()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError("Unexpected uv download checksum")
        wheel.write_bytes(data)
    if hashlib.sha256(wheel.read_bytes()).hexdigest() != digest:
        raise ValueError(f"Invalid uv cache entry. Remove {wheel.name} from dist/.runtime and rebuild.")
    folder.mkdir(parents=True, exist_ok=True)
    name = "uv.exe" if target == "windows-x64" else "uv"
    with zipfile.ZipFile(wheel) as package:
        (folder / name).write_bytes(package.read(f"uv-{UV}.data/scripts/{name}"))
        (folder / name).chmod(0o755)
        for license in ("LICENSE-APACHE", "LICENSE-MIT"):
            (folder / ("uv-" + license)).write_bytes(package.read(f"uv-{UV}.dist-info/licenses/{license}"))


def notices(metadata, triple):
    """Keep the notices for dependencies shipped on this platform, including crate source links."""
    nodes = {node["id"]: node for node in metadata["resolve"]["nodes"]}
    todo = [metadata["resolve"]["root"]]
    dependencies = set()
    while todo:
        current = todo.pop()
        if current in dependencies:
            continue
        dependencies.add(current)
        for dep in nodes[current]["deps"]:
            if any(kind["kind"] is None for kind in dep["dep_kinds"]):
                todo.append(dep["pkg"])
    sections = [f"MoonGen desktop dependencies for {triple}\nuv {UV} https://github.com/astral-sh/uv "
                "(see runtime/uv-LICENSE-APACHE and runtime/uv-LICENSE-MIT)"]
    texts = {}
    for pkg in metadata["packages"]:
        if pkg["id"] not in dependencies or not (pkg["source"] or "").startswith("registry+"):
            continue
        folder = Path(pkg["manifest_path"]).parent
        name = pkg["name"] + " " + pkg["version"]
        files = sorted(f for f in folder.iterdir() if f.is_file() and not f.is_symlink() and
                       re.match(r"^(license|copying|copyright|notice)([._-]|$)", f.name, re.I))
        info = [name, pkg["license"] or "", f"https://crates.io/crates/{pkg['name']}/{pkg['version']}"]
        if not files:
            info.extend(pkg["authors"])
        sections.append("\n".join(info))
        for file in files:
            texts.setdefault(file.read_text("utf-8", errors="replace").strip(), []).append(f"{name} ({file.name})")
    sections.extend("\n".join(names) + "\n\n" + text for text, names in texts.items())
    return "\n\n----------------------------------------\n\n".join(sections) + "\n"


def build(target):
    windows = target == "windows-x64"
    cross = sys.platform == "linux" and windows
    if cross:
        triple = "x86_64-pc-windows-gnu"
    elif windows and os.name == "nt":
        triple = "x86_64-pc-windows-msvc"
    elif not windows and sys.platform == "linux":
        triple = "x86_64-unknown-linux-gnu"
    else:
        raise ValueError("Use Linux for linux-x64, or Windows or Linux with MinGW for windows-x64.")
    env = os.environ.copy()
    flags = (env["CARGO_ENCODED_RUSTFLAGS"].split("\x1f") if env.get("CARGO_ENCODED_RUSTFLAGS")
             else env.pop("RUSTFLAGS", "").split())
    cargo = Path(env.get("CARGO_HOME", Path.home() / ".cargo")).resolve()
    flags += [f"--remap-path-prefix={cargo}=/cargo", f"--remap-path-prefix={ROOT}=/moongen"]
    if triple.endswith("msvc"):
        flags.append("-Ctarget-feature=+crt-static")
    env["CARGO_ENCODED_RUSTFLAGS"] = "\x1f".join(flags)
    args = ["--release", "--locked"]
    if cross:
        args += ["--target", triple]
    else:
        subprocess.run(["cargo", "test", *args], check=True, cwd=TAURI, env=env)
    subprocess.run(["cargo", "build", *args], check=True, cwd=TAURI, env=env)
    metadata = json.loads(subprocess.check_output(
        ["cargo", "metadata", "--locked", "--format-version", "1", "--filter-platform", triple], cwd=TAURI, env=env))
    output = Path(metadata["target_directory"]) / (triple if cross else "") / "release"
    dest = STAGE / target
    stage_uv(target, dest / "runtime")
    ext = ".exe" if windows else ""
    shutil.copyfile(output / ("moongen" + ext), dest / ("MoonGen" + ext))
    (dest / ("MoonGen" + ext)).chmod(0o755)
    if cross:  # MSVC links WebView2Loader statically.
        shutil.copyfile(output / "WebView2Loader.dll", dest / "WebView2Loader.dll")
    (dest / "NATIVE-NOTICES.txt").write_text(notices(metadata, triple), encoding="utf-8", newline="\n")
