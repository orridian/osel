"""Exact paired method for binary metrics (paired_method="auto")."""

from __future__ import annotations

import json
import math
import random

import pytest

import osel
from osel import stats
from osel.compare import compare_runs, find_regressions
from osel.errors import InvalidInputError
from osel.record import RunRecord

# --- McNemar exact: hand-computed values -------------------------------------------------


@pytest.mark.parametrize(
    ("b", "c", "expected"),
    [
        (0, 0, 1.0),
        (3, 3, 1.0),
        (0, 1, 1.0),
        (0, 5, 2 / 32),  # 0.0625
        (5, 0, 2 / 32),
        (1, 9, 2 * 11 / 1024),  # (C(10,0)+C(10,1)) / 2^10, doubled
        (2, 8, 2 * 56 / 1024),  # (1+10+45) / 1024, doubled
        (0, 10, 2 / 1024),
        (12, 18, None),  # checked by symmetry below
    ],
)
def test_mcnemar_exact_values(b: int, c: int, expected: float | None) -> None:
    p = stats.mcnemar_exact(b, c)
    assert p == stats.mcnemar_exact(c, b)
    assert 0 < p <= 1
    if expected is not None:
        assert p == pytest.approx(expected, abs=1e-15)


def test_mcnemar_large_counts_are_finite() -> None:
    p = stats.mcnemar_exact(600, 700)
    assert 0 < p < 0.01 and math.isfinite(p)


def test_mcnemar_rejects_negative() -> None:
    with pytest.raises(ValueError):
        stats.mcnemar_exact(-1, 2)


# --- Wilson ------------------------------------------------------------------------------


def test_wilson_known_values() -> None:
    # Wilson 95% for 0/10: upper = z^2/(n+z^2) = 0.27753...
    iv = stats.wilson(0, 10)
    assert iv.low == 0.0
    assert iv.high == pytest.approx(0.2775328, abs=1e-6)
    iv = stats.wilson(10, 10)
    assert iv.high == 1.0 and iv.low == pytest.approx(1 - 0.2775328, abs=1e-6)
    iv = stats.wilson(5, 10)
    assert iv.low == pytest.approx(0.2365931, abs=1e-6)
    assert iv.high == pytest.approx(0.7634069, abs=1e-6)


# --- Newcombe paired interval: properties ------------------------------------------------


def test_newcombe_symmetric_when_no_discordance() -> None:
    iv = stats.newcombe_paired_interval(5, 0, 0, 5)
    assert iv.low == pytest.approx(-iv.high)
    assert not iv.excludes_zero()


def test_newcombe_contains_estimate_and_is_bounded() -> None:
    rng = random.Random(1)
    for _ in range(500):
        cells = [rng.randint(0, 30) for _ in range(4)]
        if sum(cells) == 0:
            continue
        both, b, c, neither = cells
        n = sum(cells)
        iv = stats.newcombe_paired_interval(both, b, c, neither)
        theta = (c - b) / n
        assert -1 <= iv.low <= theta + 1e-12
        assert theta - 1e-12 <= iv.high <= 1


def test_newcombe_swap_runs_mirrors_interval() -> None:
    a = stats.newcombe_paired_interval(30, 2, 8, 10)
    m = stats.newcombe_paired_interval(30, 8, 2, 10)
    assert a.low == pytest.approx(-m.high) and a.high == pytest.approx(-m.low)


def test_newcombe_narrows_with_more_data() -> None:
    small = stats.newcombe_paired_interval(30, 2, 8, 10)
    big = stats.newcombe_paired_interval(300, 20, 80, 100)
    assert (big.high - big.low) < (small.high - small.low)


def test_paired_binary_counts() -> None:
    base = [1, 1, 0, 0, 1, 0]
    cur = [1, 0, 1, 1, 1, 0]
    r = stats.paired_binary(base, cur)
    assert r is not None
    assert (r.discordant_b, r.discordant_c, r.n) == (1, 2, 6)
    assert r.mean_diff == pytest.approx(1 / 6)
    assert r.mcnemar_p == 1.0


def test_paired_binary_rejects_graded() -> None:
    with pytest.raises(ValueError):
        stats.paired_binary([0.5, 1], [1, 0])


# --- Coverage: the reason this exists ----------------------------------------------------


