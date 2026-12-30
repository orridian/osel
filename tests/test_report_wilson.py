"""Tests for Wilson intervals on binary metrics in osel run show."""

from __future__ import annotations

import pytest

from osel.record import RunRecord
from osel.report import render_run, render_run_markdown, run_summary


def _make_record(scores_by_metric: dict[str, list[float]]) -> RunRecord:
    n = len(next(iter(scores_by_metric.values())))
    examples = [
        {
            "id": f"ex-{i}",
            "scores": {m: vals[i] for m, vals in scores_by_metric.items()},
            "errors": [],
        }
        for i in range(n)
    ]
    aggregates = {}
    metrics = {}
    for m, vals in scores_by_metric.items():
        mean = sum(vals) / len(vals)
        aggregates[m] = {
            "mean": mean,
            "ci_low": max(0.0, mean - 0.1),
            "ci_high": min(1.0, mean + 0.1),
            "n": len(vals),
            "n_errors": 0,
            "higher_is_better": True,
            "small_sample": len(vals) < 30,
        }
        metrics[m] = {"version": "1", "higher_is_better": True}
    return RunRecord(
        schema_version=1,
        run_id="run-wilson-test",
        name="wilson-test",
        created_at="2026-12-20T00:00:00Z",
        osel_version="0.1.0",
        dataset={"path": "data.jsonl", "n_examples": n, "identity": "sha256:test"},
        metrics=metrics,
        statistics={"confidence": 0.95, "bootstrap_samples": 1000, "seed": 0},
        aggregates=aggregates,
        examples=examples,
        config={},
        environment={},
        warnings=[],
    )


def test_render_run_shows_wilson_interval_for_binary_metric() -> None:
    record = _make_record({"exact_match": [1.0] * 8 + [0.0] * 2})
    out = render_run(record)
    assert "0.8000" in out
    assert "[0.490, 0.943]" in out


def test_render_run_leaves_non_binary_metric_unchanged() -> None:
    record = _make_record({"rouge": [0.25, 0.75, 0.5, 0.5]})
    out = render_run(record)
    assert "0.5000" in out
    assert "[0.4000, 0.6000]" in out


@pytest.mark.parametrize(
    ("passed", "n", "mean", "interval"),
    [
        (0, 5, "0.0000", "[0.000, 0.434]"),
        (5, 5, "1.0000", "[0.566, 1.000]"),
        (1, 1, "1.0000", "[0.207, 1.000]"),
    ],
)
def test_render_run_wilson_interval_at_the_boundaries(passed, n, mean, interval) -> None:
    record = _make_record({"exact_match": [1.0] * passed + [0.0] * (n - passed)})
    row = next(line for line in render_run(record).splitlines() if "exact_match" in line)
    assert row.split()[1] == mean
    assert interval in row


def test_markdown_report_and_summary_keep_the_bootstrap_interval() -> None:
    record = _make_record({"exact_match": [1.0] * 8 + [0.0] * 2})
    assert "| exact_match | 0.8000 | [0.7000, 0.9000] |" in render_run_markdown(record)
    assert run_summary(record)["aggregates"]["exact_match"]["ci_low"] == pytest.approx(0.7)
