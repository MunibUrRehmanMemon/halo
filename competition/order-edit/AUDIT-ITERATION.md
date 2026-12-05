# Audit follow-up

The original checkpoint and reports are pinned in commit `d0707d50`. The benchmark results in the submission manifest refer to that checkpoint and its original single-turn protocol.

## Corrections

- A follow-up can explicitly keep the pending request or replace it with the latest message. A question with invalid scope leaves the draft and pending request intact. Edit and no-change decisions apply only the receipt action, so unrelated scope metadata cannot block a valid edit.
- Receipt scoring now counts incorrect state changes on clear requests as well as premature edits on ambiguous requests. The new dialogue scorer checks what actually happened to the receipt after each turn.
- The judge launcher takes pinned model and dataset revisions or staged local copies. It evaluates the unmodified base and the adapter on one server and writes both run summaries and per-turn records.
- The recorded demo includes the corn-cup conversation where the original adapter makes a premature edit. The examples are recorded results from the original protocol.

## Selection before independent evaluation

The development fixture has 48 conversations from 12 groups of imagined menus. Each group has an answer, cancellation, replacement and clear control. This is a project-authored development set.

Compare the prompted base, frozen adapter and every multi-turn training seed on the same inference settings. Select among eligible candidates using incorrect mutations first and all-turn correctness second. A candidate must improve final receipt accuracy and reduce incorrect mutations relative to the frozen adapter, at a minimum preserving accuracy on the clear control. Use the original fresh set and small general check as regression checks. Open the independent test only after fixing the choice and report every training seed. Carry forward the frozen adapter if the evidence for the new recipe is mixed.

## Challenge results

Training seed 111 passed the development criteria. With the corrected executor at inference seed 42, it matched 44/48 final receipts with five wrong mutations, compared with 34/48 and 25 for the original adapter. The other two training seeds matched 39/48 and 40/48. We then scored the selected checkpoint, the prompted base and the original adapter against the same 60 challenge conversations at inference seeds 17, 42 and 111. [Development results](../../OrderEdit/evidence/multiturn-development-summary.json)

| Model | Final receipts | All turns correct | Wrong mutations | Premature edits |
|---|---:|---:|---:|---:|
| Prompted base | 86/180 | 48/180 | 121/468 | 68/216 |
| Original adapter | 113/180 | 100/180 | 112/468 | 74/216 |
| Multi-turn adapter | 158/180 | 158/180 | 36/468 | 14/216 |

The improvement in final receipt accuracy against the original adapter was 25 percentage points. A paired bootstrap over the 12 menu groups gave a 95% interval of +14.4 to +37.8 points. These intervals describe variation across the authored groups. The original adapter made some premature edits with the new scope prompt. This result uses the corrected executor for every model. The current private submission draft uses the multi-turn adapter.

The judge workflow was tested against local copies of the staged model and dataset in a fresh Modal H100 with an empty cache and no checkpoint volume. The prompted baseline and multi-turn adapter repeated their seed-42 results of 33 and 53 correct final receipts in 127.2 seconds. See [the clean run evidence](../../OrderEdit/evidence/clean-challenge-rerun.json).

The remaining evaluation uses conversations written by a separate author without consulting the project's example wording. See [the author worksheet](BLIND-EVAL.md).
