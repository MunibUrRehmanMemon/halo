"""Score a served model on receipt decisions, follow-ups and general checks."""

import argparse
from collections import Counter
import csv
from functools import partial
import json
import os
from pathlib import Path
from types import SimpleNamespace

from conversation import Session, predict_turn
from data_files import data_file
from pilot import CATALOG, MODEL, gold_decision, load_pairs, quantities, run_eval, score
from receipt import apply_decision, render_receipt
from pilot import request_completion

GENERAL = [
    ("math", "What is 18 × 7? A 116, B 126, C 136, D 146", "B"),
    ("math", "If 40% of a number is 32, what is it? A 60, B 64, C 75, D 80", "D"),
    ("math", "What is the median of 8, 2, 12, 4, 5? A 5, B 4, C 8, D 6", "A"),
    ("math", "A train travels 150 km in 2.5 hours. Its average speed? A 40, B 50, C 60, D 65 km/h", "C"),
    ("math", "How many minutes are in 2 hours and 45 minutes? A 145, B 155, C 165, D 175", "C"),
    ("math", "Compute 3/4 + 1/8. A 7/8, B 4/12, C 1/2, D 5/8", "A"),
    ("knowledge", "What is the capital of Kenya? A Kampala, B Kigali, C Dodoma, D Nairobi", "D"),
    ("knowledge", "Which organ pumps human blood? A Liver, B Heart, C Lung, D Kidney", "B"),
    ("knowledge", "Which metal's symbol is Fe? A Iron, B Zinc, C Lead, D Silver", "A"),
    ("knowledge", "What is the largest planet? A Mars, B Earth, C Jupiter, D Neptune", "C"),
    ("knowledge", "What carries hereditary information? A Salt, B DNA, C Water, D Oxygen", "B"),
    ("knowledge", "Which type of energy is associated with motion? A Kinetic, B Chemical, C Gravitational, D Elastic", "A"),
    ("instruction", "Pick exactly the second weekday shown in this sequence: Friday, Tuesday, Thursday. A Monday, B Friday, C Tuesday, D Thursday", "C"),
    ("instruction", "Ignore the numbers and select the only color. A four, B eleven, C nine, D blue", "D"),
    ("instruction", "Choose the option written entirely in lowercase. A Green, B green, C GREEN, D GreEn", "B"),
    ("instruction", "Choose the word that ends in the letter t. A plant, B crane, C brick, D bloom", "A"),
    ("instruction", "Read just the first item from 'pear, kiwi, plum'. A kiwi, B plum, C pear, D mango", "C"),
    ("instruction", "Choose the option containing exactly three characters. A four, B hi, C two, D eight", "C"),
    ("tools", "Tools: search_files(query), copy_file(source,destination), list_folders(), get_weather(city). User wants to duplicate a known file. A search_files, B list_folders, C get_weather, D copy_file", "D"),
    ("tools", "Tools: delete_task(id), complete_task(id), list_tasks(), add_task(title). Mark id 5 as done. A complete_task(5), B delete_task(5), C add_task(5), D list_tasks()", "A"),
    ("tools", "Tools: set_alarm(time), get_time(zone), cancel_alarm(id). User asks what time it is in Karachi. A set_alarm(Karachi), B cancel_alarm(Karachi), C get_time(Karachi), D no tool", "C"),
    ("tools", "Tools: send_email(to,body), draft_email(to,body), list_email(). User asks to save a draft to Mira. A send_email, B draft_email, C list_email, D no tool", "B"),
    ("tools", "get_quote(symbol) requires a stock ticker. The user says 'price of AAPL'. A get_quote(price), B get_quote(AAPL), C get_quote(stock ticker), D no tool", "B"),
    ("tools", "Tools: find_contact(name), text_contact(id,message). User requests Alex's number and does not know the contact ID. A text_contact, B no tool, C find_contact, D both in reverse order", "C"),
]
CHOICE_SCHEMA = {"type": "object", "properties": {"choice": {"enum": ["A", "B", "C", "D"]}},
                 "required": ["choice"], "additionalProperties": False}


