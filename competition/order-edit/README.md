# Order Edit

The pilot tests whether a model can interpret order corrections in Roman Urdu and English. Fifty authored pairs cover changes to quantity, clarification, negation, substitutions and corrections within a message. This is a development set. Reserve fresh scenarios and independently authored conversations for the final evaluation.

The model returns an edit with final item quantities, a clarification with item IDs, or a no-op. The receipt checker applies valid edits and calculates totals from catalog prices. It treats repeat deliveries with the same message ID as a single turn in an in-memory session.

## Run the pilot

Requires Python 3.10 or later and uses the standard library.

```powershell
python OrderEdit/pilot.py --validate
```

That validates the 100 labeled cases and the local receipt replay check. To score a model, first start a vLLM server on a supported GPU host using the competition's prescribed image. Serve `mistralai/Ministral-3-8B-Instruct-2512-BF16` for the base run and provide the endpoint below. The optional `ORDER_EDIT_API_KEY` environment variable is for a service API key if the server requires one. Promotional codes belong in their provider's redemption flow.

```powershell
python OrderEdit/pilot.py --url http://127.0.0.1:8000 --seed 42 --output results/base-42.json
```

The report includes per-case judgments and the count of pairs where both cases pass. Divide `correct_pairs` by `pairs` for paired accuracy, `wrong_edit` by `ambiguous` for the rate of wrong edits on ambiguous turns, and `needless_question` by `clear` for the rate of needless questions. Use the same endpoint settings and prompts for base and tuned runs. The current pilot tests an individual decision per case. A follow-up turn after a clarification belongs in the next evaluation stage.

## Competition integration

