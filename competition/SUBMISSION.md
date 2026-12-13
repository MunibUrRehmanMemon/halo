# Order Edit

## Track and model

- Track: `ft-mistral`; partner track: Modal.
- Model: `mistralai/Ministral-3-8B-Instruct-2512-BF16` at `fb3313d27dd71163eb24636a1845883489b542f2`.
- Public fork branch: `work` at [MunibUrRehmanMemon/halo](https://github.com/MunibUrRehmanMemon/halo/tree/work).

## What changed

Order Edit turns Roman Urdu and English order amendments into a structured edit, clarification, or no-op, then checks the decision with a deterministic receipt executor. Its multi-turn flow can resolve, cancel, or replace a pending clarification. Halo trained a language-only rank-16 LoRA on 1,200 rule-generated turns (800 ordinary and 400 follow-up examples), for 240 steps with seed 111 on one H100.

## Result

On 60 project-authored challenge conversations across inference seeds 17, 42, and 111, the selected adapter matched 158/180 final receipts (87.8%); the prompted base matched 86/180 (47.8%). The original adapter matched 113/180. Premature edits on clarification turns were 14/216 for the selected adapter and 68/216 for the base. All models used the same vLLM 0.32.0 service, prompt, receipt executor, and decoding settings. Independent-speaker and live-merchant outcomes remain unmeasured.

## Reproduce

From the Halo 1.3.0 image:

```bash
python OrderEdit/reproduce.py --method multiturn --seed 111
```

The [manifest](submission.yaml) pins the public model and data revisions and gives the one-command scoring invocation for the base and adapter.

## Public artifacts

- Writeup and replay: [Hugging Face Space](https://huggingface.co/spaces/MunibUrRehman/order-edit).
- Adapter: [Hugging Face model](https://huggingface.co/MunibUrRehman/order-edit-ministral3-8b/tree/f39590d70337fa21cec7e419bf31eab1e3962ba0).
- Training and evaluation fixtures: [Hugging Face dataset](https://huggingface.co/datasets/MunibUrRehman/order-edit-data/tree/92c0aaf85c6993362edfacd53cf75207bbb5a78e).
- Code and measured evidence: [public fork, branch `work`](https://github.com/MunibUrRehmanMemon/halo/tree/work).

Builds on White Circle Halo and the Mistral AI Ministral 3 8B BF16 base model. The training data is synthetic and rule-generated; the evaluation conversations were authored within the project. No customer data was used.

## Acknowledgment

- Rules read and accepted by @MunibUrRehmanMemon, 2026-12-04; solo entry.
