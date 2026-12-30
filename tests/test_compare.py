from __future__ import annotations

import copy
import json
from dataclasses import replace

import pytest

from osel.cli import main
from osel.compare import _holm_adjusted, compare_runs, find_regressions
from osel.config import load_config
from osel.errors import IncompatibleRunsError, InvalidInputError
from osel.record import RunRecord, save_run
from osel.runner import run_evaluation

REFS = {f"k{i:02d}": f"v{i}" for i in range(40)}


def _run(make_eval, preds: dict[str, str], name: str, metrics=None) -> RunRecord:
    return run_evaluation(load_config(make_eval(REFS, preds, name=name, metrics=metrics)))


def _with_wrong(n: int) -> dict[str, str]:
    return {k: ("WRONG" if i < n else v) for i, (k, v) in enumerate(REFS.items())}


def test_equal_runs_unchanged(make_eval) -> None:
    a = _run(make_eval, REFS, "a")
    b = _run(make_eval, REFS, "b")
    cmp = compare_runs(a, b)
    assert cmp.compatible
    mc = cmp.metrics[0]
    assert mc.direction == "unchanged" and mc.delta == 0
    assert mc.paired_n == 40 and mc.paired_mean_diff == 0
    assert find_regressions(cmp) == []


def test_improved_and_degraded(make_eval) -> None:
    good, bad = _run(make_eval, _with_wrong(2), "good"), _run(make_eval, _with_wrong(20), "bad")
    worse = compare_runs(good, bad)
    assert worse.metrics[0].direction == "degraded"
    assert worse.metrics[0].ci_excludes_zero is True  # 18/40 flips is clearly not noise
    regs = find_regressions(worse)
    assert len(regs) == 1 and regs[0].metric == "exact_match"
    assert find_regressions(worse, tolerance=0.5) == []
    assert find_regressions(worse, per_metric={"exact_match": 0.5}) == []
    better = compare_runs(bad, good)
    assert better.metrics[0].direction == "improved"
    assert find_regressions(better) == []


def test_require_ci_ignores_noise(make_eval) -> None:
    a, b = _run(make_eval, _with_wrong(0), "a"), _run(make_eval, _with_wrong(1), "b")
    cmp = compare_runs(a, b)
    assert len(find_regressions(cmp)) == 1
    assert find_regressions(cmp, require_ci=True) == []  # one flip in 40: CI includes 0


def test_holm_uses_all_metrics_before_filtering(make_eval) -> None:
    a, b = _run(make_eval, REFS, "a"), _run(make_eval, _with_wrong(20), "b")
    cmp = compare_runs(a, b, paired_method="auto")
    mc = cmp.metrics[0]
    cmp.metrics = [
        replace(mc, metric="borderline", mcnemar_p=0.03),
        replace(mc, metric="improved", mcnemar_p=0.20, delta=0.5, direction="improved"),
        replace(mc, metric="clear", mcnemar_p=0.01),
    ]
    assert _holm_adjusted(cmp.metrics) == pytest.approx(
        {"clear": 0.03, "borderline": 0.06, "improved": 0.20}
    )
    assert [r.metric for r in find_regressions(cmp, require_ci=True)] == ["borderline", "clear"]
    assert [r.metric for r in find_regressions(cmp, require_ci=True, p_adjust="holm")] == ["clear"]
    cmp.confidence = 0.90
    assert len(find_regressions(cmp, require_ci=True, p_adjust="holm")) == 2


def test_holm_step_down_and_strict_cutoff(make_eval) -> None:
    cmp = compare_runs(_run(make_eval, REFS, "a"), _run(make_eval, _with_wrong(20), "b"))
    mc = cmp.metrics[0]
    cmp.metrics = [replace(mc, metric=name, mcnemar_p=0.025) for name in ("a", "b")]
    assert _holm_adjusted(cmp.metrics) == {"a": 0.05, "b": 0.05}
    assert not find_regressions(cmp, require_ci=True, p_adjust="holm")
    with pytest.raises(InvalidInputError, match="require-ci"):
        find_regressions(cmp, p_adjust="holm")
    with pytest.raises(InvalidInputError, match="p_adjust"):
        find_regressions(cmp, require_ci=True, p_adjust="unknown")


@pytest.mark.parametrize("output", [[], ["--json"]])
def test_check_holm_reports_missing_p_values(make_eval, tmp_path, capsys, output) -> None:
    a = save_run(_run(make_eval, REFS, "a"), tmp_path / "a.json")
    b = save_run(_run(make_eval, _with_wrong(20), "b"), tmp_path / "b.json")
    args = ["check", "--baseline", str(a), "--current", str(b), "--require-ci", *output]
    assert main(args) == 1
    default = capsys.readouterr()
    assert main([*args, "--p-adjust", "none"]) == 1
    assert capsys.readouterr() == default
    assert main([*args, "--p-adjust", "holm"]) == 0
    report = capsys.readouterr().out
    assert "exact_match" in report and "no p-value" in report
    if output:
        assert json.loads(report)["comparison"]["metrics"][0]["mcnemar_p"] is None
    assert main([*args, "--paired-method", "auto", "--p-adjust", "holm"]) == 1


