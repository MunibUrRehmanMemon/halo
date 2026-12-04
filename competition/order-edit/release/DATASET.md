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

The training files contain synthetic bilingual customer requests and executable cart decisions. A sample includes chat messages, task family, scenario group, pair side, source, and sampling method. The ordinary and paired files each have 1,200 rows and are separate experimental recipes. Both come from a deterministic generator with seed 20261204. The project used synthetic data throughout.

The evaluation files cover the original 50 authored pairs, 20 pairs with a fresh catalog, and 12 two-turn conversations. The fresh wording and catalog were authored separately from the generator and locked before viewing the tuned predictions. The same project authored the tests. Results should be checked with independent speakers and real merchant decision patterns before deployment.

The TSV decision format uses an item ID and final quantity for an edit, a question mark before a comma-separated list of candidate IDs for clarification, and a hyphen for no change. A quantity of zero removes a line. A pair passes only when both decisions are correct.
