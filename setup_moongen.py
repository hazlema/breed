"""Install MoonGen into a private .venv. Run with Python 3.12."""
import argparse
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
HOME = Path(os.environ.get("MOONGEN_HOME") or ROOT).resolve()
ENV = HOME / ".venv"
PYTHON = ENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
CPU_MARKER = ENV / "moongen-cpu"


def run(*args):
    subprocess.run(args, cwd=ROOT, check=True)


def phase(name, message):
    # Fixed messages only. No raw pip output, local paths or URLs go into the WebView.
    if os.environ.get("MOONGEN_DESKTOP"):
        print("MOONGEN_STAGE " + name, flush=True)
    print(message, flush=True)


def prepare_model():
    """Use a complete cache without asking the Hub for a newer revision."""
    from model_files import model_path
    try:
        model_path()
        return
    except (OSError, ValueError, KeyError):
        pass
    if not os.environ.get("MOONGEN_DESKTOP"):
        model_path(download=True)
        return

    # The Hub's default subclass disables updates when stdout is a pipe.
    # The launcher consumes machine-readable byte counts instead of a terminal bar.
    from tqdm import tqdm

    class Transfer(tqdm):
        def display(self, *args, **kwargs):
            # The Hub can report both network and reconstruction counters.
            if self.unit == "B" and self.n and not (self.desc or "").startswith("Reconstruct"):
                print(f"MOONGEN_BYTES {int(self.n)}", flush=True)

    model_path(download=True, progress=Transfer)


def install(cpu):
    HOME.mkdir(parents=True, exist_ok=True)
    if PYTHON.is_file() and not (ENV / "pyvenv.cfg").is_file():
        raise SystemExit("Cannot identify the Python environment in .venv.")
    # If interrupted during ensurepip, rerun venv in place without clearing the folder.
    if not PYTHON.is_file() or not PYTHON.with_name("pip.exe" if os.name == "nt" else "pip").is_file():
        # A symlink to a managed Python can otherwise create a venv with an invalid home.
        run(Path(sys.executable).resolve(), "-m", "venv", ENV)
    build = "cpu" if cpu else "cu128"
    pip = [PYTHON, "-s", "-m", "pip", "--disable-pip-version-check", "--no-input"]
    phase("torch", "Installing PyTorch for " + ("CPU" if cpu else "NVIDIA CUDA"))
    run(*pip, "install", "--index-url", f"https://download.pytorch.org/whl/{build}",
        f"torch==2.11.0+{build}")
    if not cpu:
        run(PYTHON, "-s", "-c", "from setup_moongen import check_cuda; check_cuda()")
    phase("packages", "Installing the MoonGen drawing engine")
    run(*pip, "install", "-r", "requirements.txt")
    run(*pip, "check")
    if cpu:
        CPU_MARKER.touch()
    else:
        CPU_MARKER.unlink(missing_ok=True)
    phase("model", "Preparing FLUX.2 Klein 4B in the Hugging Face cache (about 16 GB on first use).")
    run(PYTHON, "-s", "-c", "from setup_moongen import prepare_model; prepare_model()")


def check_cuda():
    import torch
    if not torch.cuda.is_available():
        phase("cuda_missing", "CUDA is unavailable. Check your NVIDIA driver or choose CPU.")
        raise SystemExit("Use setup_moongen.py --cpu to switch to the CPU build.")


def check_environment():
    """Run in the app environment. No downloads, model load or artwork changes."""
    os.environ["HF_HUB_OFFLINE"] = "1"
    import torch
    from diffusers import Flux2KleinPipeline
    from model_files import model_path

    if not CPU_MARKER.is_file():
        check_cuda()
    try:
        model_path()
    except (OSError, ValueError, KeyError) as exc:
        phase("model_missing", "Missing model components. Run setup again to resume.")
        raise SystemExit(1) from exc


def check():
    if not PYTHON.is_file():
        raise SystemExit("No .venv found. Run setup_moongen.py without --check first.")
    phase("verify", "Checking MoonGen offline")
    run(PYTHON, "-s", "-c", "from setup_moongen import check_environment; check_environment()")
    print("MoonGen is ready. Start with", r".\run.ps1" if os.name == "nt" else "./run.sh")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--cpu", action="store_true", help="install the slower CPU build and use it on every launch")
    actions.add_argument("--check", action="store_true", help="check this installation offline without changing it")
    args = parser.parse_args()
    if sys.version_info[:2] != (3, 12) or sys.maxsize <= 2**32:
        parser.error("Use 64-bit Python 3.12 to set up MoonGen.")
    try:
        if not args.check:
            install(args.cpu)
        check()
    except subprocess.CalledProcessError as error:
        raise SystemExit(error.returncode) from None


if __name__ == "__main__":
    main()
