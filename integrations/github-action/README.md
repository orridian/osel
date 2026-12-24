# osel GitHub Action

Runs an evaluation on every pull request and compares it with a committed baseline run.

```yaml
# .github/workflows/eval.yml in YOUR repository
name: eval
on: [pull_request]
jobs:
  eval:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: "3.12" }
      - uses: orridian/osel/integrations/github-action@v0.1.0a7
        with:
          config: evals/config.yaml
          baseline: evals/baseline.json
          max-drop: "exact_match=0.01"
          mode: fail            # or: warn
          missing-baseline: warn
```

## Results on the pull request

Every run writes a table to the job summary: baseline, current, change, the 95% paired interval, and an exact McNemar p-value for metrics scored 0 or 1. This and `comment` arrive with the first release after 0.1.0a7.

To also keep one comment with this table on the pull request, turn it on and allow it:

```yaml
jobs:
  eval:
    permissions:
      contents: read
      pull-requests: write
    steps:
      # checkout and setup-python as above, then in the osel step:
        with:
          config: evals/config.yaml
          baseline: evals/baseline.json
          comment: true
```

The comment is updated on every push, not repeated. It is off by default because it needs that extra permission. GitHub does not give it to pull requests from forks, so those get the job summary only. A comment that cannot be posted never changes the result of the check.

Do not switch to `pull_request_target` to get comments on forks: the evaluation runs code from the pull request, which would then have write access to your repository.

## Behaviour

| Situation | Result |
|---|---|
| No metric degraded beyond its limit | ✅ job passes, summary posted |
| Regression, `mode: fail` | ❌ job fails (exit 1) |
| Regression, `mode: warn` | ⚠️ warning annotation, job passes |
| Baseline file missing | `missing-baseline: fail` → exit 2; `warn` → passes with a warning |
| Dataset or metric version changed | exit 2 (runs are incompatible). Regenerate and commit a new baseline on purpose. |

Create or refresh the baseline deliberately:

```bash
osel eval run evals/config.yaml --output evals/baseline.json
```

The integration test lives in `.github/workflows/action-integration.yml`. It uses this repository's `examples/quickstart` as the sample project.