def _simulate(n: int, p_base: float, effect: float, rho_flip: float, rng: random.Random):
    """Correlated paired Bernoulli: current copies baseline with prob rho_flip, else redraws."""
    base, cur = [], []
    p_cur = p_base + effect
    for _ in range(n):
        x = 1 if rng.random() < p_base else 0
        if rng.random() < rho_flip:
            # Keep the pair, then nudge towards the target margin.
            y = x
            if x == 0 and rng.random() < max(0.0, effect) / max(1e-9, 1 - p_base):
                y = 1
        else:
            y = 1 if rng.random() < p_cur else 0
        base.append(x)
        cur.append(y)
    return base, cur


@pytest.mark.parametrize("n", [20, 50])
def test_exact_interval_coverage_beats_bootstrap(n: int) -> None:
    """Under no true change, the exact interval should cover 0 at roughly the nominal rate."""
    rng = random.Random(1234 + n)
    reps = 400
    exact_cover = boot_cover = 0
    for r in range(reps):
        base, cur = _simulate(n, 0.7, 0.0, 0.5, rng)
        ex = stats.paired_binary(base, cur)
        assert ex is not None
        exact_cover += not ex.interval.excludes_zero()
        bt = stats.paired_difference(base, cur, n_resamples=400, seed=r)
        assert bt is not None and bt.interval is not None
        boot_cover += not bt.interval.excludes_zero()
    assert exact_cover / reps >= 0.93
    assert exact_cover >= boot_cover - 4  # not worse than bootstrap beyond MC noise


# --- Wiring through compare / check ------------------------------------------------------


def _record(name: str, scores: list[float], metric: str = "exact_match") -> RunRecord:
    """Build a real run through the SDK so the record is exactly what users get."""
    if metric == "exact_match":
        rows = [{"id": f"e{i}", "input": str(i), "reference": "y"} for i in range(len(scores))]
        preds = {f"e{i}": ("y" if s == 1 else "n") for i, s in enumerate(scores)}
    else:  # abs_error: graded, lower is better
        rows = [{"id": f"e{i}", "input": str(i), "reference": 0.0} for i in range(len(scores))]
        preds = {f"e{i}": s for i, s in enumerate(scores)}
    return osel.evaluate(rows, predictions=preds, metrics=[metric], name="t", seed=0)


def _pair() -> tuple[RunRecord, RunRecord]:
    base = [1.0] * 12 + [0.0] * 8
    cur = [1.0] * 10 + [0.0] * 2 + [0.0] * 8  # two flips worse
    return _record("base", base), _record("cur", cur)


def test_default_is_bootstrap_and_hints_for_binary() -> None:
    b, c = _pair()
    cmp = compare_runs(b, c)
    assert cmp.paired_method == "bootstrap"
    mc = cmp.metrics[0]
    assert mc.paired_method == "bootstrap"
    assert mc.mcnemar_p is None
    assert any("--paired-method auto" in w for w in cmp.warnings)


def test_auto_uses_exact_for_binary() -> None:
    b, c = _pair()
    cmp = compare_runs(b, c, paired_method="auto")
    mc = cmp.metrics[0]
    assert mc.paired_method == "exact-binary"
    assert (mc.discordant_b, mc.discordant_c) == (2, 0)
    assert mc.mcnemar_p == pytest.approx(0.5)
    assert mc.ci_excludes_zero is False  # two flips out of 20 is not evidence
    assert not find_regressions(cmp, require_ci=True)
    assert find_regressions(cmp)  # without --require-ci the mean still dropped
    json.dumps(cmp.to_dict())


def test_auto_is_seed_independent() -> None:
    b, c = _pair()
    one = compare_runs(b, c, paired_method="auto", seed=1).metrics[0]
    two = compare_runs(b, c, paired_method="auto", seed=99).metrics[0]
    assert (one.paired_ci_low, one.paired_ci_high) == (two.paired_ci_low, two.paired_ci_high)


def test_auto_keeps_bootstrap_for_graded() -> None:
    b = _record("b", [0.1, 0.5, 0.9, 0.4, 0.7], metric="abs_error")
    c = _record("c", [0.2, 0.4, 0.8, 0.5, 0.6], metric="abs_error")
    mc = compare_runs(b, c, paired_method="auto").metrics[0]
    assert mc.paired_method == "bootstrap"


def test_unknown_method_is_invalid_input() -> None:
    b, c = _pair()
    with pytest.raises(InvalidInputError):
        compare_runs(b, c, paired_method="magic")


