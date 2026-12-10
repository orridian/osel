"""Regenerate this demo's synthetic data deterministically: python generate.py

A support-ticket router is evaluated with two prompt versions on the SAME tickets.
Prompt v2 fixes some of v1's mistakes but breaks more tickets than it fixes:

  full/:  150 tickets  v1 right on 120 (80.0%)  v2 fixes 5, breaks 15 -> 110 (73.3%)
  pilot/:  30 tickets  v1 right on  24 (80.0%)  v2 fixes 1, breaks  3 ->  22 (73.3%)

Both folders show the same drop in the mean (-6.7 points); only the sample size differs.
The data is synthetic: it illustrates the method and says nothing about any real model or prompt.
Standard library only.
"""

from __future__ import annotations

import json
import random
from pathlib import Path

HERE = Path(__file__).parent
LABELS = ["billing", "technical", "account", "other"]


def write(folder: str, n: int, v1_correct: int, fixes: int, breaks: int, seed: int) -> None:
    rng = random.Random(seed)  # noqa: S311 - synthetic data, not security
    out = HERE / folder
    out.mkdir(exist_ok=True)
    ids = [f"t{i:03d}" for i in range(n)]
    refs = {i: rng.choice(LABELS) for i in ids}
    order = ids[:]
    rng.shuffle(order)  # spread right/wrong answers across the file
    v1_ok = set(order[:v1_correct])
    v2_ok = (v1_ok - set(order[:breaks])) | set(order[v1_correct : v1_correct + fixes])

    def wrong(label: str) -> str:
        return rng.choice([x for x in LABELS if x != label])

    def jsonl(name: str, rows: list[dict]) -> None:
        (out / name).write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8", newline="\n")

    jsonl("data.jsonl", [{"id": i, "input": f"synthetic ticket {i}", "reference": refs[i]} for i in ids])
    for version, ok in (("v1", v1_ok), ("v2", v2_ok)):
        jsonl(
            f"predictions_prompt_{version}.jsonl",
            [{"id": i, "output": refs[i] if i in ok else wrong(refs[i])} for i in ids],
        )
        (out / f"prompt_{version}.yaml").write_text(
            f"name: router-{folder}-prompt-{version}\ndataset: data.jsonl\n"
            f"predictions: predictions_prompt_{version}.jsonl\nmetrics: [exact_match]\nseed: 0\n",
            encoding="utf-8",
            newline="\n",
        )


write("full", 150, 120, fixes=5, breaks=15, seed=11)
write("pilot", 30, 24, fixes=1, breaks=3, seed=12)
print("wrote full/ and pilot/")
