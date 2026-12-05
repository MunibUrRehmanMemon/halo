"""Prepare separate GitHub, Hub model, Hub dataset and Static Space folders."""

import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

from build_demo import build

ROOT = Path(__file__).resolve().parent
SEEDS = (17, 42, 111)
FILES = (
    ".gitignore", "LICENSE", "pilot.py", "receipt.py", "conversation.py",
    "judge_eval.py", "data_files.py",
    "training_data.py", "sft.yaml", "smoke.yaml", "smoke_data.py", "modal_run.py",
    "reproduce.py", "compare_reports.py", "demo_server.py", "build_demo.py", "prepare_release.py",
    "multiturn_data.py", "branching_eval.py", "compare_multiturn.py", "judge_run.py", "test_conversation.py",
)
DATA = ("pilot.tsv", "fresh.tsv", "fresh_catalog.json", "dialogues.tsv", "branching-dev.jsonl")
SECRET_FORMATS = re.compile(
    r"hf_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|gh[pousr]_[A-Za-z0-9]{30,}|"
    r"sk-(?:proj-|or-v1-)?[A-Za-z0-9_-]{35,}|-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----|"
    r"whitecircle\.com/halo/competition/credits\?[^\s]+"
)


def dump(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def additional_results(reports):
    output = {}
    traces = {}
    for model in ("base", "ordinary"):
        dialogue = Counter()
        general = {}
        traces[model] = {}
        for seed in SEEDS:
            file = reports / f"{model}-additional-decision-{seed}.json"
            report = json.loads(file.read_text(encoding="utf-8"))
            dialogue.update(report["dialogues"]["total"])
            traces[model][seed] = report["dialogues"]["examples"]
            for name, stat in report["general"].items():
                general.setdefault(name, Counter()).update(stat)
        output[model] = {"dialogues": dialogue, "general": general}
    return output, traces


def verify_public_tree(root):
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        if path.name.startswith(".env") or path.suffix in (".dpapi", ".pem", ".key", ".pt", ".pyc"):
            raise ValueError(f"Forbidden release file: {path.relative_to(root)}")
        if path.suffix not in (".safetensors", ".png"):
            if SECRET_FORMATS.search(path.read_text(encoding="utf-8")):
                raise ValueError(f"Possible secret in {path.relative_to(root)}")


def verify_github_tree(root):
    size = 0
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        if path.name in DATA or path.suffix in (".jsonl", ".safetensors"):
            raise ValueError(f"Dataset or weight in the GitHub bundle: {path.relative_to(root)}")
        file_size = path.stat().st_size
        if file_size >= 10_000_000:
            raise ValueError(f"File reaches Halo's size limit: {path.relative_to(root)}")
        size += file_size
    if size >= 100_000_000:
        raise ValueError("GitHub bundle reaches Halo's total size limit")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--adapter", type=Path, required=True)
    parser.add_argument("--inputs", type=Path, required=True,
                        help="Folder containing the evaluation fixtures, results, and demo/README.md")
    args = parser.parse_args()
    root = args.output.resolve()
    inputs = args.inputs.resolve(strict=True)
    tracked_docs = ROOT.parent / "competition" / "order-edit"
    if root == ROOT or ROOT in root.parents:
        parser.error("put staged artifacts outside the tracked OrderEdit source")
    targets = {name: root / name for name in ("github", "model", "dataset", "space")}
    for target in targets.values():
        target.mkdir(parents=True, exist_ok=True)
    project = targets["github"] / "OrderEdit"
    project.mkdir(exist_ok=True)
    docs = targets["github"] / "competition" / "order-edit"
    docs.mkdir(parents=True, exist_ok=True)
    reports = inputs / "results"
    build(reports)
    for name in FILES:
        shutil.copyfile(ROOT / name, project / name)
    shutil.copytree(ROOT / "demo", project / "demo", dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("README.md"))
    shutil.copytree(tracked_docs, docs, dirs_exist_ok=True)
    evidence = project / "evidence"
    evidence.mkdir(exist_ok=True)
    shutil.copyfile(reports / "three-seed-summary.json", evidence / "three-seed-summary.json")
    for seed in SEEDS:
        for suite in ("pilot", "fresh"):
            source = reports / f"compare-{suite}-{seed}.json"
            shutil.copyfile(source, evidence / source.name)
    extra, trajectories = additional_results(reports)
    dump(evidence / "dialogue-and-general-summary.json", extra)
    dump(targets["dataset"] / "order-edit-traces.json", trajectories)
    reproduced = json.loads((reports / "reproduced-ordinary-all-decision-42.json")
                            .read_text(encoding="utf-8"))
    dump(evidence / "reproduction-summary.json", {
        "seed": reproduced["seed"],
        "pilot": reproduced["pilot"]["total"],
        "fresh": reproduced["fresh"]["total"],
        "dialogues": reproduced["dialogues"]["total"],
        "general": reproduced["general"],
    })
    for name in ("adapter_config.json", "adapter_model.safetensors"):
        shutil.copyfile(args.adapter / name, targets["model"] / name)
    shutil.copytree(ROOT / "evidence", evidence, dirs_exist_ok=True)
    shutil.copyfile(tracked_docs / "release" / "MODEL.md", targets["model"] / "README.md")
    shutil.copyfile(tracked_docs / "release" / "DATASET.md", targets["dataset"] / "README.md")
    for name in DATA:
        shutil.copyfile(inputs / name, targets["dataset"] / name)
    for method in ("ordinary", "paired", "multiturn"):
        subprocess.run([sys.executable, str(ROOT / "training_data.py"), "--method", method,
                        "--output", str(targets["dataset"] / f"{method}.jsonl")], check=True)
    shutil.copytree(ROOT / "demo", targets["space"], dirs_exist_ok=True)
    shutil.copyfile(inputs / "demo" / "README.md", targets["space"] / "README.md")
    for target in targets.values():
        verify_public_tree(target)
    verify_github_tree(targets["github"])
    config_root = targets["model"] / "adapter_model.safetensors"
    with config_root.open("rb") as file:
        weights_hash = hashlib.file_digest(file, "sha256").hexdigest()
    if weights_hash != "896751da44ca8bfc72c154757838d2aea7169539d5259950d0635ceda6a9abbf":
        raise ValueError("Adapter checksum differs from the measured checkpoint")
    print(json.dumps({"staged": str(root), "dialogues": extra, "weights_sha256": weights_hash},
                     indent=2))


if __name__ == "__main__":
    main()
