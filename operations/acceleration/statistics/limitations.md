# Statistical limitations

Complements `docs/statistics.md` and `docs/known-limitations.md`. Findings referenced as F1… are backed by `tests/test_stat_review_edge_cases.py`.

## Repeated-run variability

A single run per system ignores within-system randomness. Two runs of the *same* nondeterministic system can produce a paired CI that excludes zero. OSEL has no multi-run aggregation (e.g. averaging scores per example across seeds or a hierarchical bootstrap over runs and examples). Mitigation today: run several times, compare run-to-run, and set tolerances above observed same-system variation.

## Clustered / non-independent examples

The resampling unit is the single example. With clusters (k items per source document, paraphrase families, multi-turn dialogues), the effective sample size is closer to the number of clusters, and intervals will be too narrow by roughly the square root of the design effect. There is no cluster bootstrap option.

## Percentile bootstrap coverage at small n

The percentile bootstrap is first-order accurate and tends to under-cover at small n. In the exploratory simulation ([methodology.md §10](methodology.md#10-empirical-coverage-check-exploratory)) a +5 pt paired Bernoulli effect at n=10 was covered only ~61% of the time (nominal 95%), and ~0.92 at n=30. The `n < 30` warning is appropriate but not a guarantee above 30.

## Discrete metrics (0/1 accuracy, exact match)

- The paired difference of 0/1 metrics takes values in {-1, 0, 1}; only discordant pairs carry information. With few discordant pairs the interval is degenerate or near-degenerate.
- Zero-width `[0, 0]` intervals (no discordant pairs) appeared in 69% of n=10 and 32% of n=30 simulated datasets at 95% accuracy with 4% discordance. They "cover" a zero true difference trivially while giving no information.
- The uninformative-CI rule only catches exactly zero-width intervals with non-zero mean. A single discordant pair among many examples gives a narrow, non-zero-width interval that is not flagged.
- Bounds sit on a 1/n grid and are often seed-invariant; identical bounds across seeds are not evidence of precision.
- No exact alternative (McNemar exact / sign test on discordant pairs) is offered except the narrow sign-test rule for all-identical differences.

## Mixed paired/unpaired gate

`find_regressions` measures the size of a degradation with the unpaired `delta` (means over each run's own scored set) but uses the paired CI as the noise check. When scored sets differ, these can disagree in sign or magnitude. The error-count rule usually fires first, but with `max_new_errors > 0` a reviewer should check this interaction.

## Multiplicity

No adjustment. Warning only. With `require_ci` on k metrics, family-wise false alarm rate is up to k × (1 − confidence).

## Seed coupling to metric order

Metric *i* uses `seed + i`. Adding a metric before another changes the latter's bounds slightly. Reproducible, but surprising.

## Numerical edge cases (current behaviour)

- **F1 (bug, fixed 2026-12-09 in branch `acceleration-2026-12`):** run records loaded from disk were not validated for finite scores (Python `json` accepts `NaN`), so a corrupted record produced NaN paired statistics that could silently suppress a regression under `require_ci`. `compare_runs` now raises `InvalidInputError` (exit 2). Test: `test_compare_rejects_non_finite_scores_in_loaded_run`.
- **F2 (behaviour):** `stats.*` functions do not validate inputs. NaN gives at least one NaN bound, and which bound (and so whether `excludes_zero()` is True) depends on the Python version's NaN sorting (observed: 3.10–3.12 differ from 3.13–3.14); `[inf, -inf]` raises `ValueError` from `fsum`; finite values near 1e308 raise `OverflowError` in `mean`. Normal pipeline input is protected by `check_score`; library users calling `stats` directly are not.
- **F3 (behaviour):** very small `confidence` (e.g. 1e-9) collapses the interval to the bootstrap median, often exactly zero-width, which "excludes zero" whenever that median is non-zero. The uninformative-CI rule does not catch it: its sign-test condition `2 * 0.5**n > 1 - confidence` is never true when `1 - confidence` is close to 1. Confidence is user-configured, so this is a misuse risk rather than a defect; a reviewer may want a lower bound (e.g. confidence >= 0.5) enforced.
- **F4 (behaviour):** `n_resamples=1` returns a zero-width interval. Accepted without warning.

## Performance

Pure-Python resampling costs about n × B random draws: n=100,000 with B=100 took ~3.2 s locally (so ~30 s at the default B=1000, per metric, per interval). No vectorised path.

## What OSEL does not provide

No p-values, no power or sample-size calculation, no equivalence/non-inferiority test, no BCa or studentized intervals, no cluster or multi-run bootstrap, no stratification.
