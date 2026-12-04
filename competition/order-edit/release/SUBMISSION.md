# Order Edit

## Track

- Track ft-mistral
- Model mistralai/Ministral-3-8B-Instruct-2512-BF16
- Best-use track Modal
- Team lead @MunibUrRehmanMemon
- Public fork branch work

## What changed and why

Order Edit interprets Roman Urdu and English order amendments. It returns an edit, a clarification, or no change, and a deterministic receipt checker applies the decision. Halo trained two language-only LoRA adapters on rule-generated data. Ordinary supervised fine-tuning produced the strongest checkpoint across both authored evaluation sets.

## Result

Fresh paired accuracy reached 75.0%, compared with 23.3% for the prompted base. Pilot paired accuracy reached 72.7%, compared with 28.0%. The fresh wrong-edit rate on ambiguous turns fell from 53.3% to 20.0%. Two-turn conversation accuracy rose from 41.7% to 83.3%. Both models used the same vLLM service, prompt and decoding settings across three inference seeds.

## How to reproduce

```bash
python OrderEdit/reproduce.py
```

The selected checkpoint used one H100 and 240 Halo steps at training seed 42. The training loop took about three minutes excluding cold start and model download.

## What it builds on

White Circle Halo and the Mistral AI Ministral 3 8B BF16 release.

## Limits

Training rows are synthetic and evaluation cases were authored within the project. Independently collected conversations and live merchant outcomes remain unmeasured.

## Acknowledgment

- Rules read and accepted by <!-- participant confirmation and date required -->
