# Proposed study 001: comparing two model versions on paired examples at limited sample sizes

Status: **proposed study** — draft protocol, not yet committed as final, not yet run. Dates and decisions are recorded in the deviations log at the end.

## 1. Research question

When two versions of a model are evaluated on the **same** examples, how do common comparison methods behave at the sample sizes typical of small evaluation sets (n = 10 to 1,000)?

Methods compared:

1. **Paired percentile bootstrap** of the mean per-example difference (what `osel compare` does).
2. **Unpaired percentile bootstrap** of the difference in means (resample each run independently).
3. **Exact McNemar / sign test** on discordant pairs (binary metrics), with the matching exact CI where defined.
4. **Naive mean difference** with no uncertainty estimate (decide "better" if the difference exceeds a threshold, including 0).

Sub-questions:

- Q1. Empirical coverage of each interval method at nominal 95%.
- Q2. False-alarm rate (claiming a change when there is none) and detection rate (power) at fixed effect sizes.
- Q3. How these depend on n, base accuracy, the discordance rate (agreement between versions), and clustering of examples.
- Q4. How often the naive method's decision disagrees with the others.

## 2. Hypotheses (stated before running)

- H1. The paired bootstrap has higher power than the unpaired bootstrap when versions agree on most examples, at equal nominal coverage.
- H2. Percentile bootstrap intervals under-cover at n < 30, more so when discordant pairs are rare.
- H3. Exact McNemar keeps its nominal false-alarm rate at all n, at some cost in power.
- H4. Naive mean difference produces false alarms at a rate near 50% under the null when ties are rare (any non-zero difference is "a change").
- H5. With clustered examples, all example-level methods are anti-conservative.

These are expectations to test, not claims.

## 3. Data

### 3a. Simulated data (primary)

Paired outcomes drawn from controlled joint distributions (cells p11, p10, p01, p00), so the true difference is known exactly. Grid (to be fixed before the main run):

- n ∈ {10, 20, 30, 50, 100, 200, 500, 1000}
- baseline accuracy ∈ {0.5, 0.7, 0.9, 0.97}
- discordance rate ∈ {2%, 10%, 30%}
- true difference ∈ {0, +1 pt, +3 pt, +5 pt, +10 pt} (where feasible for the cell constraints)
- clustering: none, or clusters of size 5 with intra-cluster correlation ∈ {0.2, 0.5}
- continuous-score variant (e.g. token F1 drawn from a Beta mixture) for the bootstrap methods

No license questions arise for simulated data.

### 3b. Real-data case studies (secondary)

Use per-example outputs of two versions of an openly available model on public benchmark test sets, subsampled to the n values above, to show the methods on realistic discordance patterns. Ground truth for coverage is not available here; real data is illustrative only.

| Candidate | Task | License |
|---|---|---|
| BoolQ | yes/no QA | TO VERIFY |
| ARC (Easy/Challenge) | multiple-choice science QA | TO VERIFY |
| GSM8K | grade-school math, exact answer | TO VERIFY |
| MMLU | multiple-choice knowledge | TO VERIFY |

Before use, each license must be checked at its primary source (dataset card and original release), recorded with the URL and access date in the study's `DATA.md`, and redistribution decided accordingly (publish data references and hashes, not data, if redistribution is unclear). Model licenses must be checked the same way.

## 4. Metrics (outcomes of the study)

- Empirical coverage of 95% intervals (fraction containing the true difference), with Monte Carlo standard error.
- False-alarm rate under true difference 0; detection rate under each non-zero difference.
- Mean interval width; fraction of degenerate (zero-width) intervals.
- Decision agreement matrix between methods.
- Runtime per comparison (secondary).

Replications per grid cell: at least 2,000 (MC SE ≈ 0.5 pt at 95% coverage); bootstrap resamples B = 2,000 for the main run. Exact numbers are fixed in the final protocol.

## 5. Assumptions

- Simulated examples are i.i.d. within the non-clustered conditions.
- The joint distribution of paired outcomes is a reasonable stand-in for real model-version comparisons (checked qualitatively against the real-data case studies).
- One "run" per version: within-model randomness is either absent or modelled explicitly in an extension.

## 6. Sample-size limitations

- At n ≤ 20 most methods have very low power for effects under 10 points; results there mainly describe failure modes.
- With rare discordance (2%) and n ≤ 50, many datasets have zero discordant pairs; methods will be compared on how they report that, not on coverage alone.
- Simulation results only generalise to the grid that was run.

## 7. Environment recording

Each run records: OS and version, CPU model, Python version, `osel` version and git commit, versions of any other packages, random seeds (master seed and per-cell derivation), wall-clock time, and the exact command. The [artifact template](artifact-template/) includes `capture_environment.py` for this. Real-data runs additionally record model identifiers and revisions, inference settings (temperature, max tokens), and dataset identity hashes from `osel` run records.

## 8. Scripts and artifacts plan

```text
benchmarks/study-001-paired-comparisons/
  PROTOCOL.md            # this document, frozen with a date before the main run
  README.md              # rerun instructions on a clean machine
  MANIFEST.json          # from artifact-template/manifest.template.json
  environment.json       # from capture_environment.py
  sim/
    generate.py          # joint-distribution and clustered generators, seeded
    methods.py           # the four methods; paired bootstrap calls osel.stats
    run_grid.py          # writes results/raw/*.jsonl, one row per replication
    summarize.py         # coverage, rates, widths, MC SE -> results/summary.csv
  real/
    DATA.md              # sources, licenses (verified), hashes, access dates
    configs/             # osel configs
    runs/                # osel run records
  results/
  RESULTS.md             # results, limitations, deviations, label
```

Scripts use the standard library, `osel`, and (only if needed for exact binomial tails) a pinned, documented dependency. The existing exploratory script `operations/acceleration/statistics/coverage_sim.py` is a starting point, not part of the study.

## 9. Threats to validity

- **Construct:** coverage of a mean-difference interval may not be what practitioners care about (they decide ship / don't ship); we also report decision rates.
- **Internal:** bugs in method implementations; mitigated by unit tests against known values and by independent review. Seed reuse across cells could correlate results; per-cell seeds are derived from a master seed.
- **External:** simulated joint distributions may not match real model pairs; real-data case studies are small and benchmark-specific; benchmark contamination affects real accuracies but not the statistical behaviour studied.
- **Conclusion:** finite replications (MC error is reported); multiple grid cells invite cherry-picking, so all cells are reported.
- **Conflict of interest:** the study is run by OSEL's maintainers and one method is OSEL's own; negative results for OSEL's method will be published with equal prominence.

## 10. Invitation for independent review

We are looking for an independent reviewer for this protocol **before** the main run, and for a reproduction afterwards. See [reviewer-guide.md](reviewer-guide.md) and [collaboration-proposal.md](collaboration-proposal.md). No reviewer has been engaged yet.

## Deviations log

| Date | Change | Reason |
|---|---|---|
| 2026-12-09 | Draft created | — |
