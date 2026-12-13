---
license: apache-2.0
task_categories:
- text-generation
language:
- ur
- en
tags:
- roman-urdu
- structured-output
- halo
- white-circle-competition
---

# Order Edit data

This release supports the White Circle Halo Competition post-training entry. It contains synthetic bilingual order requests, generated training examples, and project-authored evaluation fixtures. It contains no customer records.

`order-edit-repro-kit.zip` is a compact snapshot of the public training entrypoint, generator, and Halo recipe. The manifest's training command downloads this public code bundle so it also works from Halo's base commit, where the competition-specific `OrderEdit/` source tree is not present.

## Training data

`ordinary.jsonl`, `paired.jsonl`, and `multiturn.jsonl` each contain 1,200 rule-generated examples with chat messages, task family, scenario group, pair side, source, and sampling method. The selected multi-turn recipe has 800 ordinary examples and 400 follow-up examples. All recipes use deterministic generation with seed `20261204`; the candidate checkpoint was trained for 240 steps with training seed 111.

## Evaluation data

- `challenge-heldout.jsonl`: 60 two-turn conversations in 12 new menu groups. Its 80 distinct normalized turns have no exact match in the training or branching-development files. The fixture was frozen before the first challenge score; SHA-256: `c427bfc2c1d3f337b39e3775112d330808faf9f9769321a43d5cb7a5f43b303b`.
- `branching-dev.jsonl`: 48 development conversations in 12 scenario groups, used for model selection.
- `pilot.tsv` and `fresh.tsv`: the original 50 authored pairs and 20 pairs with a separate catalog.
- `dialogues.tsv`: short two-turn conversations; `fresh_catalog.json` supplies the separate menu.
- `supplemental-eval.jsonl`: 10 AI-authored supplemental conversations (21 turns), scored once at inference seed 42. This is a small supplemental stress check, not independent-speaker validation and not part of the headline result. The accompanying `supplemental-eval-results.json` records both models' outcomes.
- `order-edit-traces.json`: example-level predictions and reference decisions for the released evaluation suites.

The headline challenge result is 158/180 exact final receipts for the selected adapter and 86/180 for the prompted base across inference seeds 17, 42, and 111. These are project-authored tests, so they do not establish generalization to independently collected merchant conversations. Do not treat the files as real order data.

## Decision format

The tabular receipt format uses an item ID and final quantity for an edit, `?` followed by candidate IDs for clarification, and `-` for no change. Quantity zero removes a line. A paired case passes only when both decisions are correct.

The [training and scoring code](https://github.com/MunibUrRehmanMemon/halo/tree/work/OrderEdit) and [interactive replay](https://huggingface.co/spaces/MunibUrRehman/order-edit) are public. The base model is [Ministral 3 8B BF16](https://huggingface.co/mistralai/Ministral-3-8B-Instruct-2512-BF16).
