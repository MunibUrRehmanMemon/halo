# Order Edit

Order Edit turns Roman Urdu, English, and mixed-language customer messages into safe changes to a draft food order. It handles edits, clarifications, cancellations, and a new request after a cancellation. A deterministic executor applies structured decisions to item quantities and recalculates the receipt. The product demo replays recorded model outputs; it does not transmit or place orders.

## Competition result

On 60 project-authored challenge conversations across three inference seeds, the Halo-trained multi-turn adapter matched 158/180 final receipts (87.8%), compared with 86/180 (47.8%) for the prompted Ministral base and 113/180 for the original adapter. Premature edits on clarification turns fell from 68/216 for the base and 74/216 for the original adapter to 14/216 for the selected adapter. All three used the same vLLM 0.32.0 service, prompt, receipt executor, and decoding settings.

The evaluation cases were authored within this project, and training examples were rule-generated. Independent-speaker evaluation and real merchant outcomes remain unmeasured. Use the receipt validator and human confirmation before an order is sent.

## Train and reproduce

The selected recipe uses one H100, Halo 1.3.0, a rank-16 language-only LoRA, 1,200 training rows (800 ordinary and 400 follow-up turns), 240 steps, and training seed 111. From the root of this Halo checkout inside the competition image:

```bash
python OrderEdit/reproduce.py --method multiturn --seed 111
```

This regenerates the data and runs the Halo SFT recipe. The measured adapter and run details are in [`competition/order-edit`](../competition/order-edit/EXPERIMENTS.md); the final scoring command and pinned public artifact revisions are in [`competition/submission.yaml`](../competition/submission.yaml).

## Public artifacts

- [Interactive replay and writeup](https://huggingface.co/spaces/MunibUrRehman/order-edit)
- [Adapter checkpoint](https://huggingface.co/MunibUrRehman/order-edit-ministral3-8b)
- [Training and evaluation dataset](https://huggingface.co/datasets/MunibUrRehman/order-edit-data)
- [Competition code and evidence](https://github.com/MunibUrRehmanMemon/halo/tree/work/OrderEdit)

## Team and platforms

Team lead: @MunibUrRehmanMemon. Modal H100 workers ran the three training seeds and the same-service evaluation jobs; each selected-recipe training loop took about three minutes, excluding cold start and model download. A private Modal volume held checkpoints during development. Hugging Face hosts the public adapter, data, and static replay. The base model is `mistralai/Ministral-3-8B-Instruct-2512-BF16` at revision `fb3313d27dd71163eb24636a1845883489b542f2`.