def test_holm_keeps_error_and_missing_metric_checks(make_eval) -> None:
    cmp = compare_runs(_run(make_eval, REFS, "a"), _run(make_eval, REFS, "b"))
    cmp.metrics[0].current_n_errors = 1
    cmp.missing_in_current.append("missing")
    regs = find_regressions(cmp, require_ci=True, p_adjust="holm")
    assert [r.metric for r in regs] == ["missing", "exact_match"]


def test_lower_is_better_direction(make_eval) -> None:
    refs = {"a": "1", "b": "2"}
    m = ["abs_error"]
    base = run_evaluation(load_config(make_eval(refs, {"a": "1", "b": "2"}, "x", metrics=m)))
    cur = run_evaluation(load_config(make_eval(refs, {"a": "1", "b": "5"}, "y", metrics=m)))
    mc = compare_runs(base, cur).metrics[0]
    assert mc.direction == "degraded" and mc.degradation() == 1.5


def test_changed_dataset_is_incompatible(make_eval) -> None:
    a = _run(make_eval, REFS, "a")
    b = copy.deepcopy(a)
    b.dataset["identity"] = "sha256:different"
    with pytest.raises(IncompatibleRunsError, match="not comparable") as info:
        compare_runs(a, b)
    assert any("dataset changed" in d for d in info.value.details)
    cmp = compare_runs(a, b, allow_incompatible=True)
    assert not cmp.compatible and cmp.metrics[0].paired_ci_low is None


def test_metric_version_change_is_incompatible(make_eval) -> None:
    a = _run(make_eval, REFS, "a")
    b = copy.deepcopy(a)
    b.metrics["exact_match"]["version"] = "2"
    with pytest.raises(IncompatibleRunsError):
        compare_runs(a, b)


def test_missing_metric_is_regression(make_eval) -> None:
    a = _run(make_eval, REFS, "a", metrics=["exact_match", "token_f1"])
    b = _run(make_eval, REFS, "b", metrics=["exact_match"])
    cmp = compare_runs(a, b)
    assert cmp.missing_in_current == ["token_f1"]
    regs = find_regressions(cmp)
    assert [r.metric for r in regs] == ["token_f1"]


def test_same_run_warning(make_eval) -> None:
    a = _run(make_eval, REFS, "a")
    expected = f"baseline and current are the same run ({a.run_id}); nothing was compared"
    same = compare_runs(a, a)
    assert expected in same.warnings
    assert expected in same.to_dict()["warnings"]
    assert find_regressions(same) == []
    other = _run(make_eval, REFS, "b")
    assert other.run_id != a.run_id
    assert not any("same run" in w for w in compare_runs(a, other).warnings)


def test_same_run_warning_in_compare_and_check_output(
    make_eval, tmp_path, monkeypatch, capsys
) -> None:
    def run_cli(argv: list[str]) -> tuple[int, str]:
        code = main(argv)
        return code, capsys.readouterr().out

    a = _run(make_eval, REFS, "a")
    path = save_run(a, tmp_path / "a.json")
    monkeypatch.chdir(tmp_path)
    expected = f"baseline and current are the same run ({a.run_id}); nothing was compared"

    code, out = run_cli(["compare", str(path), str(path)])
    assert code == 0 and expected in out
    code, out = run_cli(["compare", str(path), str(path), "--json"])
    assert code == 0 and expected in json.loads(out)["warnings"]

    code, out = run_cli(["check", "--baseline", str(path), "--current", str(path)])
    assert code == 0 and expected in out
    code, out = run_cli(["check", "--baseline", str(path), "--current", str(path), "--json"])
    assert code == 0 and expected in json.loads(out)["comparison"]["warnings"]


