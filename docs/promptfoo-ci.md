---
title: "promptfoo in CI: fail the build only on a statistically significant drop"
description: "A GitHub Actions workflow that runs promptfoo on each pull request and compares it with your baseline test by test, using a paired 95% interval."
---

# promptfoo in CI: is the drop statistically significant?

By default, `promptfoo eval` ends with an error as soon as one test fails, and a [pass rate threshold](https://www.promptfoo.dev/docs/usage/command-line/) looks at one run only. Neither answers the question in a pull request: *is this version worse than the one we have?*

This page adds that check. It keeps your baseline in the repository, runs the same tests on the pull request, and fails when the pass rate or the score drops **and** the paired 95% interval of that drop excludes 0. A separate step stops the job when a test could not run at all, for example because the provider timed out.

To compare two runs by hand, or to read about files with several prompts, see [Compare two promptfoo runs](howto-promptfoo.md).

## 1. Save a baseline

Run this on your main branch:

```bash
npx promptfoo@0.128.0 eval -o results.json --no-cache
pip install "osel==0.1.0a8"
osel import promptfoo results.json -o evals/baseline.json
```

Commit `evals/baseline.json`. Look at it first: do not commit test inputs or outputs that are private.

## 2. Add the workflow

Save this as `.github/workflows/promptfoo-check.yml`:

```yaml
name: promptfoo regression check

on:
  pull_request:

permissions:
  contents: read

jobs:
  check:
    # Pull requests from forks get no secrets, so the tests cannot run there.
    if: github.event.pull_request.head.repo.full_name == github.repository
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with:
          node-version: "22"
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - name: Run the tests
        env:
          OPENAI_API_KEY: ${{ secrets.OPENAI_API_KEY }} # the key of your provider
        run: |
          # promptfoo ends with 100 when a test fails. That is a result, not a crash.
          npx promptfoo@0.128.0 eval -o results.json --no-cache || [ $? -eq 100 ]
      - name: Stop if a test could not run
        run: |
          python -c "import json, sys; n = json.load(open('results.json', encoding='utf-8'))['results']['stats']['errors']; sys.exit(f'{n} tests could not run' if n else 0)"
      - name: Compare with the baseline
        run: |
          python -m pip install "osel==0.1.0a8"
          osel import promptfoo results.json -o current.json
          osel check --baseline evals/baseline.json --current current.json --require-ci --paired-method auto
```

Keep the versions fixed. A new version of either tool should not change the result of an unrelated pull request.

## What you see

An example with 20 tests, where 10 more tests fail than before. promptfoo reports a `pass` and a `score` for each test and osel checks both; the `score` lines and the warnings are left out here:

```text
  metric            baseline   current     delta      n             paired 95% CI  result
  pass                0.9000    0.4000   -0.5000     20        [-0.6881, -0.2221]  DEGRADED
  pass: effect size d_z = -0.975
  pass: exact paired interval (Newcombe score); flips 10 worse, 0 better; McNemar exact p = 0.001953

CHECK FAILED: 2 regression(s)
  - pass: mean degraded by 0.5 (allowed 0)
```

And one where 2 more tests fail. The pass rate is 10 points lower, but 2 of 20 tests can change by luck, so the check passes:

```text
  metric            baseline   current     delta      n             paired 95% CI  result
  pass                0.9000    0.8000   -0.1000     20         [-0.2939, 0.0807]  DEGRADED (CI includes 0)
  pass: effect size d_z = -0.325
  pass: exact paired interval (Newcombe score); flips 2 worse, 0 better; McNemar exact p = 0.5

CHECK PASSED: no metric degraded beyond its tolerance.
```

## Before you rely on it

- **A pass does not prove that nothing got worse.** With 20 tests, only large drops are visible. To estimate how large, run `osel power --from-runs evals/baseline.json current.json --metric pass`; see [power](power.md).
- **Changed tests need a new baseline.** If you add, remove or edit tests, osel stops with "dataset changed" (exit code 2) instead of comparing different tests. Run step 1 again in the same pull request.
- **Models vary between runs.** One run per version does not measure that. If a result is close, repeat both sides and use `osel compare-repeated`.
- **Pull requests from forks do not get your secrets**, so this workflow skips them. Run the check yourself before you merge one. Do not switch to `pull_request_target` to get around this: it would give a stranger's code access to your key.
- **A provider error is not a wrong answer**, but osel reads it as a failed test (score 0). That is why the workflow stops first. Do the same when you save a baseline.
- **Some tests must never fail**, for example safety tests. Keep those in a separate promptfoo config and let promptfoo's own exit code fail the build.

A complete example repository: [osel-promptfoo-demo](https://github.com/orridian/osel-promptfoo-demo).
