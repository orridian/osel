# Independent statistical review checklist

For a statistician reviewing OSEL's comparison methods. No independent review has taken place yet. Please record findings in a dated file (e.g. `review-YYYY-MM-DD.md`) or a GitHub issue; disagreement with any document here is welcome.

Materials: `src/osel/stats.py`, `src/osel/compare.py`, `src/osel/metrics.py` (`check_score`), [methodology.md](methodology.md), [assumptions.md](assumptions.md), [limitations.md](limitations.md), `docs/statistics.md`, `tests/test_stats.py`, `tests/test_stat_safety.py`, `tests/test_audit_edge_cases.py`, `tests/test_stat_review_edge_cases.py`, `coverage_sim.py`.

## A. Correctness of what is implemented
- [ ] `methodology.md` accurately describes the code (spot-check each section against source).
- [ ] Percentile bootstrap implementation: resampling with replacement, B resamples, quantile definition, alpha split.
- [ ] Linear-interpolation quantile matches a standard definition.
- [ ] All-equal shortcut (`[v, v]`) is appropriate.
- [ ] Paired differences are computed on the correct ID intersection with correct sign (current − baseline).
- [ ] `ci_excludes_zero` logic and sign-adjustment for `higher_is_better=False`.

## B. Appropriateness
- [ ] Is the percentile bootstrap a reasonable default for mean differences of bounded/0-1 metrics at n = 30–1000? Should BCa, studentized, or exact McNemar be offered or preferred?
- [ ] Is the `n < 30` warning threshold defensible? Should it depend on discordant-pair count for 0/1 metrics?
- [ ] Uninformative-CI rule: is the sign-test cutoff (n ≥ 6 at 95%) sound? Should near-degenerate intervals (few discordant pairs) also be flagged?
- [ ] Mixed gate: unpaired `delta` for magnitude + paired CI for noise. Acceptable, or should magnitude use `paired_mean_diff`?
- [ ] Multiplicity: is a warning sufficient, or should the gate support Holm/Bonferroni?
- [ ] Seed-per-metric (`seed + i`) design.

## C. Wording
- [ ] `docs/statistics.md` "What the intervals mean" section is not misleading.
- [ ] Warnings are accurate and not over- or under-stated.
- [ ] No implied claims of significance testing.

## D. Evidence
- [ ] Rerun `coverage_sim.py` (and with larger `--reps`, `--resamples 1000`); do results support the limitations as written?
- [ ] Suggest additional scenarios (clustered data, skewed continuous scores, near-ceiling accuracy).
- [ ] Review edge-case tests; confirm F1 is a defect and F2–F4 are acceptable/documented.

## E. Summary
- [ ] Blocking issues (would make a published comparison misleading).
- [ ] Non-blocking recommendations.
- [ ] Reviewer's statement of scope (what was and was not checked) and any conflicts of interest.
