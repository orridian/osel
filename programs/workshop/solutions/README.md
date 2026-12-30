# Solutions and expected outputs

Every output below was produced by running the command in a fresh copy of [`../starter`](../starter) with
osel installed from this repository's source (`pip install .`, reports `osel 0.1.0a1`; Windows 11, Python venv). `tests/test_workshop.py` re-runs these commands and checks the numbers.

**What will differ on your machine:** run IDs (`20261210T...-62ea88bc`), the `created:` timestamp, and the path
separator in `Saved run ... -> .osel\runs\...` (`/` on macOS/Linux). Every number (means, intervals, identities,
exit codes) should be identical. If a number differs, see [troubleshooting](../troubleshooting.md).

## Exercise 1: validate the dataset

```bash
osel dataset validate reviews.jsonl
```
```text
VALID: reviews.jsonl: 40 examples, identity sha256:bb0ecd051f2839393feaa45f21bbc48405ac50959967a52dc5f3052eeaadaad3
```
Exit code 0.

```bash
osel dataset validate reviews_broken.jsonl
```
```text
INVALID: reviews_broken.jsonl: 3 problem(s)
  - row 7: invalid JSON: Expecting ',' delimiter (column 47)
  - row 3: duplicate id 'r01' (first seen at row 1)
  - row 5: unknown field(s) 'refrence'; allowed: id, input, metadata, reference
```
Exit code 2 (invalid input).

**Answers.**
1. Three problems, all reported in one pass with row numbers: a JSON syntax error, a duplicate id, and a misspelled
   field name. osel rejects unknown fields so that a typo like `refrence` can't silently become "no reference".
2. After changing one label in a copy of `reviews.jsonl` (we changed the first `"positive"` to `"neutral"`), the
   identity became `sha256:7d61554700f764014d9a4ac8faddd7de5877524a37b220171bbafc80e5ad2ae2`. Any change to the
   content changes the identity. Reordering lines does not, because examples are sorted by id before hashing
   ([identity rules](../../../docs/dataset-schema.md#identity-rules)).

## Exercise 2: run the baseline

```bash
osel eval run config_v1.yaml --output baseline.json
```
```text
Run 20261210T005701Z-62ea88bc  (sentiment-v1)
  created:  2026-12-10T00:57:01.157975Z   osel 0.1.0a1
  dataset:  reviews.jsonl  [40 examples, sha256:bb0ecd051f2839393feaa45f21bbc48405ac50959967a52dc5f3052eeaadaad3]

  metric                mean                95% CI      n  errors  better
  exact_match         0.8500        [0.709, 0.929]     40       0  higher
  95% CI: Wilson score interval for 0/1 metrics, bootstrap for others

Saved run 20261210T005701Z-62ea88bc -> .osel\runs\20261210T005701Z-62ea88bc.json
Also written to baseline.json
```

**Answers.**
1. 34 of 40 correct, so the mean is 0.85. The 95% interval [0.709, 0.929] is wide: with 40 examples we only know
   accuracy is "somewhere around 71–93%".
2. The record (`baseline.json`) stores the dataset identity, the config, metric versions, the osel and Python
   versions, platform, git commit (or `null` outside a repo), the bootstrap seed, and every per-example score.
   See [run record](../../../docs/run-record.md).
3. Re-running gives a new run ID and timestamp but the same mean and the same interval. The interval shown is
   a Wilson interval, which uses no random numbers. The bootstrap interval saved in `baseline.json` is also the
   same, because its seed is fixed (`seed: 0`).

## Exercise 3: compare runs

```bash
osel eval run config_v2.yaml --output candidate_v2.json
osel compare baseline.json candidate_v2.json
```
```text
Compare baseline 20261210T005701Z-62ea88bc  ->  current 20261210T005705Z-f636a47d

  metric            baseline   current     delta      n             paired 95% CI  result
  exact_match         0.8500    0.7000   -0.1500     40        [-0.3000, -0.0250]  DEGRADED
```

```bash
python ../solutions/changed_examples.py baseline.json candidate_v2.json
```
```text
fixed  (1): r40
broken (7): r06 r09 r12 r15 r21 r27 r39
```

**Answers.**
1. v2 is 0.15 worse. The paired interval [-0.30, -0.025] excludes 0, so this drop is unlikely to be noise
   at the 95% level.
2. All 7 broken examples are `neutral` reviews. An average alone would not tell you that v2 has a
   *specific* failure mode. Per-example records do.

## Exercise 4: statistical uncertainty

```bash
osel eval run config_v3.yaml --output candidate_v3.json
osel compare baseline.json candidate_v3.json
```
```text
Compare baseline 20261210T005741Z-50757fee  ->  current 20261210T005742Z-3d14f0c7

  metric            baseline   current     delta      n             paired 95% CI  result
  exact_match         0.8500    0.8750   +0.0250     40         [-0.0500, 0.1006]  IMPROVED (CI includes 0)
```
```text
fixed  (2): r25 r40
broken (1): r02
```

**Answers.**
1. v3 is +0.025 (one more correct answer out of 40), but the interval includes 0. We can't tell this apart
   from noise. "IMPROVED" only describes the direction of the mean.
2. v3 fixed two examples and broke one. A net +1 could easily flip on a different sample of 40 reviews.
3. To detect a change this small you need many more examples. See [statistics](../../../docs/statistics.md).

## Exercise 5: CI regression check

```bash
osel check --baseline baseline.json --current candidate_v2.json
```
```text
Compare baseline 20261210T005701Z-62ea88bc  ->  current 20261210T005705Z-f636a47d

  metric            baseline   current     delta      n             paired 95% CI  result
  exact_match         0.8500    0.7000   -0.1500     40        [-0.3000, -0.0250]  DEGRADED

CHECK FAILED: 1 regression(s)
  - exact_match: mean degraded by 0.15 (allowed 0)
```
Exit code 1.

```bash
osel check --baseline baseline.json --current candidate_v3.json
```
```text
Compare baseline 20261210T005741Z-50757fee  ->  current 20261210T005742Z-3d14f0c7

  metric            baseline   current     delta      n             paired 95% CI  result
  exact_match         0.8500    0.8750   +0.0250     40         [-0.0500, 0.1006]  IMPROVED (CI includes 0)

CHECK PASSED: no metric degraded beyond its tolerance.
```
Exit code 0.

```bash
osel check --baseline baseline.json --current candidate_v2.json --max-drop exact_match=0.2
```
Ends with `CHECK PASSED: no metric degraded beyond its tolerance.`, exit code 0. **A tolerance that is too
loose hides a real regression.** Pick the threshold before you see the result.

```bash
osel check --baseline nobase.json --current candidate_v2.json --missing-baseline warn
```
```text
WARNING: baseline not found (no run file or stored run matches 'nobase.json' (store: .osel\runs)); check skipped.
```
Exit code 0. Useful only for the first PR that introduces evaluation. Without `--missing-baseline warn`, a missing
file exits 2.

**Changed dataset (stretch).** After editing a label in `reviews.jsonl` and re-running v2:

```text
error: runs are not comparable
  - dataset changed: baseline sha256:bb0ecd051f2839393feaa45f21bbc48405ac50959967a52dc5f3052eeaadaad3 vs current sha256:7d61554700f764014d9a4ac8faddd7de5877524a37b220171bbafc80e5ad2ae2
```
Exit code 2. osel refuses to compare runs on different data instead of reporting a misleading delta.

A GitHub Actions version of this gate is in [`osel-eval.yml`](osel-eval.yml).
