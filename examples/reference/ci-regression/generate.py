"""Regenerate this example's synthetic data deterministically: python generate.py

evals/data.jsonl                       200 labelled examples
evals/predictions.jsonl                what "the system" outputs on main: 170 right (85.0%)
evals/scenarios/predictions_ok.jsonl   a harmless PR: fixes 2, breaks 3 -> 169 right (84.5%)
evals/scenarios/predictions_bad.jsonl  a regressing PR: fixes 2, breaks 14 -> 158 right (79.0%)
evals/scenarios/data_changed.jsonl     the dataset with one reference edited (incompatible)

The data is synthetic: it illustrates the CI gate and says nothing about any real model.
Standard library only.
"""

from __future__ import annotations

import json
import random
from pathlib import Path

EVALS = Path(__file__).parent / "evals"
LABELS = ["spam", "ham"]
rng = random.Random(3)  # noqa: S311 - synthetic data, not security

ids = [f"m{i:03d}" for i in range(200)]
refs = {i: rng.choice(LABELS) for i in ids}
order = ids[:]
rng.shuffle(order)
main_ok = set(order[:170])


def flip(label: str) -> str:
    return "ham" if label == "spam" else "spam"


def preds(ok: set[str]) -> list[dict]:
    return [{"id": i, "output": refs[i] if i in ok else flip(refs[i])} for i in ids]


def jsonl(path: Path, objs: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(o) + "\n" for o in objs), encoding="utf-8", newline="\n")


data = [{"id": i, "input": f"synthetic message {i}", "reference": refs[i]} for i in ids]
jsonl(EVALS / "data.jsonl", data)
jsonl(EVALS / "predictions.jsonl", preds(main_ok))
jsonl(EVALS / "scenarios" / "predictions_ok.jsonl",
      preds((main_ok - set(order[:3])) | set(order[170:172])))
jsonl(EVALS / "scenarios" / "predictions_bad.jsonl",
      preds((main_ok - set(order[:14])) | set(order[170:172])))
changed = [dict(r) for r in data]
changed[0]["reference"] = flip(changed[0]["reference"])
jsonl(EVALS / "scenarios" / "data_changed.jsonl", changed)
print("wrote evals/data.jsonl, evals/predictions.jsonl and evals/scenarios/*")
