"""Build the Space replay from local, measured transcript reports."""

import json
from pathlib import Path

ROOT = Path(__file__).parent
RESULTS = ROOT / "results"
DEMO_SELECTION = (("Ambiguous chai", "Which chai"), ("Clear correction", "Second clear request"),
                  ("Fresh test case", "One less smoothie"))


def read(tag, seed):
    return json.loads((RESULTS / f"{tag}-additional-decision-{seed}.json").read_text(encoding="utf-8"))


def build():
    base, tuned = (read(tag, 42)["dialogues"]["examples"] for tag in ("base", "ordinary"))
    traces = {left["name"]: (left, right) for left, right in zip(base, tuned, strict=True)
              if left["name"] == right["name"]}
    scenarios = []
    for label, name in DEMO_SELECTION:
        before, after = traces[name]
        first, follow_up = before["turns"]
        scenarios.append({"label": label, "message": first["message"], "reply": follow_up["message"],
                          "start": first["before"], "base": before["turns"], "tuned": after["turns"]})
    summary = ""
    if all((RESULTS / f"{tag}-additional-decision-{seed}.json").exists()
           for tag in ("base", "ordinary") for seed in (17, 42, 111)):
        counts = [sum(read(tag, seed)["dialogues"]["total"]["all_turns_correct"]
                      for seed in (17, 42, 111)) for tag in ("base", "ordinary")]
        summary = f"Two-turn conversations passed in {counts[1]} of 36 reruns for Order Edit and {counts[0]} of 36 for the base."
    (ROOT / "demo" / "replay-data.js").write_text(
        "window.orderEditReplay = " + json.dumps({"scenarios": scenarios, "dialogueSummary": summary},
                                                 ensure_ascii=False) + ";\n",
        encoding="utf-8")


if __name__ == "__main__":
    build()
