"""Generate synthetic order edits with executable labels and a reproducible control."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import random

from pilot import DECISION_PROMPT, gold_decision, prompt_messages
from receipt import apply_decision

MENUS = (
    ("kulfi", "pista kulfi", "malai kulfi"), ("paratha", "meethi paratha", "laccha paratha"),
    ("tikka", "reshmi tikka", "malai tikka"), ("sandwich", "tuna sandwich", "egg sandwich"),
    ("juice", "jamun juice", "anaar juice"), ("pakora", "mirchi pakora", "palak pakora"),
    ("shake", "khajoor shake", "badam shake"), ("kebab", "chapli kebab", "shami kebab"),
    ("kheer", "zafrani kheer", "chawal kheer"), ("pulao", "matar pulao", "yakhni pulao"),
    ("muffin", "berry muffin", "vanilla muffin"), ("halwa", "gajar halwa", "suji halwa"),
    ("biscuit", "coconut biscuit", "jeera biscuit"), ("pizza", "olive pizza", "mushroom pizza"),
)

QUANTITY = (
    ("{a} ek kam kar den", "{a} total ek kar den"),
    ("{a} ka aik minus pls", "{a} ka aik total pls"),
    ("One fewer {a}, please.", "Make it one {a}, please."),
    ("{a} mein se 1 nikalo", "{a} ke bas 1 rakhna"),
    ("{a} ka aik ghata do", "{a} aik hi kar do"),
    ("{a} qty one down, cheers", "{a} qty down to one, cheers"),
)
AMBIGUITY = (
    "Aik {group} kam kardo", "{group} mei se one minus please",
    "Ek {group} nikal dena", "Please take one {group} off",
    "{group} ka ek kam", "1 {group} kam chahye",
    "One fewer {group} thanks", "Aik {group} hatana hai",
)
NEGATION = (
    ("{a} hata do, {b} ko na hataana", "{a} ko na hataana, {b} hata do"),
    ("{a} remove mat krna, sirf {b} remove", "{b} remove mat krna, sirf {a} remove"),
    ("Remove {a}; keep all the {b}.", "Keep all the {a}; remove {b}."),
    ("{a} cancel nahi karna, {b} bhi same", "{a} cancel karna, {b} same"),
)
REPLACEMENT = (
    ("Aik {a} ki jagah {b} pls", "Aik {a} ke saath {b} aur pls"),
    ("Replace one {a} with {b}.", "Add one {b} and keep the {a}."),
    ("{a} ka ek {b} se replace krna", "{a} same, {b} ka ek aur krna"),
    ("Saare {a} hata ke ek {b} dalo", "{a} rakho aur ek {b} bhi dalo"),
)
CORRECTION = (
    ("{a} aik aur. Sorry {a} aik kam.", "{a} aik kam. Sorry {a} aik aur."),
    ("{b} ka ek kam. Actually {a} ka ek kam, {b} same.",
     "{b} ka ek kam. Actually {a} ka bhi ek kam."),
    ("Take off one {a}. Wait, keep the order as it is.",
     "Take off one {a}. Wait, take off one {b} too."),
    ("{a} ka 1 aur. Nahi, {a} total aik.", "{a} ka 1 aur. Haan, current se aik zyada."),
)
FAMILIES = ("quantity", "ambiguity", "negation", "replacement", "correction")


def transitions(family, items, names, quantities, rng):
    a, b = items
    qa, qb = quantities
    if family == "quantity":
        wording = rng.choice(QUANTITY)
        actions = (f"{a}={qa-1}", f"{a}=1")
    elif family == "negation":
        index = rng.randrange(len(NEGATION))
        wording = NEGATION[index]
        actions = [(f"{a}=0", f"{b}=0"), (f"{b}=0", f"{a}=0"),
                   (f"{a}=0", f"{b}=0"), ("-", f"{a}=0")][index]
    elif family == "replacement":
        index = rng.randrange(len(REPLACEMENT))
        wording = REPLACEMENT[index]
        remaining = 0 if index == 3 else qa - 1
        actions = (f"{a}={remaining},{b}={qb+1}", f"{b}={qb+1}")
    else:
        index = rng.randrange(len(CORRECTION))
        wording = CORRECTION[index]
        actions = [(f"{a}={qa-1}", f"{a}={qa+1}"),
                   (f"{a}={qa-1}", f"{a}={qa-1},{b}={qb-1}"),
                   ("-", f"{a}={qa-1},{b}={qb-1}"),
                   (f"{a}=1", f"{a}={qa+1}")][index]
    return [(text.format(a=names[0], b=names[1]), label) for text, label in zip(wording, actions)]


def draw(family, rng):
    group, name_a, name_b = rng.choice(MENUS)
    if rng.randrange(2):
        name_a, name_b = name_b, name_a
    a, b, other = [f"sku{n}" for n in rng.sample(range(100, 1000), 3)]
    _, unrelated, _ = rng.choice([menu for menu in MENUS if menu[0] != group])
    named_items = [(a, name_a), (b, name_b), (other, unrelated)]
    rng.shuffle(named_items)
    catalog = {item: {"name": name, "price_pkr": rng.randrange(80, 500, 10)}
               for item, name in named_items}
    qa, qb = rng.randint(3, 8), rng.randint(2, 7)
    lines = [(a, qa), (b, qb), (other, rng.randint(1, 4))]
    rng.shuffle(lines)
    cart = dict(lines)
    if family == "ambiguity":
        message = rng.choice(AMBIGUITY).format(group=group)
        reduced_cart = {item: qty for item, qty in cart.items() if item != b}
        return [(catalog, cart, message, f"?{a},{b}"),
                (catalog, reduced_cart, message, f"{a}={qa-1}")]
    return [(catalog, cart, message, label)
            for message, label in transitions(family, (a, b), (name_a, name_b), (qa, qb), rng)]


def rows(method, pairs, seed):
    rng = random.Random(seed)
    for index in range(pairs):
        family = FAMILIES[index % len(FAMILIES)]
        first, second = draw(family, rng)
        if method == "ordinary":
            second = draw(family, rng)[1]
        for side, (catalog, cart, message, label) in enumerate((first, second)):
            decision = gold_decision(label)
            apply_decision(catalog, cart, decision)
            messages = prompt_messages(catalog, cart, message, DECISION_PROMPT)
            messages.append({"role": "assistant", "content": json.dumps(decision)})
            yield {"messages": messages, "family": family, "group": index, "side": side,
                   "source": "synthetic-rule-v1", "method": method}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--method", choices=("paired", "ordinary", "multiturn"), required=True)
    parser.add_argument("--pairs", type=int, default=600)
    parser.add_argument("--seed", type=int, default=20261204)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.pairs <= 0 or args.pairs % len(FAMILIES):
        parser.error("--pairs must be a positive multiple of five")
    if args.method == "multiturn":
        from multiturn_data import followups

        followup_count = (args.pairs // 3) * 2
        records = list(rows("ordinary", args.pairs - followup_count // 2, args.seed))
        for family, messages, decision in followups(followup_count, args.seed + 1):
            messages.append({"role": "assistant", "content": json.dumps(decision)})
            records.append({"messages": messages, "family": family, "group": None, "side": None,
                            "source": "synthetic-followup-v1", "method": "multiturn"})
        random.Random(args.seed + 2).shuffle(records)
    else:
        records = list(rows(args.method, args.pairs, args.seed))
    prompts = {record["messages"][1]["content"] for record in records}
    if len(prompts) != len(records):
        raise ValueError("Duplicate prompts in generated data")
    encoded = "".join(json.dumps(record, ensure_ascii=False) + "\n" for record in records).encode()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(encoded)
    print(json.dumps({"examples": len(records), "families": Counter(row["family"] for row in records),
                      "sha256": hashlib.sha256(encoded).hexdigest()}, sort_keys=True))


if __name__ == "__main__":
    main()
