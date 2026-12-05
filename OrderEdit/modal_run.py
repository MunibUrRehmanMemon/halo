"""Run the Order Edit pilot and Halo smoke test on a private Modal job."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import modal

from pilot import MODEL
from judge_run import serving_command, stop_server, wait_for_server
from reproduce import MODEL_REVISION

PROJECT = Path(__file__).resolve().parent
REMOTE = "/workspace/OrderEdit"
REGISTRY = "public.ecr.aws/whitecircle/halo"
app = modal.App("halo-order-edit")
volume = modal.Volume.from_name("halo-order-edit", create_if_missing=True, version=2)

base_image = (
    modal.Image.from_registry(f"{REGISTRY}:vllm-0.32.0-1.3.0", add_python="3.12")
    .entrypoint([])
    .run_commands(
        "/usr/local/bin/python -m pip install modal==1.7.0",
        "command -v vllm",
    )
    .env({
        "HF_HOME": "/mnt/order-edit/hf",
        "PYTHONPATH": f"/opt/vllm_patches:/opt/nccl_compat:{REMOTE}",
        **{key: os.environ[key] for key in ("ORDER_EDIT_DATASET_ID", "ORDER_EDIT_DATASET_REVISION")
           if key in os.environ},
    })
)
for name in ("pilot.py", "receipt.py", "data_files.py", "conversation.py", "judge_eval.py",
             "reproduce.py", "branching_eval.py", "judge_run.py"):
    base_image = base_image.add_local_file(PROJECT / name, f"{REMOTE}/{name}")
fixture_dir = Path(os.environ.get("ORDER_EDIT_DATA_DIR", PROJECT))
for name in ("pilot.tsv", "fresh.tsv", "fresh_catalog.json", "dialogues.tsv", "branching-dev.jsonl",
             "challenge-heldout.jsonl"):
    fixture = fixture_dir / name
    if fixture.is_file():
        base_image = base_image.add_local_file(fixture, f"{REMOTE}/{name}")

judge_image = base_image
if bundle := os.environ.get("ORDER_EDIT_JUDGE_BUNDLE"):
    judge_image = judge_image.add_local_dir(Path(bundle) / "dataset", "/judge/dataset")
    judge_image = judge_image.add_local_dir(Path(bundle) / "model", "/judge/adapter")

train_image = (
    modal.Image.from_registry(f"{REGISTRY}:hopper-1.3.0")
    .entrypoint([])
    .pip_install("whitehalo==1.3.0")
    .env({
        "HF_HOME": "/mnt/order-edit/hf",
        "HALO_IN_CONTAINER": "1",
        "PYTHONPATH": f"{REMOTE}:/workspace",
        "PYTORCH_CUDA_ALLOC_CONF": "expandable_segments:True",
    })
)
for name in ("pilot.py", "receipt.py", "data_files.py", "smoke_data.py", "smoke.yaml", "training_data.py",
             "sft.yaml", "reproduce.py", "multiturn_data.py", "conversation.py"):
    train_image = train_image.add_local_file(PROJECT / name, f"{REMOTE}/{name}")


@app.function(image=base_image, gpu="H100", volumes={"/mnt/order-edit": volume},
              timeout=35 * 60, retries=0)
def evaluate(seed: int, variants: tuple[str, ...], suites: tuple[str, ...] = ("pilot",),
             limit_pairs: int = 0) -> dict:
    url = "http://127.0.0.1:8000"
    adapters = {"smoke": "checkpoint-20", "paired": "checkpoint-240",
                "ordinary": "checkpoint-240", "reproduced-ordinary": "checkpoint-240"}
    adapters.update({f"multiturn-{training_seed}": "checkpoint-240" for training_seed in (17, 42, 111)})
    tuned = [tag for tag in variants if tag in adapters]
    paths = {}
    if tuned:
        volume.reload()
        for tag in tuned:
            path = Path("/mnt/order-edit/checkpoints") / tag / adapters[tag]
            if not (path / "adapter_config.json").is_file():
                raise FileNotFoundError(f"Missing adapter configuration in {path}")
            paths[f"order-edit-{tag}"] = path
    reports = {suite: {} for suite in suites}
    with tempfile.TemporaryDirectory() as folder, subprocess.Popen(serving_command(8000, paths)) as server:
        try:
            wait_for_server(server, url)
            output = Path(folder) / "report.json"
            for suite in suites:
                for tag in variants:
                    model = f"order-edit-{tag}" if tag in adapters else MODEL
                    if suite in ("additional", "all"):
                        script, task_args = "judge_eval.py", ["--mode", suite]
                    elif suite == "branching":
                        script, task_args = "branching_eval.py", []
                    elif suite == "challenge":
                        script, task_args = "branching_eval.py", [
                            "--cases", f"{REMOTE}/challenge-heldout.jsonl", "--workers", "8"]
                    else:
                        script, task_args = "pilot.py", ["--prompt", "decision", "--suite", suite]
                    arguments = [sys.executable, f"{REMOTE}/{script}", "--url", url,
                                 "--seed", str(seed), "--model", model, "--output", str(output),
                                 *task_args]
                    if limit_pairs:
                        arguments.extend(["--limit-pairs", str(limit_pairs)])
                    print(f"Scoring {tag} on {suite} with seed {seed}")
                    subprocess.run(arguments, check=True)
                    reports[suite][tag] = json.loads(output.read_text(encoding="utf-8"))
            return reports
        finally:
            stop_server(server)


@app.function(image=train_image, gpu="H100", volumes={"/mnt/order-edit": volume},
              timeout=35 * 60, retries=0)
def train(method: str) -> list[str]:
    from huggingface_hub import snapshot_download

    pinned_model = snapshot_download(MODEL, revision=MODEL_REVISION,
                                     ignore_patterns=["consolidated.safetensors"])
    if method == "smoke":
        config = "smoke.yaml"
        subprocess.run([sys.executable, f"{REMOTE}/smoke_data.py"], check=True)
    elif method in ("paired", "ordinary"):
        config = "sft.yaml"
        subprocess.run([
            sys.executable, f"{REMOTE}/training_data.py", "--method", method,
            "--output", f"{REMOTE}/train-data.jsonl",
        ], check=True)
    else:
        raise ValueError("Unknown training method")
    output = Path("/mnt/order-edit/checkpoints") / method
    subprocess.run([
        "whitehalo", "launch", "sft", f"{REMOTE}/{config}",
        f"--model_name_or_path={pinned_model}", f"--output_dir={output}",
    ], cwd="/workspace", check=True)
    adapters = sorted(str(path.relative_to(output)) for path in output.rglob("adapter_config.json"))
    if not adapters:
        raise RuntimeError("Halo exited without saving a LoRA adapter")
    volume.commit()
    return adapters


@app.function(image=train_image, gpu="H100", volumes={"/mnt/order-edit": volume},
              timeout=35 * 60, retries=0)
def verify_recipe():
    import hashlib

    output = Path("/mnt/order-edit/checkpoints/reproduced-ordinary")
    subprocess.run([sys.executable, f"{REMOTE}/reproduce.py", "--output", str(output)],
                   cwd="/workspace", check=True)
    weights = output / "checkpoint-240" / "adapter_model.safetensors"
    with weights.open("rb") as file:
        checksum = hashlib.file_digest(file, "sha256").hexdigest()
    volume.commit()
    return {"bytes": weights.stat().st_size, "sha256": checksum}


@app.function(image=train_image, gpu="H100", volumes={"/mnt/order-edit": volume},
              timeout=35 * 60, retries=0)
def train_multiturn(seed: int):
    output = Path("/mnt/order-edit/checkpoints") / f"multiturn-{seed}"
    subprocess.run([sys.executable, f"{REMOTE}/reproduce.py", "--output", str(output),
                    "--method", "multiturn", "--seed", str(seed)], cwd="/workspace", check=True)
    if not (output / "checkpoint-240" / "adapter_model.safetensors").is_file():
        raise FileNotFoundError(f"Missing trained weights for seed {seed}")
    volume.commit()
    return seed


@app.function(image=judge_image, gpu="H100", timeout=45 * 60, retries=0)
def clean_judge(seed: int, branching_only: bool = False):
    with tempfile.TemporaryDirectory() as cache, tempfile.TemporaryDirectory() as output:
        subprocess.run([sys.executable, f"{REMOTE}/judge_run.py", "--dataset-dir", "/judge/dataset",
                        "--adapter-dir", "/judge/adapter", "--output-dir", output, "--seed", str(seed),
                        *(["--branching-only"] if branching_only else [])],
                       env={**os.environ, "HF_HOME": cache}, check=True)
        return {file.name: json.loads(file.read_text(encoding="utf-8")) for file in Path(output).glob("*.json")}


@app.local_entrypoint()
def main(task: str = "baseline", seed: int = 42, candidate: int = 111):
    if task in ("clean-judge", "clean-challenge"):
        if not os.environ.get("ORDER_EDIT_JUDGE_BUNDLE"):
            raise ValueError("Set ORDER_EDIT_JUDGE_BUNDLE to the staged dataset and model folders")
        output = PROJECT / "results" / f"{task}-{seed}"
        output.mkdir(parents=True, exist_ok=True)
        for name, report in clean_judge.remote(seed, task == "clean-challenge").items():
            (output / name).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(f"Saved {output}")
        return
    if task == "train-multiturn":
        print("Completed multi-turn training seeds:", list(train_multiturn.map([17, 42, 111])))
        return
    if task in ("smoke", "ordinary", "paired"):
        print("Adapters saved in the private Modal volume:", train.remote(task))
        return
    if task == "verify-recipe":
        print(json.dumps(verify_recipe.remote()))
        return
    if task == "baseline":
        reports = evaluate.remote(seed, ("base",))
    elif task == "reload":
        reports = evaluate.remote(seed, ("smoke",), limit_pairs=2)
    elif task == "compare":
        reports = evaluate.remote(seed, ("base", "ordinary", "paired"), ("pilot", "fresh"))
    elif task == "final":
        reports = evaluate.remote(seed, ("base", "ordinary"), ("additional",))
    elif task == "verify-score":
        reports = evaluate.remote(seed, ("reproduced-ordinary",), ("all",))
    elif task in ("compare-multiturn", "compare-receipts"):
        suites = ("branching", "additional", "fresh") if task == "compare-multiturn" else ("branching", "additional")
        reports = evaluate.remote(seed, ("base", "ordinary", "multiturn-17", "multiturn-42",
                                         "multiturn-111"), suites)
    elif task == "challenge":
        if candidate not in (17, 42, 111):
            raise ValueError("Choose a multi-turn training seed: 17, 42 or 111")
        reports = evaluate.remote(seed, ("base", "ordinary", f"multiturn-{candidate}"), ("challenge",))
    else:
        raise ValueError("Choose baseline, smoke, reload, ordinary, paired, compare, final, verify-recipe or verify-score")
    for suite, variants in reports.items():
        for tag, report in variants.items():
            report_dir = PROJECT / "results"
            if task == "compare-receipts":
                report_dir /= "receipt-scope"
            output = report_dir / f"{tag}-{suite}-decision-{seed}.json"
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
            print(f"Saved {output}")
