"""Keep offline startup limited to the components the installer downloads."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

import model_files


class ModelTest(unittest.TestCase):
    def test_shared_subset_and_missing_shard(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ("model_index.json", "scheduler/scheduler_config.json", "tokenizer/tokenizer.json",
                         "text_encoder/config.json", "text_encoder/a.safetensors", "transformer/config.json",
                         "transformer/model.safetensors", "vae/config.json", "vae/model.safetensors"):
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).touch()
            hub = Mock()
            hub.snapshot_download.return_value = directory
            with patch.dict(sys.modules, {"huggingface_hub": hub}):
                self.assertEqual(model_files.model_path(download=True), root)
                hub.snapshot_download.assert_called_with(model_files.MODEL, allow_patterns=model_files.COMPONENTS,
                                                         local_files_only=False)
                self.assertEqual(model_files.model_path(), root)
                hub.snapshot_download.assert_called_with(model_files.MODEL, allow_patterns=model_files.COMPONENTS,
                                                         local_files_only=True)
                (root / "text_encoder/model.safetensors.index.json").write_text(json.dumps({
                    "weight_map": {"first": "a.safetensors", "second": "b.safetensors"}
                }))
                with self.assertRaisesRegex(FileNotFoundError, "b.safetensors"):
                    model_files.model_path()