def test_effect_size_cohens_dz_and_zero_variance() -> None:
    import math

    from osel.report import render_comparison

    def _rec(run_id: str, scores: list[float]) -> RunRecord:
        examples = [
            {"id": f"e{i}", "scores": {"m": s}, "errors": []} for i, s in enumerate(scores)
        ]
        mean = sum(scores) / len(scores)
        return RunRecord(
            schema_version=1,
            run_id=run_id,
            name=run_id,
            created_at="2026-12-20T00:00:00Z",
            osel_version="0.1.0",
            dataset={"path": "d.jsonl", "n_examples": len(scores), "identity": "id1"},
            metrics={"m": {"version": "1", "higher_is_better": True}},
            statistics={"confidence": 0.95, "bootstrap_samples": 200, "seed": 0},
            aggregates={"m": {"mean": mean, "n": len(scores), "n_errors": 0, "higher_is_better": True}},
            examples=examples,
            config={},
            environment={},
            warnings=[],
        )

    # diffs = [1, 2, 3, 2], mean = 2.0, sample var = 2/3, sd = sqrt(2/3), d_z = sqrt(6)
    cmp = compare_runs(_rec("b", [0.0, 0.0, 0.0, 0.0]), _rec("c", [1.0, 2.0, 3.0, 2.0]))
    mc = cmp.metrics[0]
    assert mc.effect_size == pytest.approx(math.sqrt(6.0))
    payload = cmp.to_dict()
    assert "effect_size" in payload["metrics"][0]
    assert payload["metrics"][0]["effect_size"] == pytest.approx(math.sqrt(6.0))
    text = render_comparison(cmp)
    assert "effect size d_z = +2.449" in text

    # zero-variance diffs = [0.5, 0.5, 0.5, 0.5] -> None
    cmp_zero = compare_runs(_rec("b2", [0.0, 0.0, 0.0, 0.0]), _rec("c2", [0.5, 0.5, 0.5, 0.5]))
    assert cmp_zero.metrics[0].effect_size is None
    assert cmp_zero.to_dict()["metrics"][0]["effect_size"] is None
    assert "effect size d_z" not in render_comparison(cmp_zero)


def _scored(run_id: str, scores: dict[str, float], higher_is_better: bool = True) -> RunRecord:
    """A run over ids e0..e9 where only the ids in ``scores`` were scored."""
    mean = sum(scores.values()) / len(scores)
    metric = {"version": "1", "higher_is_better": higher_is_better}
    return RunRecord(
        schema_version=1, run_id=run_id, name=run_id, created_at="2026-12-20T00:00:00Z", osel_version="0.1.0",
        dataset={"path": "d.jsonl", "n_examples": 10, "identity": "id1"}, metrics={"m": metric},
        statistics={"confidence": 0.95, "bootstrap_samples": 200, "seed": 0},
        aggregates={"m": {"mean": mean, "n": len(scores), "n_errors": 10 - len(scores)}},
        examples=[
            {"id": f"e{i}", "scores": {"m": scores[f"e{i}"]} if f"e{i}" in scores else {}, "errors": []}
            for i in range(10)
        ],
        config={}, environment={}, warnings=[],
    )


def test_effect_size_is_none_for_one_paired_example() -> None:
    mc = compare_runs(_scored("b", {"e0": 0.0}), _scored("c", {"e0": 1.0})).metrics[0]
    assert mc.paired_n == 1
    assert mc.effect_size is None


def test_effect_size_uses_only_examples_scored_in_both_runs() -> None:
    shared_b, shared_c = {"e0": 0.0, "e1": 0.0, "e2": 1.0}, {"e0": 1.0, "e1": 0.0, "e2": 1.0}
    alone = compare_runs(_scored("b", shared_b), _scored("c", shared_c)).metrics[0]
    more_b, more_c = {**shared_b, "e3": 1.0}, {**shared_c, "e4": 0.0}
    extra = compare_runs(_scored("b", more_b), _scored("c", more_c)).metrics[0]
    assert extra.scored_sets_differ and extra.paired_n == 3
    assert alone.effect_size == extra.effect_size == pytest.approx((1 / 3) / (1 / 3) ** 0.5)


def test_effect_size_sign_is_current_minus_baseline_for_lower_is_better() -> None:
    b = _scored("b", {"e0": 1.0, "e1": 2.0, "e2": 3.0}, higher_is_better=False)
    c = _scored("c", {"e0": 2.0, "e1": 4.0, "e2": 4.0}, higher_is_better=False)
    mc = compare_runs(b, c).metrics[0]
    assert mc.direction == "degraded"
    assert mc.effect_size is not None and mc.effect_size > 0


def test_effect_size_ignores_rounding_error_in_equal_differences() -> None:
    base = {"e0": 1e6 + 0.1, "e1": 2e6 + 0.3, "e2": 3e6 + 0.7}
    cur = {k: v + 0.1 for k, v in base.items()}
    assert len({cur[k] - base[k] for k in base}) > 1  # equal on paper, not in floating point
    assert compare_runs(_scored("b", base), _scored("c", cur)).metrics[0].effect_size is None


def test_effect_size_does_not_overflow_for_huge_scores() -> None:
    b = _scored("b", {"e0": 0.0, "e1": 0.0, "e2": 0.0, "e3": 0.0})
    c = _scored("c", {"e0": 1e200, "e1": 2e200, "e2": 3e200, "e3": 2e200})
    assert compare_runs(b, c).metrics[0].effect_size == pytest.approx(6**0.5)