@pytest.mark.parametrize(
    ("lower_is_better", "current", "result", "flips", "counts"),
    [
        (False, [0, 0, 0, 0], "DEGRADED", "2 worse, 0 better", (2, 0)),
        (False, [1, 1, 1, 0], "IMPROVED", "0 worse, 1 better", (0, 1)),
        (True, [0, 0, 0, 0], "IMPROVED", "0 worse, 2 better", (2, 0)),
        (True, [1, 1, 1, 0], "DEGRADED", "1 worse, 0 better", (0, 1)),
    ],
)
def test_flip_labels_follow_metric_direction(lower_is_better, current, result, flips, counts) -> None:
    from osel.report import render_comparison

    def run(name: str, scores: list[int]) -> RunRecord:
        rec = osel.evaluate(
            [{"id": str(i), "input": i, "reference": "1"} for i in range(4)],
            metrics=["exact_match"], predictions={str(i): str(s) for i, s in enumerate(scores)}, name=name,
        )
        rec.metrics["exact_match"]["higher_is_better"] = not lower_is_better
        return rec

    cmp = compare_runs(run("b", [1, 1, 0, 0]), run("c", current), paired_method="auto")
    text = render_comparison(cmp)
    assert f"  {result} (CI includes 0)" in text
    assert f"flips {flips}; McNemar" in text
    # Only the label depends on direction: b is always 1 -> 0 and c is always 0 -> 1.
    assert (cmp.metrics[0].discordant_b, cmp.metrics[0].discordant_c) == counts


def _flips(n_worse: int, n_better: int) -> tuple[RunRecord, RunRecord]:
    """40 paired examples; n_worse go 1 -> 0 and n_better go 0 -> 1."""
    base = [1.0] * 20 + [0.0] * 20
    cur = [0.0] * n_worse + [1.0] * (20 - n_worse) + [1.0] * n_better + [0.0] * (20 - n_better)
    return _record("base", base), _record("cur", cur)


def _few_changed(warnings: list[str]) -> list[str]:
    return [w for w in warnings if "questions changed between runs" in w]


def test_warns_when_five_or_fewer_questions_changed() -> None:
    b, c = _flips(5, 0)
    cmp = compare_runs(b, c, paired_method="auto")
    mc = cmp.metrics[0]
    assert (mc.discordant_b, mc.discordant_c) == (5, 0)
    assert _few_changed(cmp.warnings) == [
        "metric 'exact_match': only 5 questions changed between runs; "
        "at least 6 are needed for McNemar p < 0.05"
    ]
    b, c = _flips(2, 3)
    assert _few_changed(compare_runs(b, c, paired_method="auto").warnings)


def test_no_few_changed_warning_with_six_changes() -> None:
    b, c = _flips(0, 6)
    cmp = compare_runs(b, c, paired_method="auto")
    mc = cmp.metrics[0]
    assert (mc.discordant_b, mc.discordant_c) == (0, 6)
    assert not _few_changed(cmp.warnings)


def test_no_few_changed_warning_without_exact_method_or_changes() -> None:
    b, c = _flips(3, 0)
    assert not _few_changed(compare_runs(b, c).warnings)  # bootstrap default
    b, c = _flips(0, 0)
    assert not _few_changed(compare_runs(b, c, paired_method="auto").warnings)


def test_few_changed_warning_is_singular_for_one_change() -> None:
    b, c = _flips(1, 0)
    warnings = compare_runs(b, c, paired_method="auto").warnings
    assert (
        "metric 'exact_match': only 1 question changed between runs; "
        "at least 6 are needed for McNemar p < 0.05"
        in warnings
    )


@pytest.mark.parametrize(
    ("confidence", "needed", "alpha"),
    [(0.9, 5, "0.1"), (0.9375, 6, "0.0625"), (0.95, 6, "0.05"), (0.99, 8, "0.01"), (0.999, 11, "0.001")],
)
def test_few_changed_threshold_follows_confidence(confidence, needed, alpha) -> None:
    from osel.stats import mcnemar_exact

    # The threshold is the first count at which a one-sided split gets below 1 - confidence.
    assert mcnemar_exact(0, needed) < 1 - confidence <= mcnemar_exact(0, needed - 1)
    b, c = _flips(needed - 1, 0)
    warned = _few_changed(compare_runs(b, c, paired_method="auto", confidence=confidence).warnings)
    assert len(warned) == 1 and warned[0].endswith(f"at least {needed} are needed for McNemar p < {alpha}")
    b, c = _flips(needed, 0)
    assert not _few_changed(compare_runs(b, c, paired_method="auto", confidence=confidence).warnings)
