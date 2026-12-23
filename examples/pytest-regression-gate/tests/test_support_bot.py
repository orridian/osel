"""The team's tests: one per case, then one gate over all the scores."""

import re
from pathlib import Path

import pytest
import support_bot
from regression_gate import build_run, check

import osel

ROOT = Path(__file__).resolve().parents[1]
BASELINE = ROOT / "baseline.json"
CASES = support_bot.read_jsonl(ROOT / "cases.jsonl")


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["id"])
def test_answer(case, app_version, scores):
    reply = support_bot.answer(case, app_version)
    # Things that must always hold stay ordinary asserts.
    assert reply.strip()
    # Quality is recorded, not asserted: one wrong answer should not turn the build red.
    right = re.search(rf"\b{re.escape(case['expected'])}\b", reply) is not None
    scores[case["id"]] = 1 if right else 0


def test_no_real_regression(request, app_version, scores, show_report):
    current = build_run(CASES, scores, name=app_version)
    osel.save_run(current, ROOT / "runs" / "current.json")
    if request.config.getoption("--record-baseline"):
        assert len(scores) == len(CASES), "run every case when you record a baseline"
        osel.save_run(current, BASELINE)
        show_report(f"Recorded {len(scores)} scores for {app_version} in {BASELINE.name}.")
        return
    report, reasons = check(osel.load_run(BASELINE), current)
    show_report(report)
    if reasons:
        pytest.fail("; ".join(reasons), pytrace=False)
