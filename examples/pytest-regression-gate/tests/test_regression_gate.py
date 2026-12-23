"""Checks of the gate itself, on small made-up scores."""

import copy
from pathlib import Path

import make_data
import pytest
from regression_gate import build_run, cases_without_score, check

ROOT = Path(__file__).resolve().parents[1]
CASES = [{"id": f"c{i}", "question": f"q{i}", "expected": "x"} for i in range(100)]
BASELINE = build_run(CASES, {f"c{i}": 1 if i < 80 else 0 for i in range(100)}, "baseline")


def reasons_when(changed, cases=CASES):
    scores = {f"c{i}": 1 if i < 80 else 0 for i in range(100)} | changed
    return check(BASELINE, build_run(cases, {i: s for i, s in scores.items() if s is not None}, "new"))[1]


def test_small_drop_passes():
    assert reasons_when({"c0": 0, "c1": 0, "c2": 0, "c99": 1}) == []


def test_large_drop_fails():
    assert "mean degraded by 0.15" in reasons_when({f"c{i}": 0 for i in range(15)})[0]


def test_case_without_a_score_fails():
    assert "1 more example(s) failed" in reasons_when({"c0": None})[0]


def test_changed_case_needs_a_new_baseline():
    edited = [{**CASES[0], "question": "a different question"}, *CASES[1:]]
    assert "record a new baseline" in reasons_when({}, edited)[0]


GOOD = {f"c{i}": 1 for i in range(100)}


@pytest.mark.parametrize(
    ("scores", "bad"),
    [
        ({i.upper(): s for i, s in GOOD.items()}, 100),  # wrong ids
        (dict.fromkeys(GOOD, "pass"), 100),  # text instead of numbers
        ({i: float("nan") if n % 2 else 1 for n, i in enumerate(GOOD)}, 50),
        ({i: s for i, s in GOOD.items() if i != "c7"}, 1),
    ],
)
def test_unusable_baseline_never_passes(scores, bad):
    baseline = build_run(CASES, scores, "bad baseline")
    assert len(cases_without_score(baseline)) == bad
    for current in (GOOD, dict.fromkeys(GOOD, 0), scores):
        assert "record a new baseline" in check(baseline, build_run(CASES, current, "new"))[1][0]


def test_baseline_with_cases_cut_out_fails():
    baseline = copy.deepcopy(BASELINE)
    del baseline.examples[50:]
    assert "only 50 of 100 cases" in check(baseline, BASELINE)[1][0]


def test_committed_data_is_what_make_data_writes(tmp_path):
    make_data.main(tmp_path)
    for path in sorted(tmp_path.rglob("*.jsonl")):
        assert path.read_bytes() == (ROOT / path.relative_to(tmp_path)).read_bytes()
