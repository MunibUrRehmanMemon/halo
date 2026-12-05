# Order Edit

## Track

- Track ft-mistral
- Model mistralai/Ministral-3-8B-Instruct-2512-BF16
- Best-use track Modal
- Team lead @MunibUrRehmanMemon
- Public fork branch work

## What changed and why

Order Edit interprets Roman Urdu and English order amendments. It returns an edit, a clarification, or no change, and a deterministic receipt checker applies the decision. A clarification can carry the original operation into the next turn, be cancelled, or be replaced with a new request. Halo trained a language-only LoRA on a mix of single-turn and follow-up examples.

## Result

On 60 project-authored challenge conversations across three inference seeds, the selected adapter matched 158 of 180 final receipts. The prompted base matched 86 and the original adapter matched 113. The selected model made 14 premature changes in 216 clarification turns, compared with 68 for the base. All models used the same vLLM service, prompts, executor, and decoding settings.

## How to reproduce

```bash
python OrderEdit/reproduce.py --method multiturn --seed 111
```

The selected checkpoint used one H100 and 240 Halo steps at training seed 111. The training loop took about three minutes excluding cold start and model download.

## What it builds on

White Circle Halo and the Mistral AI Ministral 3 8B BF16 release.

## Limits

Training rows are synthetic and evaluation cases were authored within the project. Independently collected conversations and live merchant outcomes remain unmeasured.

## Acknowledgment

- Rules read and accepted by <!-- participant confirmation and date required -->
