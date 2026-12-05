"""Serve a pinned base and adapter, then score both from the same checkout."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from urllib.error import URLError
from urllib.request import urlopen

from pilot import MODEL
from reproduce import MODEL_REVISION

PROJECT = Path(__file__).resolve().parent
ADAPTER_NAME = "order-edit-adapter"


def serving_command(port, adapters):
    command = [
        "vllm", "serve", MODEL, "--revision", MODEL_REVISION,
        "--host", "127.0.0.1", "--port", str(port), "--max-model-len", "2048",
        "--generation-config", "vllm", "--limit-mm-per-prompt", '{"image": 0}',
        "--enforce-eager", "--config-format", "hf", "--load-format", "safetensors",
    ]
    if adapters:
        command += ["--enable-lora", "--max-lora-rank", "16", "--lora-modules"]
        command.extend(f"{name}={path}" for name, path in adapters.items())
    return command


def wait_for_server(server, url):
    deadline = time.monotonic() + 20 * 60
    while time.monotonic() < deadline and server.poll() is None:
        try:
            with urlopen(f"{url}/health", timeout=2) as response:
                if response.status == 200:
                    return
        except (URLError, TimeoutError):
            pass
        time.sleep(2)
    raise RuntimeError(f"vLLM did not become ready, return code {server.poll()}")


def stop_server(server):
    if server.poll() is None:
        server.terminate()
        try:
            server.wait(timeout=15)
        except subprocess.TimeoutExpired:
            server.kill()
            server.wait()


def artifact(path, repo, revision, repo_type):
    if path is not None:
        return path.resolve(strict=True)
    from huggingface_hub import snapshot_download

    return Path(snapshot_download(repo, revision=revision, repo_type=repo_type, token=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("dataset", "adapter"):
        source = parser.add_mutually_exclusive_group(required=True)
        source.add_argument(f"--{option}", help="Public Hugging Face repo ID")
        source.add_argument(f"--{option}-dir", type=Path, help="Local copy of the artifact")
        parser.add_argument(f"--{option}-revision", help="Hugging Face commit SHA")
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--branching-cases", type=Path, help="Evaluate an explicit held-out file instead of the bundle's development fixture")
    parser.add_argument("--branching-workers", type=int, default=8)
    parser.add_argument("--branching-only", action="store_true")
    parser.add_argument("--seed", type=int, action="append")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    if args.branching_workers < 1:
        parser.error("--branching-workers must be positive")
    for repo, revision in ((args.dataset, args.dataset_revision), (args.adapter, args.adapter_revision)):
        if repo and not re.fullmatch("[0-9a-f]{40}", revision or ""):
            parser.error(f"Supply a 40-character Hugging Face revision for {repo}")
    start = time.monotonic()
    dataset = artifact(args.dataset_dir, args.dataset, args.dataset_revision, "dataset")
    adapter = artifact(args.adapter_dir, args.adapter, args.adapter_revision, "model")
    for name in ("adapter_config.json", "adapter_model.safetensors"):
        if not (adapter / name).is_file():
            raise FileNotFoundError(adapter / name)
    with (adapter / "adapter_model.safetensors").open("rb") as weights:
        adapter_hash = hashlib.file_digest(weights, "sha256").hexdigest()
    branching = args.branching_cases.resolve(strict=True) if args.branching_cases else dataset / "challenge-heldout.jsonl"
    if args.branching_cases is None and not branching.is_file():
        branching = dataset / "branching-dev.jsonl"
    if args.branching_only and not branching.is_file():
        parser.error("the branching fixture is missing")
    suites = [("branching", "branching_eval.py")]
    if not args.branching_only:
        suites.insert(0, ("main", "judge_eval.py"))
    args.output_dir.mkdir(parents=True, exist_ok=True)
    url = f"http://127.0.0.1:{args.port}"
    env = {**os.environ, "ORDER_EDIT_DATA_DIR": str(dataset)}
    runs = []
    with subprocess.Popen(serving_command(args.port, {ADAPTER_NAME: adapter})) as server:
        try:
            wait_for_server(server, url)
            for seed in args.seed or (17, 42, 111):
                reports = {}
                metrics = {}
                for tag, model in (("base", MODEL), ("adapter", ADAPTER_NAME)):
                    metrics[tag] = {}
                    for name, script in suites:
                        if name == "branching" and not branching.is_file():
                            continue
                        output = args.output_dir / f"{tag}-{seed}-{name}.json"
                        extra_args = (["--cases", str(branching), "--workers", str(args.branching_workers)]
                                      if name == "branching" else [])
                        subprocess.run([sys.executable, str(PROJECT / script), "--url", url,
                                        "--model", model, "--seed", str(seed), "--output", str(output), *extra_args],
                                       env=env, check=True)
                        reports[f"{tag}_{name}"] = output.name
                        report = json.loads(output.read_text(encoding="utf-8"))
                        if name == "main":
                            metrics[tag] = {suite: report[suite]["total"]
                                            for suite in ("pilot", "fresh", "dialogues")}
                            metrics[tag]["general"] = report["general"]
                        else:
                            metrics[tag]["branching"] = report["total"]
                            metrics[tag]["branching_dataset_sha256"] = report["dataset_sha256"]
                runs.append({"seed": seed, "reports": reports, "metrics": metrics})
        finally:
            stop_server(server)
    summary = {"base_revision": MODEL_REVISION, "adapter_revision": args.adapter_revision, "adapter_sha256": adapter_hash,
               "dataset_revision": args.dataset_revision, "runs": runs,
               "elapsed_seconds": round(time.monotonic() - start, 1)}
    (args.output_dir / "run.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
