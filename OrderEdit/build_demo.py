"""Build the Space replay from local, measured transcript reports."""

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).parent
RESULTS = ROOT / "results"
DEMO_SELECTION = (("Ambiguous chai", "Which chai"), ("Clear correction", "Second clear request"),
                  ("Fresh test case", "One less smoothie"), ("Measured failure", "Corn cup correction"))


def read(tag, seed, reports):
    return json.loads((reports / f"{tag}-additional-decision-{seed}.json").read_text(encoding="utf-8"))


def replacement_replay(reports, candidate, seed, suite):
    comparisons = []
    for tag in ("base", candidate):
        path = reports / f"{tag}-{suite}-decision-{seed}.json"
        comparisons.append(json.loads(path.read_text(encoding="utf-8")))
    before, after = comparisons
    if before["dataset_sha256"] != after["dataset_sha256"] or before["seed"] != after["seed"]:
        raise ValueError("Branching replays must use the same cases and inference seed")
    reference = {case["id"]: case for case in before["cases"]}
    selected = next((case for case in after["cases"]
                     if case["branch"] == "replace" and not reference[case["id"]]["final_correct"]
                     and all(turn["correct"] for turn in case["turns"])), None)
    if selected is None:
        return None

    def outcomes(case):
        result = []
        for turn in case["turns"]:
            observed = turn["observed"]
            premature = turn["expected"]["action"] == "ask" and observed["before"] != observed["receipt"]
            grade = "correct" if turn["correct"] else "wrong_edit" if premature else "incorrect"
            result.append({**observed, "grade": grade})
        return result

    base, tuned = outcomes(reference[selected["id"]]), outcomes(selected)
    return {"label": "Change the request", "message": base[0]["message"], "start": base[0]["before"],
            "base": base, "tuned": tuned, "modelLabel": "Order Edit multi-turn candidate",
            "note": "Recorded model outputs. The customer replaces the first request, then answers the new question."}


def build(reports=RESULTS, replay_reports=None, candidate=None, seed=42, suite="branching"):
    base, tuned = (read(tag, 42, reports)["dialogues"]["examples"] for tag in ("base", "ordinary"))
    traces = {left["name"]: (left, right) for left, right in zip(base, tuned, strict=True)
              if left["name"] == right["name"]}
    scenarios = []
    for label, name in DEMO_SELECTION:
        before, after = traces[name]
        first, follow_up = before["turns"]
        scenarios.append({"label": label, "message": first["message"], "reply": follow_up["message"],
                          "start": first["before"], "base": before["turns"], "tuned": after["turns"]})
    if replay_reports and candidate:
        replacement = replacement_replay(replay_reports, candidate, seed, suite)
        if replacement:
            scenarios.append(replacement)
    summary = ""
    if all((reports / f"{tag}-additional-decision-{seed}.json").exists()
           for tag in ("base", "ordinary") for seed in (17, 42, 111)):
        counts = [sum(read(tag, seed, reports)["dialogues"]["total"]["all_turns_correct"]
                      for seed in (17, 42, 111)) for tag in ("base", "ordinary")]
        summary = f"Two-turn conversations passed in {counts[1]} of 36 reruns for Order Edit and {counts[0]} of 36 for the base."
    challenge = ""
    if replay_reports and candidate:
        paths = [[replay_reports / f"{tag}-challenge-decision-{run_seed}.json"
                  for run_seed in (17, 42, 111)] for tag in ("base", "ordinary", candidate)]
        if all(path.is_file() for group in paths for path in group):
            reports_by_model = [[json.loads(path.read_text(encoding="utf-8")) for path in group] for group in paths]
            hashes = {report["dataset_sha256"] for group in reports_by_model for report in group}
            if len(hashes) != 1:
                raise ValueError("Challenge summaries must use the same fixture revision")
            totals = [sum(report["total"]["correct_final_receipts"] for report in group)
                      for group in reports_by_model]
            count = sum(report["total"]["conversations"] for report in reports_by_model[0])
            challenge = (f"On the project-authored challenge, final receipts matched in {totals[2]}/{count} runs "
                         f"for the multi-turn adapter, {totals[1]}/{count} for the original adapter, "
                         f"and {totals[0]}/{count} for the prompted base.")
    (ROOT / "demo" / "replay-data.js").write_text(
        "window.orderEditReplay = " + json.dumps({"scenarios": scenarios, "dialogueSummary": summary,
                                                 "challengeSummary": challenge},
                                                 ensure_ascii=False) + ";\n",
        encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reports", type=Path, default=RESULTS)
    parser.add_argument("--replay-reports", type=Path)
    parser.add_argument("--candidate")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--replay-suite", choices=("branching", "challenge"), default="branching")
    args = parser.parse_args()
    build(args.reports, args.replay_reports, args.candidate, args.seed, args.replay_suite)
