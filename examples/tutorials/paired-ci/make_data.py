"""Generate the tutorial's synthetic data: 200 labelled examples and two models' predictions.

Model v1 is right on 140 examples (70%). Model v2 fixes 12 of v1's mistakes and introduces 2
new ones, so it is right on 150 (75%). The data is synthetic so the numbers are known exactly.
Run:  python make_data.py
"""

import json
import random
from pathlib import Path

LABELS = ["positive", "negative", "neutral"]
rng = random.Random(7)  # noqa: S311 - synthetic data, not security

rows = [
    {"id": f"r{i:03d}", "input": f"review {i}", "reference": rng.choice(LABELS)} for i in range(200)
]
v1_right = set(range(140))                      # v1: first 140 correct
v2_right = (v1_right - {0, 1}) | set(range(140, 152))  # v2: loses 2, gains 12


def wrong(label: str) -> str:
    return next(x for x in LABELS if x != label)


def write(path: str, objs: list[dict]) -> None:
    Path(path).write_text("".join(json.dumps(o) + "\n" for o in objs), encoding="utf-8")


write("data.jsonl", rows)
for name, right in [("v1", v1_right), ("v2", v2_right)]:
    preds = [
        {"id": r["id"], "output": r["reference"] if i in right else wrong(r["reference"])}
        for i, r in enumerate(rows)
    ]
    write(f"predictions_{name}.jsonl", preds)
    Path(f"config_{name}.yaml").write_text(
        f"name: sentiment-{name}\ndataset: data.jsonl\npredictions: predictions_{name}.jsonl\n"
        "metrics:\n  - exact_match\nseed: 0\n",
        encoding="utf-8",
    )
print("wrote data.jsonl, predictions_v1.jsonl, predictions_v2.jsonl, config_v1.yaml, config_v2.yaml")
