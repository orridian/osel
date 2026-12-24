"""Tests for Wilson intervals on binary metrics in osel run show."""

from __future__ import annotations

from osel.record import RunRecord
from osel.report import render_run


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
    assert "0.800" in out
    assert "[0.490, 0.943]" in out


def test_render_run_leaves_non_binary_metric_unchanged() -> None:
    record = _make_record({"rouge": [0.25, 0.75, 0.5, 0.5]})
    out = render_run(record)
    assert "0.5000" in out
    assert "[0.4000, 0.6000]" in out
