# Reference demo C: a regression gate in GitHub Actions

**Problem.** You want every pull request to fail when it makes your evaluation measurably worse,
and you want to know exactly what each failure means.

This folder is self-contained. Copy `evals/` into your repository and
`example-workflow.yml` to `.github/workflows/eval.yml`. (Inside the OSEL repository the workflow
is only an example file and never runs.)

**The data is synthetic** (written by `generate.py`, seeded, standard library only). It shows how
the gate behaves. It says nothing about any real model.

```text
ci-regression/
├── example-workflow.yml          the GitHub Actions workflow (example; copy into .github/workflows/)
├── generate.py                   regenerates everything under evals/
└── evals/
    ├── config.yaml               the evaluation (exact_match on 200 examples)
    ├── data.jsonl                the examples
    ├── predictions.jsonl         the system's outputs on main: 170/200 right
    └── scenarios/                files that simulate three pull requests
        ├── predictions_ok.jsonl      fixes 2, breaks 3  -> 169/200
        ├── predictions_bad.jsonl     fixes 2, breaks 14 -> 158/200
        └── data_changed.jsonl        one reference label edited
```

The gate is: `osel check --max-drop exact_match=0.02 --max-new-errors 0`.
That is, fail if accuracy drops by more than 2 points or if any extra example fails to score.

## Run it locally

Work on a copy so the committed files stay unchanged:

```bash
pip install -e .                                  # from the OSEL repository root
cp -r examples/reference/ci-regression/evals /tmp/evals && cd /tmp/evals

# 1. On main: create the baseline once, deliberately, and commit it.
osel eval run config.yaml --output baseline.json

# 2. A harmless PR
cp scenarios/predictions_ok.jsonl predictions.jsonl
osel eval run config.yaml --output current.json
osel check --baseline baseline.json --current current.json --max-drop exact_match=0.02 ; echo "exit $?"

# 3. A regressing PR
cp scenarios/predictions_bad.jsonl predictions.jsonl
osel eval run config.yaml --output current.json
osel check --baseline baseline.json --current current.json --max-drop exact_match=0.02 ; echo "exit $?"

# 4. A PR that edits the dataset
cp scenarios/data_changed.jsonl data.jsonl
osel eval run config.yaml --output current.json
osel check --baseline baseline.json --current current.json --max-drop exact_match=0.02 ; echo "exit $?"

# 5. No baseline yet
osel check --baseline missing.json --current current.json ; echo "exit $?"
osel check --baseline missing.json --current current.json --missing-baseline warn ; echo "exit $?"
```

## Expected output

Baseline (`Saved run` lines omitted):

```text
  metric                mean                95% CI      n  errors  better
  exact_match         0.8500        [0.794, 0.893]    200       0  higher
  95% CI: Wilson score interval for 0/1 metrics, bootstrap for others
```

**2. Harmless PR: exit 0**

```text
  metric            baseline   current     delta      n             paired 95% CI  result
  exact_match         0.8500    0.8450   -0.0050    200         [-0.0250, 0.0150]  DEGRADED (CI includes 0)
  exact_match: effect size d_z = -0.032

CHECK PASSED: no metric degraded beyond its tolerance.
exit 0
```

**3. Regressing PR: exit 1**

```text
  metric            baseline   current     delta      n             paired 95% CI  result
  exact_match         0.8500    0.7900   -0.0600    200        [-0.1050, -0.0250]  DEGRADED
  exact_match: effect size d_z = -0.217

CHECK FAILED: 1 regression(s)
  - exact_match: mean degraded by 0.06 (allowed 0.02)
exit 1
```

**4. Dataset edited: exit 2**

```text
error: runs are not comparable
  - dataset changed: baseline sha256:275d932663ca46d014d35add6fb71d56462c44c59a8463cf04ed471650b7f2f0 vs current sha256:e39e6396f1fdaf3740834c701254f6d60d8806cae1851ba0fb7ec8e53b070358
exit 2
```

**5. Missing baseline: exit 2, or exit 0 with a warning**

```text
error: baseline not found: missing.json. Create one with `osel eval run CONFIG --output baseline.json`, or pass --missing-baseline warn.
exit 2
WARNING: baseline not found (no run file or stored run matches 'missing.json' (store: .osel\runs)); check skipped.
exit 0
```

(Captured on Windows; on Linux and macOS the store path reads `.osel/runs`.)

## Exit codes

From `src/osel/errors.py` and [docs/cli.md](../../../docs/cli.md#exit-codes):

| Code | Meaning | What to do in CI |
|---|---|---|
| 0 | Check passed (or skipped by `--missing-baseline warn`) | pass |
| 1 | Regression: a rule in `osel check` fired | fail the PR, or only warn |
| 2 | Invalid input: missing/bad file, bad arguments, or incompatible runs (dataset or metric version changed) | fail; fix the setup, or refresh the baseline in the same PR on purpose |
| 3 | Internal error in osel (a bug). Not reproducible on purpose here | fail; rerun with `OSEL_DEBUG=1`, remove secrets, report it |

Treat 1 and 2 differently: exit 1 is about your system, exit 2 is about your setup. The example
workflow prints a different annotation for each and writes the check output to the job summary.

## The workflow

`example-workflow.yml` calls the CLI directly, so every exit code is visible. If you prefer the
composite action (`mode: warn`, job summary built in), see
[integrations/github-action](../../../integrations/github-action/README.md) and
[examples/demo-repo](../../demo-repo/README.md).

Design choices worth keeping:

- `on: pull_request`, never `pull_request_target`, and `permissions: contents: read`. A PR can
  change the config, and configs can execute code. See
  [docs/ci-integration.md](../../../docs/ci-integration.md#pull-requests-from-forks).
- The baseline is a committed run file, refreshed only in a PR that says why.
- `--max-new-errors 0`: means are computed over scored examples only, so a system that starts
  crashing on hard examples could otherwise *raise* the mean.

## Limitations

- This gate uses a plain 2-point tolerance. With 200 examples, the noise in a difference of a few
  points is comparable to the tolerance; a harmless PR can occasionally fail. Add
  `--require-ci` to fail only when the paired interval excludes zero, with the trade-off shown in
  [Demo A](../prompt-regression/README.md).
- The CI run and the baseline must score identical data. In a real project the step that produces
  `predictions.jsonl` (or a `system:` function) must be deterministic, or you are gating on noise.
