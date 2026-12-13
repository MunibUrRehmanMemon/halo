"""Package the minimal source needed to regenerate the Order Edit adapter."""

import argparse
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parent
SOURCES = (
    "reproduce.py",
    "training_data.py",
    "multiturn_data.py",
    "pilot.py",
    "receipt.py",
    "conversation.py",
    "data_files.py",
    "sft.yaml",
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    target = args.output.resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for name in SOURCES:
            archive.write(ROOT / name, f"OrderEdit/{name}")
    print(f"Wrote {target} with {len(SOURCES)} source files")


if __name__ == "__main__":
    main()
