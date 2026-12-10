"""The claims made in examples/reference/*/README.md must stay true."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from osel.cli import main
from osel.compare import compare_runs, find_regressions
from osel.config import load_config
from osel.errors import IncompatibleRunsError
from osel.runner import run_evaluation

REF = Path(__file__).parent.parent / "examples" / "reference"


def _run(cfg: Path):  # noqa: ANN202
    return run_evaluation(load_config(cfg))


@pytest.mark.parametrize("demo", ["prompt-regression", "model-comparison", "ci-regression"])
def test_generators_reproduce_committed_data(demo: str, tmp_path: Path) -> None:
    copy = tmp_path / demo
    shutil.copytree(REF / demo, copy)
    subprocess.run([sys.executable, "generate.py"], cwd=copy, check=True, capture_output=True)
    for f in sorted(p for p in (REF / demo).rglob("*") if p.suffix in {".jsonl", ".yaml"}):
        assert (copy / f.relative_to(REF / demo)).read_bytes() == f.read_bytes(), f


@pytest.mark.parametrize(
    ("folder", "n", "low", "high", "excludes_zero"),
    [("full", 150, -0.1267, -0.0133, True), ("pilot", 30, -0.2, 0.0667, False)],
)
def test_prompt_regression(folder: str, n: int, low: float, high: float, excludes_zero: bool) -> None:
    d = REF / "prompt-regression" / folder
    v1, v2 = _run(d / "prompt_v1.yaml"), _run(d / "prompt_v2.yaml")
    assert v1.aggregates["exact_match"]["mean"] == pytest.approx(0.8)
    assert v2.aggregates["exact_match"]["mean"] == pytest.approx(110 / 150)
    mc = compare_runs(v1, v2).metrics[0]
    assert mc.paired_n == n and mc.direction == "degraded"
    assert (mc.paired_ci_low, mc.paired_ci_high) == pytest.approx((low, high), abs=1e-4)
    assert mc.ci_excludes_zero is excludes_zero
    limits = {"exact_match": 0.02}
    assert [r.metric for r in find_regressions(compare_runs(v1, v2), per_metric=limits)] == ["exact_match"]
    with_ci = find_regressions(compare_runs(v1, v2), per_metric=limits, require_ci=True)
    assert bool(with_ci) is excludes_zero  # --require-ci fails full/, passes pilot/


def test_model_comparison(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    d = REF / "model-comparison"
    a, b = _run(d / "model_a.yaml"), _run(d / "model_b.yaml")
    assert a.aggregates["exact_match"]["mean"] == pytest.approx(0.5167, abs=1e-4)
    assert b.aggregates["exact_match"]["mean"] == pytest.approx(0.6417, abs=1e-4)
    cmp = compare_runs(a, b)
    by = {m.metric: m for m in cmp.metrics}
    assert all(m.paired_n == 240 and m.ci_excludes_zero is True for m in cmp.metrics)
    assert (by["exact_match"].paired_ci_low, by["exact_match"].paired_ci_high) == pytest.approx(
        (0.0750, 0.1792), abs=1e-4)
    assert (by["token_f1"].paired_ci_low, by["token_f1"].paired_ci_high) == pytest.approx(
        (0.0416, 0.1225), abs=1e-4)
    # the separate token_f1 intervals overlap although the paired interval excludes zero
    assert b.aggregates["token_f1"]["ci_low"] < a.aggregates["token_f1"]["ci_high"]
    store = tmp_path / "store"
    out_file = str(tmp_path / "b.json")
    assert main(["--store", str(store), "eval", "run", str(d / "model_b.yaml"), "-o", out_file]) == 0
    capsys.readouterr()
    assert main(["report", str(tmp_path / "b.json"), "--format", "markdown"]) == 0
    out = capsys.readouterr().out
    assert "| exact_match | 0.6417 | [0.5833, 0.7042] | 240 | 0 |" in out
    assert "| token_f1 | 0.8317 | [0.7942, 0.8675] | 240 | 0 |" in out


def test_ci_regression_exit_codes(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ev = tmp_path / "evals"
    shutil.copytree(REF / "ci-regression" / "evals", ev)
    store = str(tmp_path / "store")
    base, cur = str(ev / "baseline.json"), str(ev / "current.json")

    def evaluate(out: str) -> None:
        assert main(["--store", store, "eval", "run", str(ev / "config.yaml"), "-o", out]) == 0

    def check(*extra: str) -> int:
        capsys.readouterr()
        return main(["--store", store, "check", "--baseline", base, "--current", cur, *extra])

    gate = ("--max-drop", "exact_match=0.02")
    evaluate(base)
    shutil.copy(ev / "scenarios" / "predictions_ok.jsonl", ev / "predictions.jsonl")
    evaluate(cur)
    assert check(*gate) == 0
    assert "-0.0050    200         [-0.0250, 0.0150]" in capsys.readouterr().out
    shutil.copy(ev / "scenarios" / "predictions_bad.jsonl", ev / "predictions.jsonl")
    evaluate(cur)
    assert check(*gate) == 1
    assert "mean degraded by 0.06 (allowed 0.02)" in capsys.readouterr().out
    shutil.copy(ev / "scenarios" / "data_changed.jsonl", ev / "data.jsonl")
    evaluate(cur)
    assert check(*gate) == 2
    assert "dataset changed" in capsys.readouterr().err
    base = str(ev / "missing.json")
    assert check() == 2
    assert check("--missing-baseline", "warn") == 0
    assert "check skipped" in capsys.readouterr().err
    with pytest.raises(IncompatibleRunsError):
        compare_runs(_run(REF / "ci-regression" / "evals" / "config.yaml"), _run(ev / "config.yaml"))


def test_ci_example_workflow_is_safe() -> None:
    yml = (REF / "ci-regression" / "example-workflow.yml").read_text(encoding="utf-8")
    assert "on: [pull_request]" in yml and "permissions:\n  contents: read" in yml
    assert "--max-drop exact_match=0.02" in yml
    assert not (REF / "ci-regression" / ".github").exists()