This pilot can be copied into the private Halo work repo when the official setup is complete. Use `ft-mistral`. The reproducibility recipe starts with a GPU smoke test on the 1.3.0 stack. The official 8B example uses full-weight SFT, and the 14B example provides a language-only LoRA target pattern to test on the 8B checkpoint. Pin the model revision and record the actual GPU and image after the pilot run. [Halo competition model notes](https://github.com/whitecircle/halo/blob/competition/agent-docs/models/ministral3.md)

From the Halo checkout root, with this directory copied in as `OrderEdit`, run the following on a supported GPU host.

```bash
python OrderEdit/smoke_data.py
whitehalo launch sft OrderEdit/smoke.yaml
```

The generated rows use a different catalog and are only for checking the training path. Halo completed all 20 steps on one H100 on December 4, 2026, and saved a LoRA adapter. The reload check served that adapter through vLLM and produced four scored responses.

## Run on Modal

Once the Modal CLI is authorized, launch training and evaluation from the competition checkout root. Put the fixtures in the directory named by `ORDER_EDIT_DATA_DIR`, or set `ORDER_EDIT_DATASET_ID` and `ORDER_EDIT_DATASET_REVISION` for a published bundle.

```powershell
$env:PYTHONUTF8 = '1'
modal run OrderEdit/modal_run.py --task baseline --seed 42
modal run OrderEdit/modal_run.py --task smoke
modal run OrderEdit/modal_run.py --task reload
modal run OrderEdit/modal_run.py --task ordinary
modal run OrderEdit/modal_run.py --task paired
modal run OrderEdit/modal_run.py --task compare --seed 42
```

Each job requests one H100 and has a 35-minute timeout, with no automatic retries. The baseline runs vLLM on loopback inside the job and returns the report to the local `results` directory. The smoke test saves an adapter to the workspace volume. The jobs use the pinned public Ministral revision and competition 1.3.0 images. [Halo on Modal](https://whitecircle.com/halo/docs/modal)

The comparison uses the same few-shot prompt and the same vLLM server for the base and both tuned checkpoints. It evaluates the original 50 pairs and 20 newly authored pairs with a separate catalog. The second set was written before the tuned predictions were viewed. Both sets are author-written and need an independent speaker-authored set before making claims about merchant chats.

## Reproduce the training inputs

```powershell
python OrderEdit/training_data.py --method ordinary --output OrderEdit/results/ordinary.jsonl
python OrderEdit/training_data.py --method paired --output OrderEdit/results/paired.jsonl
```

Each dataset contains 1,200 examples across five families. Both runs use the same base revision, recipe, step count and LoRA rank. The paired version includes both sides of a scenario with shared context. The ordinary version draws the two sides from independent scenarios. This compares two sampling strategies at the same example and step budget. It uses the same supervised objective for both.

## First baseline

With seed 42, the prompted base model passed 13 of 50 pairs and 50 of 100 individual cases. It mutated the draft in all 10 cases whose reference answer asked a clarifying question. Only one prediction failed the decision validator. The other errors came from interpreting a message or choosing an action. The paired result is from an authored development set and one seed.

For example, with two chicken rolls and two beef rolls, “Ek roll kam kar do” caused the model to remove a chicken roll. With only chicken rolls in the cart, the same response was correct. Keep this kind of cart-dependent contrast central in the training examples and hold out independently written chats to check generalization. [Baseline run](https://modal.com/apps/itsmunib2021/main/ap-rtcVNHkB5Csala537xi1OV)

The follow-up uses a stronger common prompt and compares two trained adapters over three evaluation seeds. See [experiment results](EXPERIMENTS.md) for the measured comparison, adapter checksum and reproducibility details.

## Demo and judge rerun

```powershell
python OrderEdit/demo_server.py
```

Open http://127.0.0.1:8765 for the replay. The default scenario shows a premature edit by the prompted base and a clarification from the adapter. Use the answer button to replay the second turn. Set the server's VLLM_SERVER_URL and ORDER_EDIT_SERVED_NAME to use the optional live comparison. The public Static Space uses the recorded replay.

For a judge rerun, use version 0.32.0 of the vLLM server from the official Halo 1.3.0 serving image. Serve the BF16 base at the pinned revision and register the adapter as order-edit-ordinary. The base revision and hardware used here are in modal_run.py and the submission manifest. The common serving arguments are below. The model and adapter path should be resolvable by the server.

```bash
vllm serve mistralai/Ministral-3-8B-Instruct-2512-BF16 \
  --revision fb3313d27dd71163eb24636a1845883489b542f2 \
  --config-format hf --load-format safetensors --max-model-len 2048 \
  --generation-config vllm --limit-mm-per-prompt '{"image":0}' --enforce-eager \
  --enable-lora --max-lora-rank 16 \
  --lora-modules order-edit-ordinary=/path/to/adapter
export VLLM_SERVER_URL=http://127.0.0.1:8000
python OrderEdit/judge_eval.py --model order-edit-ordinary --seed 42 --output judge-results.json
```

## Judge rerun from an empty workspace

Inside the Halo 1.3.0 vLLM 0.32.0 image on H100, use the public repositories and their commit SHAs from the final manifest.

```bash
python OrderEdit/judge_run.py \
  --dataset DATASET_REPO --dataset-revision DATASET_SHA \
  --adapter MODEL_REPO --adapter-revision MODEL_SHA --output-dir /tmp/order-edit-judge
```

The command serves both models through one vLLM process and records per-turn decisions, original suite scores, receipt safety counts, general checks, and elapsed time. It defaults to inference seeds 17, 42 and 111. Use `--seed 42` for a single pass. Provide `--dataset-dir` and `--adapter-dir` to use exact local copies. It runs the challenge fixture when present and falls back to the development fixture in older bundles. Pass `--branching-cases bilingual-blind.jsonl` to score an independently written set on both models. Add `--branching-only` to score just the conversation set.

## Multi-turn experiment

The selected checkpoint and original reports remain available as the reference. The equal-example-budget experiment uses 800 ordinary single-turn examples and 400 follow-up examples in the same 240-step LoRA recipe.

```bash
python OrderEdit/reproduce.py --method multiturn --seed 42 --output /tmp/order-edit-multiturn
```

The other training seeds are 17 and 111. Each is a separate training run. In Modal, `--task train-multiturn` runs all three. Use `--task compare-multiturn` with `ORDER_EDIT_DATA_DIR` pointing to the development fixtures, including `branching-dev.jsonl`. See the [independent evaluation instructions](BLIND-EVAL.md) for the held-out assessment.

Use the base model ID instead of the adapter alias for the baseline, and repeat with seeds 17 and 111. In a release checkout, pass the public dataset repository with --dataset or point ORDER_EDIT_DATA_DIR to its downloaded files. The command scores both paired suites, draft conversations, and the small general check. The underlying model call accepts an optional ORDER_EDIT_API_KEY from the environment for an authenticated endpoint.
