"""Install MoonGen into this copy's .venv. Run with Python 3.12."""
import argparse
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
ENV = ROOT / ".venv"
PYTHON = ENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
CPU_MARKER = ENV / "moongen-cpu"


def run(*args):
    subprocess.run(args, cwd=ROOT, check=True)


def install(cpu):
    if not PYTHON.is_file():
        # A symlink to a managed Python can otherwise create a venv with an invalid home.
        run(Path(sys.executable).resolve(), "-m", "venv", ENV)
    build = "cpu" if cpu else "cu128"
    print("Installing MoonGen dependencies for", "CPU" if cpu else "NVIDIA CUDA", flush=True)
    run(PYTHON, "-m", "pip", "install", "--index-url", f"https://download.pytorch.org/whl/{build}",
        f"torch==2.11.0+{build}")
    run(PYTHON, "-m", "pip", "install", "-r", "requirements.txt")
    run(PYTHON, "-m", "pip", "check")
    if cpu:
        CPU_MARKER.touch()
    else:
        CPU_MARKER.unlink(missing_ok=True)
    print("Downloading FLUX.2 Klein 4B into the Hugging Face cache (about 16 GB on first use).", flush=True)
    run(PYTHON, "-c", "from model_files import model_path; model_path(download=True)")


def check_environment():
    """Run in the app environment. No downloads, model load or artwork changes."""
    os.environ["HF_HUB_OFFLINE"] = "1"
    import torch
    from diffusers import Flux2KleinPipeline
    from model_files import model_path

    if not CPU_MARKER.is_file() and not torch.cuda.is_available():
        raise SystemExit("CUDA is unavailable. Check your NVIDIA driver or run setup with --cpu.")
    try:
        model_path()
    except OSError as exc:
        raise SystemExit("Missing model components. Run setup again to resume.") from exc


def check():
    if not PYTHON.is_file():
        raise SystemExit("No .venv found. Run setup_moongen.py without --check first.")
    run(PYTHON, "-c", "from setup_moongen import check_environment; check_environment()")
    print("MoonGen is ready. Start with", r".\run.ps1" if os.name == "nt" else "./run.sh")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--cpu", action="store_true", help="install the slower CPU build and use it on every launch")
    actions.add_argument("--check", action="store_true", help="check this installation offline without changing it")
    args = parser.parse_args()
    if sys.version_info[:2] != (3, 12):
        parser.error("Use Python 3.12 to set up MoonGen.")
    try:
        if not args.check:
            install(args.cpu)
        check()
    except subprocess.CalledProcessError as error:
        raise SystemExit(error.returncode) from None


if __name__ == "__main__":
    main()
