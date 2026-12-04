"""Run the Order Edit pilot and Halo smoke test on a private Modal job."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
from urllib.error import URLError
from urllib.request import urlopen

import modal

from pilot import MODEL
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
    })
)
for name in ("pilot.py", "receipt.py", "data_files.py", "pilot.tsv", "fresh.tsv", "fresh_catalog.json",
             "conversation.py", "judge_eval.py", "dialogues.tsv", "reproduce.py"):
    base_image = base_image.add_local_file(PROJECT / name, f"{REMOTE}/{name}")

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
             "sft.yaml", "reproduce.py"):
    train_image = train_image.add_local_file(PROJECT / name, f"{REMOTE}/{name}")


def wait_for_server(server, url):
    deadline = time.monotonic() + 20 * 60
    while time.monotonic() < deadline:
        if server.poll() is not None:
            raise RuntimeError(f"vLLM exited with code {server.returncode}")
        try:
            with urlopen(f"{url}/health", timeout=2) as response:
                if response.status == 200:
                    return
        except (URLError, TimeoutError):
            pass
        time.sleep(2)
    raise TimeoutError("vLLM did not become ready within 20 minutes")


@app.function(image=base_image, gpu="H100", volumes={"/mnt/order-edit": volume},
              timeout=35 * 60, retries=0)
def evaluate(seed: int, variants: tuple[str, ...], suites: tuple[str, ...] = ("pilot",),
             limit_pairs: int = 0) -> dict:
    url = "http://127.0.0.1:8000"
    executable = shutil.which("vllm")
    if executable is None:
        raise RuntimeError("vLLM is missing from the image PATH")
    print(f"Serving with {executable}")
    command = [
        executable, "serve", MODEL, "--revision", MODEL_REVISION,
        "--host", "127.0.0.1", "--port", "8000", "--max-model-len", "2048",
        "--generation-config", "vllm", "--limit-mm-per-prompt", '{"image": 0}',
        "--enforce-eager", "--config-format", "hf", "--load-format", "safetensors",
    ]
    adapters = {"smoke": "checkpoint-20", "paired": "checkpoint-240",
                "ordinary": "checkpoint-240", "reproduced-ordinary": "checkpoint-240"}
    tuned = [tag for tag in variants if tag in adapters]
    if tuned:
        volume.reload()
        command += ["--enable-lora", "--max-lora-rank", "16", "--lora-modules"]
        for tag in tuned:
            path = Path("/mnt/order-edit/checkpoints") / tag / adapters[tag]
            if not (path / "adapter_config.json").is_file():
                raise FileNotFoundError(f"Missing adapter configuration in {path}")
            command.append(f"order-edit-{tag}={path}")
    reports = {suite: {} for suite in suites}
    with tempfile.TemporaryDirectory() as folder, subprocess.Popen(command) as server:
        try:
            wait_for_server(server, url)
            output = Path(folder) / "report.json"
            for suite in suites:
                for tag in variants:
                    model = f"order-edit-{tag}" if tag in adapters else MODEL
                    script = "judge_eval.py" if suite in ("additional", "all") else "pilot.py"
                    task_args = (["--mode", suite] if script == "judge_eval.py"
                                 else ["--prompt", "decision", "--suite", suite])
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
            if server.poll() is None:
                server.terminate()
                try:
                    server.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    server.kill()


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


@app.local_entrypoint()
def main(task: str = "baseline", seed: int = 42):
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
    else:
        raise ValueError("Choose baseline, smoke, reload, ordinary, paired, compare, final, verify-recipe or verify-score")
    for suite, variants in reports.items():
        for tag, report in variants.items():
            output = PROJECT / "results" / f"{tag}-{suite}-decision-{seed}.json"
            output.parent.mkdir(exist_ok=True)
            output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
            print(f"Saved {output}")
