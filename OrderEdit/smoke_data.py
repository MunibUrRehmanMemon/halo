"""Write a small SFT dataset for checking the Halo training pipeline."""

import json
from pathlib import Path

from pilot import gold_decision, prompt_messages
from receipt import apply_decision

catalog = {
    "u7": {"name": "Imli sharbat", "price_pkr": 140},
    "w9": {"name": "Kokum sharbat", "price_pkr": 150},
}


def rows():
    for quantity in range(2, 10):
        cart = {"u7": quantity, "w9": 2}
        examples = [
            (f"Imli sharbat ek aur add karo, abhi {quantity} hain.", f"u7={quantity+1}"),
            (f"Imli sharbat {quantity} hi theek hain, kokum bhi theek.", "-"),
            (f"Abhi imli {quantity} hain. Aik imli nikaal ke kokum daal do.",
             f"u7={quantity-1},w9=3"),
            (f"{quantity} imli aur do kokum likhe hain. Aik sharbat kam kar do.", "?u7,w9"),
        ]
        for message, label in examples:
            decision = gold_decision(label)
            apply_decision(catalog, cart, decision)
            messages = prompt_messages(catalog, cart, message)
            messages.append({"role": "assistant", "content": json.dumps(decision)})
            yield {"messages": messages}


if __name__ == "__main__":
    path = Path(__file__).with_name("smoke-data.jsonl")
    samples = list(rows())
    with path.open("w", encoding="utf-8", newline="\n") as file:
        for sample in samples:
            file.write(json.dumps(sample, ensure_ascii=False) + "\n")
    print(f"Wrote {len(samples)} smoke rows to {path}")
