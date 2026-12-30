# Reference demo A: did the new prompt regress?

**Problem.** You changed a prompt. On the same tickets the accuracy average went from 80.0% to
73.3%. Is that a real regression, or noise? And how should a merge gate decide?

**The data is synthetic** (written by `generate.py`, seeded, standard library only). It shows how
the method behaves. It says nothing about any real model or prompt.

| Folder | Tickets | Prompt v1 right | Prompt v2 fixes | Prompt v2 breaks | v2 right |
|---|---|---|---|---|---|
| `full/` | 150 | 120 (80.0%) | 5 | 15 | 110 (73.3%) |
| `pilot/` | 30 | 24 (80.0%) | 1 | 3 | 22 (73.3%) |

Both folders have **the same drop in the mean: −6.7 points**. Only the number of examples differs.

## Run it

```bash
pip install -e .                       # from the OSEL repository root
cd examples/reference/prompt-regression
python generate.py                     # optional: the data is already committed

cd full
osel eval run prompt_v1.yaml -o v1.json
osel eval run prompt_v2.yaml -o v2.json
osel compare v1.json v2.json
osel check --baseline v1.json --current v2.json --max-drop exact_match=0.02 ; echo "exit $?"
osel check --baseline v1.json --current v2.json --max-drop exact_match=0.02 --require-ci ; echo "exit $?"
# then the same five commands in ../pilot
```

## Expected output

`osel eval run` prints one summary per prompt (the `Saved run ...` lines are omitted here):

```text
  metric                mean                95% CI      n  errors  better
  exact_match         0.8000        [0.729, 0.856]    150       0  higher      <- full, prompt v1
  exact_match         0.7333        [0.657, 0.798]    150       0  higher      <- full, prompt v2
  95% CI: Wilson score interval for 0/1 metrics, bootstrap for others
```

**full/ (150 tickets):**

```text
  metric            baseline   current     delta      n             paired 95% CI  result
  exact_match         0.8000    0.7333   -0.0667    150        [-0.1267, -0.0133]  DEGRADED
  exact_match: effect size d_z = -0.185

CHECK FAILED: 1 regression(s)
  - exact_match: mean degraded by 0.0666667 (allowed 0.02)
exit 1                                   <- plain tolerance gate
CHECK FAILED: 1 regression(s)
  - exact_match: mean degraded by 0.0666667 (allowed 0.02)
exit 1                                   <- with --require-ci
```

**pilot/ (30 tickets):**

```text
  metric            baseline   current     delta      n             paired 95% CI  result
  exact_match         0.8000    0.7333   -0.0667     30         [-0.2000, 0.0667]  DEGRADED (CI includes 0)
  exact_match: effect size d_z = -0.183

CHECK FAILED: 1 regression(s)
  - exact_match: mean degraded by 0.0666667 (allowed 0.02)
exit 1                                   <- plain tolerance gate
CHECK PASSED: no metric degraded beyond its tolerance.
exit 0                                   <- with --require-ci
```

(`osel check` also prints the comparison table before its verdict; it is shown once per folder above.)

## How the regression decision is made

`osel check` fails (exit 1) when **any** rule fires (full list in
[docs/statistics.md](../../../docs/statistics.md#regression-checks)):

1. a metric is missing from the current run, or could score no examples;
2. more examples failed to produce a score than in the baseline (`--max-new-errors`, default 0);
3. the mean degraded by more than the allowed amount (`--tolerance`, or `--max-drop metric=X`).
   With `--require-ci`, rule 3 additionally needs the paired 95% interval to exclude zero.

So the two gates answer different questions:

- **Plain tolerance** ("did the average drop more than 2 points?") fails both folders. It is
  strict, and on a small set it will also fail on noise.
- **Tolerance plus `--require-ci`** ("did it drop more than 2 points *and* is the drop
  distinguishable from noise on these examples?") fails `full/` and passes `pilot/`.

## Uncertainty and sample-size limits

- On 150 tickets the net change is 10 tickets (15 broken − 5 fixed). The paired interval,
  −12.7 to −1.3 points, excludes zero.
- On 30 tickets the net change is 2 tickets. The interval, −20 to +6.7 points, includes zero: this
  data **cannot tell** a regression from noise. That is not evidence that v2 is fine.
  `--require-ci` passing the pilot is a statement about evidence, not about quality.
- The separate per-run intervals overlap even on `full/` (0.729–0.856 vs 0.657–0.798). The
  paired interval is narrower because both prompts were scored on the same tickets; see
  [docs/tutorial-paired-ci.md](../../../docs/tutorial-paired-ci.md).
- osel warns below 30 scored examples. 30 is a floor for the warning, not a recommendation.
- The intervals assume the tickets are independent and representative. A single run per prompt
  says nothing about sampling randomness (temperature) inside the model; run each prompt several
  times if that matters.

**Choosing a gate.** If a missed regression is expensive, use the plain tolerance and accept some
false alarms, or grow the dataset. If false alarms are expensive, add `--require-ci`, and know that
a small dataset will then let real regressions through.

Related: [Demo 3 (uncertainty)](../../demos/03-uncertainty/README.md) shows the same effect for an
improvement; [docs/ci-integration.md](../../../docs/ci-integration.md) covers running the gate in CI.
