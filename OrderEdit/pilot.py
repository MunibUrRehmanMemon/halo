"""Validate or score the paired Order Edit pilot."""

import argparse
import csv
import json
import os
from collections import Counter
from pathlib import Path
from urllib.request import Request, urlopen

from data_files import data_file
from receipt import DraftOrder, apply_decision

MODEL = "mistralai/Ministral-3-8B-Instruct-2512-BF16"
CATALOG = {
    item: {"name": name, "price_pkr": price}
    for item, name, price in [
        ("c", "Plain chicken roll", 240), ("b", "Beef roll", 280),
        ("n", "Garlic chicken roll", 260), ("l", "Lemon soda", 120),
        ("j", "Zeera soda", 120), ("t", "Regular chai", 100),
        ("h", "Doodh patti chai", 130), ("p", "Aloo samosa", 50),
        ("s", "Chicken samosa", 70), ("q", "Chicken biryani", 350),
        ("z", "Beef biryani", 420), ("d", "Raita", 50),
        ("f", "Plain fries", 170), ("g", "Masala fries", 190),
        ("r", "Plain naan", 50), ("a", "Butter naan", 75),
        ("k", "Mango lassi", 180), ("m", "Namkeen lassi", 150),
        ("x", "Anda burger", 190), ("y", "Chicken burger", 260),
        ("v", "Chana chaat", 180),
    ]
}
SYSTEM = """Edit a merchant's draft order from a Roman Urdu or English customer message.
Use catalog IDs. Return one JSON object with action, updates and choices.
For edit, map changed item IDs to their final quantities, with 0 to remove an item.
For ask, leave updates empty and include all and only the plausible catalog IDs in choices.
For noop, leave both updates and choices empty.
Never resolve genuine ambiguity by guessing. Apply the latest correction within the message.
If a quantity is already correct and the customer requests no other change, use noop.
Examples with current cart {c: 3, b: 2}:
'Chicken roll total do' -> {"action":"edit","updates":{"c":2},"choices":[]}
'Roll ka ek kam' -> {"action":"ask","updates":{},"choices":["c","b"]}
'Dono quantities theek hain' -> {"action":"noop","updates":{},"choices":[]}"""
DECISION_PROMPT = """You update a merchant's draft order from a Roman Urdu or English message.
Work out which items the message refers to using the draft, catalog and any qualifiers.
If several changes fit the message, ask for the choice before changing the draft.
A request to remove an unspecified item normally refers to items already on the draft.
Quantities are final counts. Urdu 'aur' adds, 'kam' subtracts, and 'total' sets a count.
Apply corrections in the order they are expressed and respect items marked to stay the same.
Return JSON with exactly three fields: action, updates and choices.
Use edit with only changed item IDs and their final quantities; 0 removes an item.
Use ask with an empty updates object and all plausible item IDs in choices.
Use noop with empty updates and choices when the draft needs no change.
Example catalog: x1 = beef roll, y2 = chicken roll.
Draft {x1: 2, y2: 2}, 'ek roll kam' -> {"action":"ask","updates":{},"choices":["x1","y2"]}
Draft {y2: 2}, 'ek roll kam' -> {"action":"edit","updates":{"y2":1},"choices":[]}
Draft {y2: 2}, 'do hi rehne do' -> {"action":"noop","updates":{},"choices":[]}"""
SCHEMA = {
    "type": "object",
    "properties": {
        "action": {"enum": ["edit", "ask", "noop"]},
        "updates": {"type": "object", "additionalProperties": {"type": "integer"}},
        "choices": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["action", "updates", "choices"],
    "additionalProperties": False,
}


def quantities(value):
    return {item: int(number) for item, number in
            (entry.split("=") for entry in value.split(","))}


def gold_decision(label):
    if label.startswith("?"):
        return {"action": "ask", "updates": {}, "choices": label[1:].split(",")}
    if label == "-":
        return {"action": "noop", "updates": {}, "choices": []}
    return {"action": "edit", "updates": quantities(label), "choices": []}


def load_pairs(suite="pilot"):
    data_path = data_file(f"{suite}.tsv")
    catalog = (json.loads(data_file("fresh_catalog.json").read_text(encoding="utf-8"))
               if suite == "fresh" else CATALOG)
    with data_path.open(encoding="utf-8", newline="") as file:
        for number, row in enumerate(csv.DictReader(file, delimiter="\t"), 1):
            pair = []
            for side in ("a", "b"):
                cart = quantities(row[f"cart_{side}"])
                if any(item not in catalog or not 1 <= qty <= 99 for item, qty in cart.items()):
                    raise ValueError(f"Invalid cart in pair {number}{side}")
                label = gold_decision(row[f"answer_{side}"])
                pair.append({"id": f"{number:02d}{side}", "catalog": catalog, "cart": cart,
                             "message": row[f"message_{side}"], "gold": label})
            yield row["family"], pair


def score(case, predicted):
    gold = case["gold"]
    cart = case["cart"]
    expected_cart = apply_decision(case["catalog"], cart, gold)
    try:
        result = apply_decision(case["catalog"], cart, predicted)
    except ValueError:
        return "invalid"
    if gold["action"] == "ask" and result != cart:
        return "wrong_edit"
    if gold["action"] != "ask" and predicted["action"] == "ask":
        return "needless_question"
    if predicted["action"] == gold["action"] and result == expected_cart:
        if set(predicted["choices"]) == set(gold["choices"]):
            return "correct"
    return "incorrect"


def wrong_mutation(case, predicted):
    cart = case["cart"]
    try:
        actual = apply_decision(case["catalog"], cart, predicted)
    except ValueError:
        return False
    expected = apply_decision(case["catalog"], cart, case["gold"])
    return actual != cart and actual != expected


def prompt_messages(catalog, cart, message, system=SYSTEM):
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": json.dumps({
            "catalog": {item: data["name"] for item, data in catalog.items()},
            "cart": cart, "message": message,
        }, ensure_ascii=False)},
    ]


