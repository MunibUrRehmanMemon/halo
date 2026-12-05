"""Compare development candidates and bootstrap by menu and scenario group."""

import argparse
from collections import defaultdict
import json
from pathlib import Path
import random


def compare(reference, candidate):
    if (reference["dataset_sha256"], reference["seed"]) != (candidate["dataset_sha256"], candidate["seed"]):
        raise ValueError("Reports must share the fixture hash and inference seed")
    groups = defaultdict(list)
    for left, right in zip(reference["cases"], candidate["cases"], strict=True):
        if (left["id"], left["group"], left["branch"]) != (right["id"], right["group"], right["branch"]):
            raise ValueError("Reports must contain the same conversations in the same order")
        groups[left["group"]].append(int(right["final_correct"]) - int(left["final_correct"]))
    grouped = [(sum(deltas), len(deltas)) for deltas in groups.values()]
    rng = random.Random(42)
    draws = []
    for _ in range(10000):
        sample = rng.choices(grouped, k=len(grouped))
        draws.append(100 * sum(d for d, _ in sample) / sum(n for _, n in sample))
    draws.sort()
    return {
        "groups": len(groups),
        "final_receipt_delta_points": round(100 * sum(d for d, _ in grouped) / sum(n for _, n in grouped), 1),
        "final_receipt_delta_ci95_points": [round(draws[i], 1) for i in (249, 9749)],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report_dir", type=Path)
    parser.add_argument("--fresh-report-dir", type=Path,
                        help="Reuse the single-turn fresh reports when only the dialogue executor changed")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    def read(tag, suite):
        folder = args.fresh_report_dir if suite == "fresh" and args.fresh_report_dir else args.report_dir
        report = json.loads((folder / f"{tag}-{suite}-decision-{args.seed}.json").read_text(encoding="utf-8"))
        if report["seed"] != args.seed:
            raise ValueError(f"Report has the wrong inference seed: {tag}, {suite}")
        return report

    def metrics(tag, branching):
        additional = read(tag, "additional")
        return {
            "branching": branching["total"],
            "branching_slices": branching["branches"],
            "legacy_dialogues": additional["dialogues"]["total"],
            "general": additional["general"],
            "fresh": read(tag, "fresh")["total"],
        }

    base, reference = (read(tag, "branching") for tag in ("base", "ordinary"))
    frozen = metrics("ordinary", reference)
    reports = {tag: metrics(tag, branch) for tag, branch in (("base", base), ("ordinary", reference))}
    for tag in ("multiturn-17", "multiturn-42", "multiturn-111"):
        candidate = read(tag, "branching")
        report = metrics(tag, candidate)
        report["against_frozen"] = compare(reference, candidate)
        report["development_gates"] = {
            "improved_final_receipts": report["branching"]["correct_final_receipts"]
            > frozen["branching"]["correct_final_receipts"],
            "fewer_wrong_mutations": report["branching"]["wrong_mutations"]
            < frozen["branching"]["wrong_mutations"],
            "preserved_clear_controls": report["branching_slices"]["clear"]["all_turns_correct"]
            >= frozen["branching_slices"]["clear"]["all_turns_correct"],
            "preserved_fresh_pairs": report["fresh"].get("correct_pairs", 0) >= frozen["fresh"]["correct_pairs"],
            "preserved_general_check": sum(s["correct"] for s in report["general"].values())
            >= sum(s["correct"] for s in frozen["general"].values()),
        }
        reports[tag] = report
    eligible = [tag for tag in reports if all(reports[tag].get("development_gates", {}).values())
                and "development_gates" in reports[tag]]
    choice = min(eligible, default="ordinary", key=lambda tag: (
        reports[tag]["branching"]["wrong_mutations"], -reports[tag]["branching"]["all_turns_correct"], tag
    ))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    summary = {"inference_seed": args.seed, "dataset_sha256": reference["dataset_sha256"],
               "provenance": "project-authored development", "development_choice": choice, "models": reports}
    args.output.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
