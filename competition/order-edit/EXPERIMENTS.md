# Order Edit experiments

## Final multi-turn comparison

The selected checkpoint is a rank-16 language-only LoRA trained with Halo 1.3.0 on one Modal H100. It used training seed 111, 240 steps, and 1,200 rule-generated turns: 800 ordinary examples plus 400 follow-up examples. The pinned BF16 base is `mistralai/Ministral-3-8B-Instruct-2512-BF16` at `fb3313d27dd71163eb24636a1845883489b542f2`. The selected adapter SHA-256 is `39c177d9479c0663d1b34db819f9f713ebd5644b9af8c2d666567f5788654f28`.

We compared three training seeds on a 48-conversation branching-development set at inference seed 42, then selected seed 111 before scoring the separate challenge. The frozen challenge has 60 conversations, 12 menu groups, and 156 turns per inference seed. Its 80 distinct normalized messages have no exact match in the training or development fixtures. Challenge SHA-256: `c427bfc2c1d3f337b39e3775112d330808faf9f9769321a43d5cb7a5f43b303b`.

| Challenge metric | Prompted base | Original adapter | Selected multi-turn adapter |
|---|---:|---:|---:|
| Exact final receipts | 86/180 (47.78%) | 113/180 (62.78%) | 158/180 (87.78%) |
| All turns correct | 48/180 | 100/180 | 158/180 |
| Wrong receipt mutations | 121/468 (25.85%) | 112/468 (23.93%) | 36/468 (7.69%) |
| Premature edits on clarification turns | 68/216 (31.48%) | 74/216 (34.26%) | 14/216 (6.48%) |
| Unnecessary questions on clear turns | 33/252 (13.10%) | 0/252 | 0/252 |

The three models used the same vLLM 0.32.0 service, prompt, scoped receipt executor, and decoding settings: inference seeds 17, 42, and 111; temperature 0.2; eight concurrent conversations per model. The 158/180 figure is 158 correct receipts over 60 cases and three inference reruns of one selected checkpoint; it is not a result from three independently trained selected checkpoints. [Seed 17](https://modal.com/apps/itsmunib2021/main/ap-Q20ha1MmHaGq6azce6HmTd) · [Seed 42](https://modal.com/apps/itsmunib2021/main/ap-pTGcSAOt4CxcrZNU96fkoE) · [Seed 111](https://modal.com/apps/itsmunib2021/main/ap-KujTp9zSFf08KfHGiXtyfZ).

## Additional checks

On the original 20-pair fresh set with a separate catalog, the prompted base passed 14/60 pairs across three inference seeds; the selected adapter passed 47/60. On a small 24-item general spot check repeated at the same seeds, accuracy was 63/72 for the base and 69/72 for the adapter. These are project-authored checks, not independent validation.

An additional 10-conversation AI-authored stress fixture has 21 turns. At inference seed 42, the base got 5/10 final receipts and the selected adapter got 7/10. This single-seed fixture is supplemental, excluded from the headline result, and does not replace independently authored bilingual data.

## Earlier ordinary-versus-paired experiment

The first experiment compared ordinary and paired-example SFT with training seed 42 on the 50-pair pilot and 20-pair fresh set. Across inference seeds 17, 42, and 111, ordinary SFT scored 109/150 pilot pairs and 45/60 fresh pairs; paired SFT scored 91/150 and 40/60. This was the earlier checkpoint selection; the later multi-turn checkpoint above is the final entry. The two datasets contained 1,200 rule-generated examples each, with the same training budget. The fresh wording and catalog were authored separately from the generator, but by the project team.

The first study exposed the safety failure that motivated the follow-up: with two kinds of corn on the draft, an ambiguous request to remove one corn cup caused the ordinary adapter to choose one without asking. The later training emphasizes clarification, resolution, cancellation, and replacement turns. It reduces this failure on the frozen challenge, though project-authored cases cannot establish real merchant performance.

## Artifacts and reproduction

The challenge summary preserves counts by model, branch, and inference seed. The development summary shows the checkpoint-selection comparison. `clean-challenge-rerun.json` records an empty-cache rerun of the base and adapter on the same held-out challenge. The dataset card records every released fixture and its provenance.

From the Halo 1.3.0 training image, reproduce the selected recipe with:

```bash
python OrderEdit/reproduce.py --method multiturn --seed 111
```

Use the pinned base, adapter, and dataset revisions and the `judge_run.py` command in `competition/submission.yaml` for the three-seed score. The public [Order Edit Space](https://huggingface.co/spaces/MunibUrRehman/order-edit) includes the replay, writeup, and artifact links.