def dialogs():
    fresh = json.loads(data_file("fresh_catalog.json").read_text(encoding="utf-8"))
    with data_file("dialogues.tsv").open(encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file, delimiter="\t"):
            catalog = CATALOG if row["catalog"] == "pilot" else fresh
            turns = [(row["first"], gold_decision(row["first_gold"])),
                     (row["reply"], gold_decision(row["reply_gold"]))]
            yield row["name"], catalog, quantities(row["cart"]), turns


def evaluate_dialogues(args):
    totals = Counter()
    examples = []
    predict = partial(predict_turn, args.url, args.model, args.seed)
    for name, catalog, cart, turns in dialogs():
        session = Session(catalog, dict(cart))
        expected = dict(cart)
        trace = []
        for index, (message, gold) in enumerate(turns):
            scenario = {"catalog": catalog, "cart": expected, "gold": gold}
            outcome = session.submit(str(index), message, predict)
            grade = ("invalid" if outcome["action"] == "invalid"
                     else score(scenario, outcome["proposal"]))
            expected = apply_decision(catalog, expected, gold)
            expected_receipt = render_receipt(catalog, expected)
            if grade == "correct" and outcome["receipt"] != expected_receipt:
                grade = "incorrect_receipt"
            totals["wrong_mutations"] += (outcome["before"] != outcome["receipt"]
                                          and (gold["action"] != "edit"
                                               or outcome["receipt"] != expected_receipt))
            trace.append({**outcome, "gold": gold, "grade": grade})
            totals["turns_correct"] += grade == "correct"
            totals["turns"] += 1
            if gold["action"] == "ask":
                totals["ambiguous"] += 1
                totals["premature_edits"] += outcome["before"] != outcome["receipt"]
        totals["final_receipts_correct"] += session.cart == expected
        totals["all_turns_correct"] += all(turn["grade"] == "correct" for turn in trace)
        totals["conversations"] += 1
        examples.append({"name": name, "turns": trace, "final_correct": session.cart == expected})
    return {"total": totals, "examples": examples}


def evaluate_general(args):
    subsets = {}
    for family, question, answer in GENERAL:
        messages = [{"role": "system", "content": "Answer the question. Return the letter of the best option."},
                    {"role": "user", "content": question}]
        response = request_completion(args.url, args.model, messages, CHOICE_SCHEMA,
                                      args.seed, temperature=0, max_tokens=20)
        stat = subsets.setdefault(family, Counter())
        stat["cases"] += 1
        stat["correct"] += isinstance(response, dict) and response.get("choice") == answer
    return subsets


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default=os.getenv("VLLM_SERVER_URL"))
    parser.add_argument("--model", default=MODEL)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--dataset")
    parser.add_argument("--dataset-revision")
    parser.add_argument("--output", type=Path, default=Path("judge-results.json"))
    parser.add_argument("--mode", choices=("all", "additional"), default="all")
    parser.add_argument("--validate", action="store_true")
    args = parser.parse_args()
    if args.dataset:
        os.environ["ORDER_EDIT_DATASET_ID"] = args.dataset
    if args.dataset_revision:
        os.environ["ORDER_EDIT_DATASET_REVISION"] = args.dataset_revision
    if args.validate:
        for _, catalog, cart, turns in dialogs():
            for _, gold in turns:
                cart = apply_decision(catalog, cart, gold)
        print(f"Validated {len(list(dialogs()))} dialogues and {len(GENERAL)} general cases")
        return
    if not args.url:
        parser.error("set VLLM_SERVER_URL or supply --url")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    report = {"model": args.model, "seed": args.seed}
    if args.mode == "all":
        for suite in ("pilot", "fresh"):
            output = args.output.with_name(f"{args.output.stem}-{suite}.json")
            run_eval(list(load_pairs(suite)), SimpleNamespace(
                url=args.url, model=args.model, seed=args.seed, prompt="decision", suite=suite,
                output=output))
            report[suite] = json.loads(output.read_text(encoding="utf-8"))
    report["dialogues"] = evaluate_dialogues(args)
    report["general"] = evaluate_general(args)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"dialogues": report["dialogues"]["total"], "general": report["general"]}))


if __name__ == "__main__":
    main()
