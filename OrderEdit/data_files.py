"""Resolve development files or the public competition dataset."""

import os
from pathlib import Path


def data_file(name):
    directory = Path(os.environ.get("ORDER_EDIT_DATA_DIR", Path(__file__).parent))
    path = directory / name
    if path.is_file():
        return path
    repo = os.environ.get("ORDER_EDIT_DATASET_ID")
    if not repo:
        raise FileNotFoundError(f"Missing {name}. Set ORDER_EDIT_DATASET_ID or ORDER_EDIT_DATA_DIR.")
    from huggingface_hub import hf_hub_download
    return Path(hf_hub_download(
        repo, name, repo_type="dataset", revision=os.environ.get("ORDER_EDIT_DATASET_REVISION"),
        token=False,
    ))
