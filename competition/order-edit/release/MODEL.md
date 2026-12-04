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

# Order Edit · Ministral 3 8B LoRA

Order Edit was trained with White Circle Halo 1.3.0 for the Mistral post-training track. It interprets draft order changes in Roman Urdu, English, and mixed language. It can edit a draft, ask which item the customer means, or leave the receipt unchanged. A separate executor checks quantities and calculates prices from the catalog.

The pinned BF16 base is mistralai/Ministral-3-8B-Instruct-2512-BF16 at fb3313d27dd71163eb24636a1845883489b542f2. Training used rank-16 LoRA on text attention and MLP projections, with 240 steps and one NVIDIA H100 on Modal. The 1,200 training turns were rule-generated from draft carts and bilingual customer messages.

On the 20-pair fresh authored set, the prompted base passed 23.3% of pairs and the adapter passed 75.0%, averaged across three inference seeds. The adapter performed a wrong edit in 3 of 15 ambiguous fresh reruns. The adapter is intended for a draft workflow with human confirmation before an actual order is sent.

Load it with PEFT against the pinned base or serve it as a text LoRA with vLLM. [Halo](https://github.com/whitecircle/halo) · [Base model](https://huggingface.co/mistralai/Ministral-3-8B-Instruct-2512-BF16)
