"""Regenerate this demo's synthetic data deterministically: python generate.py

Two "models" answer the same 240 short-answer questions. Each example has a hidden
difficulty and a shared random draw, so the two models tend to succeed and fail on the same
examples (as real models often do). Each answer is exact, partially right (one word dropped) or wrong.
The data is synthetic: it illustrates the method and says nothing about any real model.
Standard library only.
"""

from __future__ import annotations

import json
import random
from pathlib import Path

HERE = Path(__file__).parent
WORDS = ["red", "river", "north", "seven", "glass", "stone", "tower", "green", "silver", "bridge",
         "harbor", "maple", "winter", "copper", "falcon", "garden"]
N = 240
rng = random.Random(2026)  # noqa: S311 - synthetic data, not security


def answer(reference: str, difficulty: float, skill: float, shared_u: float) -> str:
    # mostly share the per-example draw, so the models succeed and fail together
    u = shared_u if rng.random() < 0.8 else rng.random()
    if u < skill - difficulty:
        return reference                           # exact
    if u < skill - difficulty + 0.25:
        return " ".join(reference.split()[:-1])    # partial: last word dropped
    return " ".join(rng.sample(WORDS, 2))          # wrong


rows, out_a, out_b = [], [], []
for i in range(N):
    ref = " ".join(rng.sample(WORDS, 3))
    difficulty = rng.random() * 0.6
    shared_u = rng.random()
    rows.append({"id": f"q{i:03d}", "input": f"synthetic question {i}", "reference": ref})
    out_a.append({"id": f"q{i:03d}", "output": answer(ref, difficulty, skill=0.85, shared_u=shared_u)})
    out_b.append({"id": f"q{i:03d}", "output": answer(ref, difficulty, skill=0.92, shared_u=shared_u)})


def jsonl(name: str, objs: list[dict]) -> None:
    (HERE / name).write_text("".join(json.dumps(o) + "\n" for o in objs), encoding="utf-8", newline="\n")


jsonl("data.jsonl", rows)
jsonl("predictions_model_a.jsonl", out_a)
jsonl("predictions_model_b.jsonl", out_b)
for m in ("a", "b"):
    (HERE / f"model_{m}.yaml").write_text(
        f"name: qa-model-{m}\ndataset: data.jsonl\npredictions: predictions_model_{m}.jsonl\n"
        "metrics: [exact_match, token_f1]\nseed: 0\n",
        encoding="utf-8",
        newline="\n",
    )
print("wrote data.jsonl, predictions_model_a.jsonl, predictions_model_b.jsonl, model_a.yaml, model_b.yaml")
