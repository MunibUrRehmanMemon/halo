# Order Edit experiments

**December 4, 2026.** Carry forward the ordinary-SFT adapter. It was the best checkpoint on both authored sets in this comparison.

| Model | Pilot paired accuracy | Fresh paired accuracy | Pilot wrong edits | Fresh wrong edits |
|---|---:|---:|---:|---:|
| Prompted Ministral 3 8B | 28.0% | 23.3% | 18/30 | 8/15 |
| Ordinary SFT | **72.7%** | **75.0%** | **9/30** | **3/15** |
| Paired-example SFT | 60.7% | 66.7% | 13/30 | 9/15 |

Each percentage averages the same cases across seeds 17, 42 and 111. The pilot has 50 pairs and the fresh set has 20. A pair passes only if both decisions pass. Wrong edits count mutations on turns whose reference answer asks a question. The ordinary-SFT model asked zero needless questions across 375 unambiguous predictions. The training seeds were fixed at 42. These are three inference reruns of the same checkpoints.

The ordinary adapter gained 44.7 points on the pilot and 51.7 points on the fresh set. A paired bootstrap that resamples scenario pairs and keeps their three seed outcomes together gives 95% intervals of +30.0 to +58.7 and +30.0 to +71.7 points, respectively. These intervals describe variability across the authored cases. The fresh set uses newly written messages and a separate catalog. It was written before the tuned predictions were viewed and has the same authoring process as the pilot.

## What changed in the receipt

With two regular chais and two doodh pattis, “Chai mein se aik kam” made the base remove a regular chai at seed 42. The ordinary adapter asked which kind. When the message specified doodh patti, both models reduced it by one. The adapter also had a measurable failure. With one butter corn variety and one masala corn variety on the draft, it picked masala when asked to remove one unspecified corn cup. The base correctly asked which kind on that case.

## Run details

- **Model.** `mistralai/Ministral-3-8B-Instruct-2512-BF16`, revision `fb3313d27dd71163eb24636a1845883489b542f2`. Halo 1.3.0 rank-16 language-only LoRA, 240 steps on one Modal H100 per checkpoint. The trainer logged 161.9 seconds for ordinary and 158.9 for paired, excluding setup and downloads. Both processed 960 training examples. The ordinary run saw 26,192 unmasked output tokens and the paired run saw 26,212. [Ordinary training](https://modal.com/apps/itsmunib2021/main/ap-iLuRcex9G4SdKc5pcLxslV) · [Paired training](https://modal.com/apps/itsmunib2021/main/ap-G9dQShbdHgbL77vDUvE1z2)
- **Data.** Each file contains 1,200 rule-generated examples with 240 per task family. Ordinary sampling uses independent scenarios and paired sampling shares context between variants. Absolute action counts differ slightly across draws, with 64 and 49 no-ops, respectively, and 120 clarification examples in each. The experiment measures the performance of these two recipes. The training data uses a separate menu and item-ID scheme from either evaluation set.
- **Inference.** Base and adapters ran on the same one-H100 vLLM 0.32.0 service using the Halo 1.3.0 serving image, the same few-shot prompt, JSON schema and sampling settings. [Seed 17](https://modal.com/apps/itsmunib2021/main/ap-sSXZmtRiHiNHHFsn3U9j3Z) · [Seed 42](https://modal.com/apps/itsmunib2021/main/ap-usGI5SJWfqPsXFDCVK0bcQ) · [Seed 111](https://modal.com/apps/itsmunib2021/main/ap-fHcxllqrMWWBjvatgbyQQ1)
- **Adapter.** The ordinary adapter weighs 89,199,976 bytes and has 476 tensors. Local export weights SHA-256 is `896751da44ca8bfc72c154757838d2aea7169539d5259950d0635ceda6a9abbf`. The downloaded adapter config references the exact Hugging Face model and revision. The original checkpoint remains in the private Modal workspace volume.

Run `compare_reports.py` on the base and both tuned reports for a single suite and seed. Per-case results and comparison JSON files are in the local `results` folder. The three-seed summary preserves raw numerators and denominators.

## Next experiment

Freeze this checkpoint for comparison. Collect independently written chats with unfamiliar wording, incomplete context, multiple variants of one item, and multi-turn clarification. Add those cases to a fresh review set with bilingual annotation. To improve on the ordinary checkpoint, try preference pairs that explicitly reject plausible but unsupported edits on ambiguous turns and reward direct action on their resolvable counterparts. Measure the change in wrong edits and needless questions separately and check general instruction following and tool use.

## Conversation and general checks

In the 12 authored two-turn conversations, replayed at the same three seeds, the ordinary adapter passed **30 of 36** conversations front to back, compared with **15 of 36** for the base. Premature mutations fell from 15 to 3 across 33 ambiguous-turn reruns. Each model saw its own draft and any outstanding question on the second turn.

On 24 short multiple-choice items, repeated three times, the base scored 63/72 and the adapter 66/72. Math went from 15/18 to 18/18. Knowledge, instruction following, and tool selection were unchanged at 18/18, 12/18, and 18/18. Tool selection tests check the choice of operation from text. This is a small spot check.

## Independent retrain

The same 240-step recipe regenerated the exact training dataset and produced a second adapter with a different weights checksum. At inference seed 42, this retrain passed 35/50 pilot pairs and 10/20 fresh pairs. The prompted base passed 15/50 and 5/20, and the selected checkpoint passed 36/50 and 15/20 at that seed. The retrain passed 4/12 two-turn conversations against 5/12 for the base and 10/12 for the selected checkpoint. The selected adapter has a measured multi-turn gain. That gain did not repeat in this retrain. [Retrain job](https://modal.com/apps/itsmunib2021/main/ap-QBAAXKuIBwnjSP2BdRyjw5) · [Retrain evaluation](https://modal.com/apps/itsmunib2021/main/ap-1dLHdVH2uXI6WqZQioLRvf)
