---
license: apache-2.0
base_model: mistralai/Ministral-3-8B-Instruct-2512-BF16
library_name: peft
pipeline_tag: text-generation
tags:
- halo
- roman-urdu
- lora
---

# Order Edit · Multi-turn Ministral 3 8B LoRA

This adapter was trained with White Circle Halo for the Halo Competition Mistral post-training track. It interprets Roman Urdu, English and mixed-language order changes. It can change a draft, keep it as is, or ask which item the customer means. When a new request needs clarification, it can replace the outstanding question. A receipt executor validates item IDs and quantities and calculates prices from the catalog.

The starting point is `mistralai/Ministral-3-8B-Instruct-2512-BF16` at `fb3313d27dd71163eb24636a1845883489b542f2`. This is the rank-16 language-only adapter trained for 240 steps with Halo 1.3.0 on one Modal H100, using training seed 111. The 1,200-row dataset uses 800 single-turn examples and 400 examples with pending clarifications. Both groups are rule-generated.

Use the Order Edit evaluation prompt and schemas with PEFT or vLLM. The adapter still makes some wrong changes. It is intended to populate a draft receipt for human confirmation. The evaluation includes project-authored conversations with no customer records.

On 60 project-authored challenge conversations replayed with three inference seeds, the base matched 86/180 final receipts, the original adapter matched 113/180, and this adapter matched 158/180. Premature changes dropped from 68/216 for the base to 14/216. These results use the same receipt executor for all three models. Independent speaker evaluation is pending.
