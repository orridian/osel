"""The team's tests: one per case, then one gate over all the scores."""

import re
from pathlib import Path

import pytest
import support_bot
from regression_gate import build_run, cases_without_score, check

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
    if not scores:
        pytest.fail("no test recorded a score; run the whole suite, not only this test", pytrace=False)
    unknown = sorted(scores.keys() - {case["id"] for case in CASES})
    if unknown:
        pytest.fail(f"scores were recorded for unknown case ids, e.g. {unknown[:3]}", pytrace=False)
    current = build_run(CASES, scores, name=app_version)
    osel.save_run(current, ROOT / "runs" / "current.json")
    if request.config.getoption("--record-baseline"):
        missing = cases_without_score(current)
        if missing:
            pytest.fail(
                f"baseline not saved: {len(missing)} of {len(CASES)} cases have no finite numeric score,"
                f" e.g. {missing[:3]}", pytrace=False,
            )
        osel.save_run(current, BASELINE)
        average = current.aggregates["score"]["mean"]
        show_report(
            f"Recorded {len(CASES)} scores for {app_version} in {BASELINE.name}, average {average:.4f}."
        )
        return
    report, reasons = check(osel.load_run(BASELINE), current)
    show_report(report)
    if reasons:
        pytest.fail("; ".join(reasons), pytrace=False)
