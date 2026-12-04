"""Regenerate the training rows and reproduce the selected Halo LoRA checkpoint."""

import argparse
from pathlib import Path
import subprocess
import sys
import tempfile

from pilot import MODEL

MODEL_REVISION = "fb3313d27dd71163eb24636a1845883489b542f2"
PROJECT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    from huggingface_hub import snapshot_download

    cache = snapshot_download(MODEL, revision=MODEL_REVISION, token=False,
                              ignore_patterns=["consolidated.safetensors"])
    output = args.output.resolve() if args.output else Path(tempfile.mkdtemp(prefix="order-edit-checkpoint-"))
    with tempfile.TemporaryDirectory(prefix="order-edit-training-") as work:
        dataset = Path(work) / "training.jsonl"
        config = Path(work) / "sft.yaml"
        recipe = (PROJECT / "sft.yaml").read_text(encoding="utf-8")
        config.write_text(recipe.replace("./OrderEdit/train-data.jsonl", dataset.as_posix(), 1),
                          encoding="utf-8")
        subprocess.run([sys.executable, str(PROJECT / "training_data.py"), "--method", "ordinary",
                        "--output", str(dataset)], check=True)
        subprocess.run(["halo", "launch", "sft", str(config), "--",
                        f"--model_name_or_path={cache}", f"--output_dir={output}"],
                       cwd=PROJECT.parent, check=True)
    print(f"Saved checkpoint under {output}", flush=True)


if __name__ == "__main__":
    main()
