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
---

# Order Edit data

The White Circle Halo Competition training files contain synthetic bilingual customer requests and executable cart decisions. A sample includes chat messages, task family, scenario group, pair side, source, and sampling method. The ordinary and paired files each have 1,200 rows and are separate experimental recipes. The multi-turn recipe uses 800 ordinary examples and 400 follow-up examples at the same total size. All three use the deterministic generator with seed 20261204.

The evaluation files cover the original 50 authored pairs, 20 pairs with a fresh catalog, and 12 two-turn conversations. The fresh wording and catalog were authored separately from the generator and locked before viewing the tuned predictions. The same project authored the tests. Results should be checked with independent speakers and real merchant decision patterns before deployment.

The TSV decision format uses an item ID and final quantity for an edit, a question mark before a comma-separated list of candidate IDs for clarification, and a hyphen for no change. A quantity of zero removes a line. A pair passes only when both decisions are correct.

`branching-dev.jsonl` contains 48 project-authored conversations in 12 scenario groups. Within a group, the customer resolves a clarification, cancels it, starts a new ambiguous request, or makes the same initial request against a clear cart. We used this set for model selection. No exact normalized customer message or product name appears in both this set and either the ordinary or multi-turn training file.

`challenge-heldout.jsonl` adds 60 project-authored conversations in 12 new scenario groups. Its 80 distinct normalized turns have no exact matches in the training or branching development files. The challenge includes repeated questions and customers who make another edit after cancelling. We froze this file before its first model run. Its SHA-256 is `c427bfc2c1d3f337b39e3775112d330808faf9f9769321a43d5cb7a5f43b303b`.
