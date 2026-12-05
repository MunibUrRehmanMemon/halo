# Audit follow-up

The original checkpoint and reports are pinned in commit `d0707d50`. The benchmark results in the submission manifest refer to that checkpoint and its original single-turn protocol.

## Corrections

- A follow-up can explicitly keep the pending request or replace it with the latest message. Invalid scope leaves the draft and pending request intact.
- Receipt scoring now counts incorrect state changes on clear requests as well as premature edits on ambiguous requests. The new dialogue scorer checks what actually happened to the receipt after each turn.
- The judge launcher takes pinned model and dataset revisions or staged local copies. It evaluates the unmodified base and the adapter on one server and writes both run summaries and per-turn records.
- The recorded demo includes the corn-cup conversation where the original adapter makes a premature edit. The examples are recorded results from the original protocol.

## Selection before independent evaluation

The development fixture has 48 conversations from 12 groups of imagined menus. Each group has an answer, cancellation, replacement and clear control. This is a project-authored development set.

Compare the prompted base, frozen adapter and every multi-turn training seed on the same inference settings. Select among eligible candidates using incorrect mutations first and all-turn correctness second. A candidate must improve final receipt accuracy and reduce incorrect mutations relative to the frozen adapter, at a minimum preserving accuracy on the clear control. Use the original fresh set and small general check as regression checks. Open the independent test only after fixing the choice and report every training seed. Carry forward the frozen adapter if the evidence for the new recipe is mixed.
