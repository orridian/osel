# Reproducibility

What osel guarantees, what it records, and what remains your job. Background:
[docs/concepts.md](../../docs/concepts.md), [docs/statistics.md](../../docs/statistics.md).

## What osel makes reproducible

- **Same inputs + same seed → same numbers.** Bootstrap intervals are seeded (`seed:` in the config, default 0).
  In the workshop starter, re-running `osel eval run config_v1.yaml` gives a new run ID but the identical mean
  0.85 and saved bootstrap interval [0.7250, 0.9500] (the text summary shows the Wilson interval
  [0.709, 0.929]); `tests/test_workshop.py` checks this.
- **Changed data is detected.** Each dataset gets a content identity (SHA-256 over examples sorted by id).
  Editing one label changes it; reordering lines doesn't. `osel compare` and `osel check` refuse to compare runs
  on different datasets or metric versions (exit 2) instead of reporting a misleading delta.
- **Context is recorded.** Every run stores config, metric versions, osel and Python versions, platform, and the git
  commit + dirty flag of the config's folder.

## What osel does not control

| Source of irreproducibility | What to do |
|---|---|
| Nondeterministic systems (sampling, temperature, GPU nondeterminism, external APIs that change) | Save predictions to a file and evaluate the file; or run several times and report the spread. A single run doesn't capture this |
| Model / prompt / dependency versions inside your system | Record them yourself (in config `description`, or pin them in your repo; osel records the git commit) |
| Uncommitted changes | osel records `dirty: true`. Treat dirty runs as non-reproducible; CI should run on clean checkouts |
| Dataset files outside git | osel records the identity, not the data. Store datasets somewhere versioned |
| osel version changes | Pin it ([installation.md](installation.md)). A metric version bump makes runs incomparable by design |

## Minimum reproducibility standard (suggested for internal use)

A result is cited internally only if: the run record is stored; the dataset identity matches a versioned
dataset; `environment.git.dirty` is `false`; the osel version is pinned; and for comparisons, the paired interval
and `n` are reported alongside the delta.