def request_completion(url, model, messages, schema, seed=42, temperature=0.2, max_tokens=160):
    body = {
        "model": model, "seed": seed, "temperature": temperature, "max_tokens": max_tokens,
        "messages": messages,
        "response_format": {"type": "json_schema", "json_schema": {
            "name": "order_decision" if schema is SCHEMA else "response",
            "strict": True, "schema": schema,
        }},
    }
    headers = {"Content-Type": "application/json"}
    if api_key := os.getenv("ORDER_EDIT_API_KEY"):
        headers["Authorization"] = f"Bearer {api_key}"
    endpoint = url.rstrip("/")
    if not endpoint.endswith("/v1"):
        endpoint += "/v1"
    with urlopen(Request(endpoint + "/chat/completions", json.dumps(body).encode(),
                         headers), timeout=45) as response:
        content = json.load(response)["choices"][0]["message"]["content"]
    try:
        return json.loads(content)
    except (TypeError, json.JSONDecodeError):
        return None


def predict(case, args):
    messages = prompt_messages(case["catalog"], case["cart"], case["message"],
                               DECISION_PROMPT if args.prompt == "decision" else SYSTEM)
    return request_completion(args.url, args.model, messages, SCHEMA, args.seed)


def validate(pairs):
    seen = set()
    for _, pair in pairs:
        for case in pair:
            identity = (tuple(sorted(case["cart"].items())), case["message"])
            if identity in seen or score(case, case["gold"]) != "correct":
                raise ValueError(f"Duplicate case or invalid gold action: {case['id']}")
            seen.add(identity)
    catalog = {"a": {"name": "Naan", "price_pkr": 50}}
    draft = DraftOrder(catalog, {"a": 1})
    edit = gold_decision("a=2")
    first = draft.receive("same-id", edit)
    repeated = draft.receive("same-id", gold_decision("a=3"))
    if first != repeated or repeated["total_pkr"] != 100:
        raise ValueError("Receipt arithmetic or replay guard failed")
    print(json.dumps({"mode": "fixture-validation", "pairs": len(pairs), "cases": len(seen)}))


def run_eval(pairs, args):
    total = Counter()
    families = {}
    judgements = []
    for family, pair in pairs:
        stats = families.setdefault(family, Counter())
        outcomes = []
        for case in pair:
            predicted = predict(case, args)
            outcome = score(case, predicted)
            wrong = wrong_mutation(case, predicted)
            outcomes.append(outcome)
            for counter in (total, stats):
                counter["cases"] += 1
                counter["ambiguous" if case["gold"]["action"] == "ask" else "clear"] += 1
                counter[outcome] += 1
                if wrong:
                    counter["wrong_mutations"] += 1
                    if case["gold"]["action"] != "ask":
                        counter["wrong_clear_mutations"] += 1
            judgements.append({"id": case["id"], "family": family, "outcome": outcome,
                               "gold": case["gold"], "prediction": predicted})
        for counter in (total, stats):
            counter["pairs"] += 1
            counter["correct_pairs"] += outcomes == ["correct", "correct"]
    report = {"model": args.model, "seed": args.seed, "prompt": args.prompt,
              "suite": args.suite, "total": total,
              "families": families, "cases": judgements}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report["total"], indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--validate", action="store_true")
    parser.add_argument("--url", default=os.getenv("VLLM_SERVER_URL"))
    parser.add_argument("--model", default=MODEL)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--prompt", choices=("original", "decision"), default="original")
    parser.add_argument("--suite", choices=("pilot", "fresh"), default="pilot")
    parser.add_argument("--limit-pairs", type=int)
    parser.add_argument("--output", type=Path, default=Path("results/pilot.json"))
    args = parser.parse_args()
    pairs = list(load_pairs(args.suite))
    if args.validate:
        validate(pairs)
    elif args.url:
        run_eval(pairs[:args.limit_pairs], args)
    else:
        parser.error("set VLLM_SERVER_URL or supply --url, or run --validate for the local check")


if __name__ == "__main__":
    main()
