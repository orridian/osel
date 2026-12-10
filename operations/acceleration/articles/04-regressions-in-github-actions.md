---
status: draft (not published)
title: "Fail the pull request when the eval regresses: a GitHub Actions gate"
series: OSEL tutorials, part 4 of 4
---

# Fail the pull request when the eval regresses: a GitHub Actions gate

Unit tests catch code that crashes. They don't catch a change that quietly makes your model's
answers worse. This article sets up a pull-request check that does, and explains each exit code
so a red build tells you *what kind* of problem you have.

> **About the data.** Everything here comes from OSEL's
> [ci-regression demo](https://github.com/orridian/osel/tree/main/examples/reference/ci-regression): 200 synthetic,
> labelled messages and prediction files that simulate three pull requests. It says nothing about
> any real model.

## The gate

```bash
osel check --baseline evals/baseline.json --current current.json \
  --max-drop exact_match=0.02 --max-new-errors 0
```

Fail if accuracy drops by more than 2 points, or if any extra example fails to produce a score.
The second rule matters: means only cover scored examples, so a system that starts crashing on
hard inputs could otherwise *raise* its average.

## Try it locally first

```bash
git clone https://github.com/orridian/osel.git && cd osel
pip install -e .
cp -r examples/reference/ci-regression/evals /tmp/evals && cd /tmp/evals
osel eval run config.yaml --output baseline.json        # on main: 0.8500, 200 examples
```

**A harmless PR** (fixes 2 examples, breaks 3):

```bash
cp scenarios/predictions_ok.jsonl predictions.jsonl
osel eval run config.yaml --output current.json
osel check --baseline baseline.json --current current.json --max-drop exact_match=0.02 ; echo "exit $?"
```

```text
  metric            baseline   current     delta      n             paired 95% CI  result
  exact_match         0.8500    0.8450   -0.0050    200         [-0.0250, 0.0150]  DEGRADED (CI includes 0)

CHECK PASSED: no metric degraded beyond its tolerance.
exit 0
```

**A regressing PR** (fixes 2, breaks 14):

```text
  metric            baseline   current     delta      n             paired 95% CI  result
  exact_match         0.8500    0.7900   -0.0600    200        [-0.1050, -0.0250]  DEGRADED

CHECK FAILED: 1 regression(s)
  - exact_match: mean degraded by 0.06 (allowed 0.02)
exit 1
```

**A PR that edits one label in the dataset:**

```text
error: runs are not comparable
  - dataset changed: baseline sha256:275d932663ca46d014d35add6fb71d56462c44c59a8463cf04ed471650b7f2f0 vs current sha256:e39e6396f1fdaf3740834c701254f6d60d8806cae1851ba0fb7ec8e53b070358
exit 2
```

The exact commands for every scenario, including a missing baseline, are in the
[demo README](https://github.com/orridian/osel/blob/main/examples/reference/ci-regression/README.md).

## Exit codes

| Code | Meaning | What to do |
|---|---|---|
| 0 | No regression beyond the limits (or baseline missing with `--missing-baseline warn`) | merge on its merits |
| 1 | Regression: a metric dropped too far, went missing, or more examples failed | look at the change |
| 2 | Invalid input: missing or bad file, bad arguments, incompatible runs | fix the setup, or refresh the baseline deliberately |
| 3 | Internal error in OSEL | rerun with `OSEL_DEBUG=1`, remove secrets, report the bug |

Exit 1 is about your system. Exit 2 is about your setup. Treat them differently.

## The workflow

The core of the demo's `example-workflow.yml` (copy it to `.github/workflows/eval.yml`):

```yaml
on: [pull_request]
permissions:
  contents: read
jobs:
  regression-gate:
    runs-on: ubuntu-latest
    steps:
      # checkout, setup-python and "pip install osel" steps omitted here
      - name: Evaluate this pull request
        run: osel eval run evals/config.yaml --output "$RUNNER_TEMP/current.json"
      - name: Regression gate
        run: |
          set +e
          osel check --baseline evals/baseline.json --current "$RUNNER_TEMP/current.json" \
            --max-drop exact_match=0.02 --max-new-errors 0 | tee "$RUNNER_TEMP/check.txt"
          code=${PIPESTATUS[0]}
          # ... writes check.txt to the job summary, prints one annotation per exit code ...
          exit "$code"
```

If you'd rather not write shell, the composite action does the same with `mode: fail | warn`;
see [CI integration](https://orridian.github.io/osel/docs/ci-integration/).

**Security.** Use `pull_request`, never `pull_request_target`, and give the job no secrets it
doesn't need. A PR can change the evaluation config, and configs can execute code.

## Assumptions and limitations

- **A fixed tolerance can fire on noise.** On 200 examples, the noise in a difference is a few
  points, comparable to a 2-point limit. Adding `--require-ci` fails only when the paired
  interval also excludes zero, at the cost of missing real regressions on small sets
  ([part 1](01-averages-not-enough.md) shows the trade-off).
- **The evaluation must be deterministic** in CI, or store predictions. Otherwise you gate on
  sampling noise.
- **The baseline is a committed file.** Refresh it only in a PR that explains why; a stale
  baseline makes every comparison less meaningful.
- **One gate per metric you care about.** Gating many metrics raises the false-alarm rate.

More: [CI integration](https://orridian.github.io/osel/docs/ci-integration/), [CLI reference: exit codes](https://orridian.github.io/osel/docs/cli/#exit-codes),
[Comparing runs & statistics](https://orridian.github.io/osel/docs/statistics/#regression-checks).

## Feedback

Are you gating pull requests on evaluations today? What made it hard to trust the result? Tell us
in [GitHub Discussions](https://github.com/orridian/osel/discussions).
