"""Use the same subset of the public Klein repository for setup and offline launches."""
import json
from pathlib import Path

MODEL = "black-forest-labs/FLUX.2-klein-4B"
COMPONENTS = ["model_index.json", "scheduler/*", "text_encoder/*", "tokenizer/*", "transformer/*", "vae/*"]


def model_path(download=False, progress=None):
    from huggingface_hub import snapshot_download

    # An unfiltered lookup would also require the alternate checkpoint and sample photos.
    extra = {"tqdm_class": progress} if progress else {}
    root = Path(snapshot_download(MODEL, allow_patterns=COMPONENTS, local_files_only=not download, **extra))
    needed = ["model_index.json", "scheduler/scheduler_config.json", "tokenizer/tokenizer.json",
              "text_encoder/config.json", "transformer/config.json", "vae/config.json"]
    for folder in ("text_encoder", "transformer", "vae"):
        weights = list((root / folder).glob("*.safetensors"))
        if not weights:
            raise FileNotFoundError(f"Missing {folder} weights. Run setup again to resume.")
        for index in (root / folder).glob("*.safetensors.index.json"):
            for shard in set(json.loads(index.read_text("utf-8"))["weight_map"].values()):
                needed.append(f"{folder}/{shard}")
    for name in needed:
        if not (root / name).is_file():
            raise FileNotFoundError(f"Missing {name}. Run setup again to resume.")
    return root
