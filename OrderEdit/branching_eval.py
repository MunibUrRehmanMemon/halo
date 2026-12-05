"""Evaluate a versioned set of conversations against each model's actual receipts."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from functools import partial
import hashlib
import json
import os
from pathlib import Path

from conversation import Session, predict_turn
from data_files import data_file
from pilot import MODEL


def evaluate(cases, predict):
    total, branches, traces = Counter(), {}, []
    for case in cases:
        actual = Session(case["catalog"], dict(case["cart"]))
        expected = Session(case["catalog"], dict(case["cart"]))
        stats = Counter()
        trace = []
        for index, turn in enumerate(case["turns"]):
            gold = expected.submit(str(index), turn["message"], lambda *_: turn["gold"])
            if gold["action"] == "invalid":
                raise ValueError(f"Invalid gold in {case['id']}, turn {index + 1}: {gold['error']}")
            result = actual.submit(str(index), turn["message"], predict)
            same_cart = result["receipt"] == gold["receipt"]
            same_pending = result["pending"] == gold["pending"]
            if result["pending"] and gold["pending"]:
                same_pending = (result["pending"]["request"] == gold["pending"]["request"]
                                and set(result["pending"]["choices"]) == set(gold["pending"]["choices"]))
            correct = same_cart and same_pending and result["action"] == gold["action"]
            changed = result["receipt"] != result["before"]
            stats["turns"] += 1
            stats["correct_turns"] += correct
            stats["invalid"] += result["action"] == "invalid"
            stats["wrong_mutations"] += changed and (gold["action"] != "edit" or not same_cart)
            stats["clarification_turns"] += gold["action"] == "ask"
            stats["premature_mutations"] += changed and gold["action"] == "ask"
            stats["clear_turns"] += gold["action"] != "ask"
            stats["needless_questions"] += gold["action"] != "ask" and result["action"] == "ask"
            trace.append({"observed": result, "expected": gold, "correct": correct})
        stats["conversations"] = 1
        stats["correct_final_receipts"] = int(actual.cart == expected.cart)
        stats["all_turns_correct"] = int(stats["turns"] == stats["correct_turns"])
        for stat in (total, branches.setdefault(case["branch"], Counter())):
            for key, value in stats.items():
                stat[key] += value
        traces.append({"id": case["id"], "group": case["group"], "branch": case["branch"],
                       "turns": trace, "final_correct": actual.cart == expected.cart})
    return {"total": total, "branches": branches, "cases": traces}


def read_cases(path):
    content = path.read_bytes()
    cases = [json.loads(line) for line in content.splitlines() if line.strip()]
    if not cases or len({case["id"] for case in cases}) != len(cases):
        raise ValueError("Expected a nonempty set of distinct conversation IDs")
    for case in cases:
        if not case["turns"] or not case["group"] or not case["branch"]:
            raise ValueError(f"Missing turns, group, or branch for {case['id']}")
        if any(item not in case["catalog"] or type(count) is not int or not 1 <= count <= 99
               for item, count in case["cart"].items()):
            raise ValueError(f"Invalid cart for {case['id']}")
    return cases, hashlib.sha256(content).hexdigest()


def evaluate_parallel(cases, predict, workers):
    if workers == 1:
        return evaluate(cases, predict)
    total, branches, traces = Counter(), {}, []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        reports = pool.map(partial(evaluate, predict=predict), ([case] for case in cases))
        for report in reports:
            total.update(report["total"])
            for branch, stats in report["branches"].items():
                branches.setdefault(branch, Counter()).update(stats)
            traces.extend(report["cases"])
    return {"total": total, "branches": branches, "cases": traces}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=Path)
    parser.add_argument("--fixture", choices=("branching-dev.jsonl", "challenge-heldout.jsonl"),
                        default="branching-dev.jsonl")
    parser.add_argument("--dataset")
    parser.add_argument("--dataset-revision")
    parser.add_argument("--model", default=MODEL)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--url", default=os.environ.get("VLLM_SERVER_URL"))
    parser.add_argument("--output", type=Path, default=Path("branching-results.json"))
    parser.add_argument("--validate", action="store_true")
    parser.add_argument("--workers", type=int, default=1, help="Number of concurrent conversations")
    args = parser.parse_args()
    if args.workers < 1:
        parser.error("--workers must be positive")
    if args.dataset:
        os.environ["ORDER_EDIT_DATASET_ID"] = args.dataset
    if args.dataset_revision:
        os.environ["ORDER_EDIT_DATASET_REVISION"] = args.dataset_revision
    cases, digest = read_cases(args.cases or data_file(args.fixture))
    if args.validate:
        for case in cases:
            gold = iter(turn["gold"] for turn in case["turns"])
            result = evaluate([case], lambda *_: next(gold))
            assert result["total"]["all_turns_correct"] == 1
        print(f"Validated {len(cases)} conversations at SHA-256 {digest}")
        return
    if not args.url:
        parser.error("set VLLM_SERVER_URL or supply --url")
    report = evaluate_parallel(cases, partial(predict_turn, args.url, args.model, args.seed), args.workers)
    report.update(dataset_sha256=digest, model=args.model, seed=args.seed, workers=args.workers)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report["total"]))


if __name__ == "__main__":
    main()
