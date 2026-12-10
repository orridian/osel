# Benchmark methodology (all studies)

Applies to every study in this program. Extends the [Reproducibility Program](../programs/reproducibility-program.md).

## Before running
1. Write the protocol (question, hypotheses, data, metrics, analysis plan, stopping rule) and commit it with a date. Changes afterwards go in a deviations log.
2. Fix seeds, replication counts and the primary outcome in advance. One primary metric per question.

## Data
- Record source, version, license (verified at the primary source, with URL and access date; otherwise marked TO VERIFY and not used), and the `osel` dataset identity hash.
- Publish data only if the license permits redistribution; otherwise publish references, download instructions and hashes.
- Document any filtering, subsampling (with seed) and exclusions.

## Systems and comparisons
- Same data, metrics, prompts and budget for every system compared. Report every configuration that was run, not just the best.
- Record model identifiers, revisions and inference settings.
- For nondeterministic systems, run multiple times and report run-to-run variability.

## Statistics
- Report point estimates with intervals and n. State the method (e.g. paired percentile bootstrap, B, seed).
- State the unit of resampling and whether examples may be clustered.
- No "significant" labels without a stated test and level; adjust or warn for multiple comparisons.
- Report Monte Carlo error for simulation results.

## Environment
- Capture with `artifact-template/capture_environment.py`; include hardware, OS, Python, package versions, git commit.

## Reporting
- `RESULTS.md` includes all pre-registered outcomes, negative and inconclusive results, limitations, deviations, and the result label.
- No result is described as independently reproduced unless a named-with-consent or anonymous-by-choice reviewer outside the work has actually reproduced it, with their report linked.
