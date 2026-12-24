"""``osel demo``: two built-in comparisons, so people can see osel work before they have data.

The scores are made up. They go through the same importer and comparison as a user's own files,
in a temporary folder that is deleted afterwards.
"""

from __future__ import annotations

import tempfile
from pathlib import Path

from osel.compare import Comparison, compare_runs
from osel.importers import import_scores
from osel.report import render_comparison

QUESTIONS = 100
BASELINE_CORRECT = 72

CANT_TELL = "Can't tell. 13 questions got better, but 10 got worse. Luck alone often does that."
CI_NOTE = '"IMPROVED (CI includes 0)" means the score went up, but the true change could be zero or a drop.'
WORSE = (
    "Yes, the evidence says so. 18 questions got worse and only 4 got better. "
    "Luck alone rarely does that."
)


def demo_scores(better: int, worse: int) -> tuple[list[int], list[int]]:
    """Old and new pass/fail scores for 100 questions; the old version gets 72 right."""
    old = [1] * BASELINE_CORRECT + [0] * (QUESTIONS - BASELINE_CORRECT)
    new = old.copy()
    new[:worse] = [0] * worse
    new[BASELINE_CORRECT:BASELINE_CORRECT + better] = [1] * better
    return old, new


def demo_comparison(better: int, worse: int) -> Comparison:
    with tempfile.TemporaryDirectory() as folder:
        records = []
        for name, scores in zip(("old", "new"), demo_scores(better, worse), strict=True):
            path = Path(folder) / f"{name}.csv"
            rows = "".join(f"q{i:03d},{score}\n" for i, score in enumerate(scores, start=1))
            path.write_text("id,score\n" + rows, encoding="utf-8")
            records.append(import_scores(path))
    return compare_runs(records[0], records[1], paired_method="auto")


def _verdict_lines(comparison: Comparison) -> str:
    """The table and the exact-test line of the normal comparison output."""
    lines = render_comparison(comparison).splitlines()
    return "\n".join(line for line in lines if line.startswith("  metric ") or line.startswith("  score"))


def render_demo() -> str:
    return "\n".join([
        "Two example changes to an AI app, each tested on the same 100 questions. The scores are made up.",
        "",
        "1. A new prompt: 72% -> 75%. Is it better?",
        "",
        _verdict_lines(demo_comparison(better=13, worse=10)),
        "",
        "   " + CANT_TELL,
        "   " + CI_NOTE,
        "",
        "2. A cheaper model: 72% -> 58%. Is it worse?",
        "",
        _verdict_lines(demo_comparison(better=4, worse=18)),
        "",
        "   " + WORSE,
        "",
        "Now try your own scores: two CSV files with the columns id and score.",
        "  osel import scores old.csv -o old.json",
        "  osel import scores new.csv -o new.json",
        "  osel compare old.json new.json --paired-method auto",
        "",
        "Using promptfoo, lm-eval, lighteval or DeepEval? See https://orridian.github.io/osel/docs/",
    ])
