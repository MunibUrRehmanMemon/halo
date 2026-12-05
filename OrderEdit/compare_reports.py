"""Compare a base report with tuned reports on exactly the same cases."""

import argparse
from collections import defaultdict
import json
from pathlib import Path
import random


def pair_passes(report):
    by_pair = defaultdict(list)
    for case in report["cases"]:
        by_pair[case["id"][:-1]].append(case["outcome"] == "correct")
    if any(len(outcomes) != 2 for outcomes in by_pair.values()):
        raise ValueError("Each pair must contain two decisions")
    return {pair: all(outcomes) for pair, outcomes in by_pair.items()}


def score_summary(report):
    total = report["total"]
    return {
        "model": report["model"],
        "pairs_correct": total.get("correct_pairs", 0),
        "pairs": total["pairs"],
        "cases_correct": total.get("correct", 0),
        "cases": total["cases"],
        "wrong_edits": total.get("wrong_edit", 0),
        "wrong_mutations": total.get("wrong_mutations"),
        "wrong_clear_mutations": total.get("wrong_clear_mutations"),
        "ambiguous_cases": total.get("ambiguous", 0),
        "needless_questions": total.get("needless_question", 0),
        "clear_cases": total.get("clear", 0),
        "invalid": total.get("invalid", 0),
        "families": report["families"],
    }


def compare(base, tuned):
    for key in ("suite", "prompt", "seed"):
        if base[key] != tuned[key]:
            raise ValueError(f"Different {key} in the reports")
    for key in ("id", "gold", "family"):
        if [row[key] for row in base["cases"]] != [row[key] for row in tuned["cases"]]:
            raise ValueError(f"Different evaluation cases or labels ({key})")
    before, after = pair_passes(base), pair_passes(tuned)
    differences = [int(after[key]) - int(value) for key, value in before.items()]
    rng = random.Random(241)
    samples = sorted(sum(rng.choices(differences, k=len(differences))) for _ in range(10000))
    result = score_summary(tuned)
    result.update({
        "paired_delta_points": round(100 * sum(differences) / len(differences), 1),
        "paired_delta_ci95_points": [
            round(100 * samples[index] / len(differences), 1) for index in (249, 9749)
        ],
        "pairs_fixed": differences.count(1),
        "pairs_regressed": differences.count(-1),
    })
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("tuned", type=Path, nargs="+")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    base = json.loads(args.base.read_text(encoding="utf-8"))
    report = {"suite": base["suite"], "seed": base["seed"], "base": score_summary(base),
              "models": [compare(base, json.loads(path.read_text(encoding="utf-8")))
                         for path in args.tuned]}
    encoded = json.dumps(report, indent=2) + "\n"
    if args.output:
        args.output.write_text(encoded, encoding="utf-8")
    else:
        print(encoded, end="")


if __name__ == "__main__":
    main()
