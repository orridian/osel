# CI integration for organizations

Mechanics (the GitHub Action, any-CI commands, exit codes, baselines): [docs/ci-integration.md](../../docs/ci-integration.md)
and [integrations/github-action/README.md](../../integrations/github-action/README.md). A worked example with a
tested `osel check` sequence: [workshop solutions, Exercise 5](../workshop/solutions/README.md#exercise-5-ci-regression-check).

## Organizational decisions to make up front

| Decision | Recommendation |
|---|---|
| Who owns the baseline file | A named team; baseline refreshes go through normal code review with a reason in the PR |
| Threshold per metric | Set `--max-drop` per metric **before** the first gated PR, and record why. Don't adjust it to make a failing PR pass |
| Primary metric | One per evaluation. More metrics raise the false-alarm rate (osel warns when you compare several) |
| Fail vs warn | Start with `mode: warn` for 2–4 weeks, then switch to `fail` once thresholds are trusted |
| Noise-aware gating | Consider `--require-ci` so a PR fails only when the paired interval also excludes 0. Needs ≥ 30 examples to mean much |
| Failed examples | Keep `--max-new-errors 0` (default) so a system that starts crashing on examples can't pass on a smaller denominator |
| Runner | A runner with no production credentials. osel executes the config and any Python it names |

## Exit codes

| Code | Meaning | Handling |
|---|---|---|
| 0 | OK | pass |
| 1 | Regression beyond tolerance | fail (or warn during rollout) |
| 2 | Invalid input: missing/bad file, dataset or metric version changed | fail; fix setup or regenerate baseline deliberately |
| 3 | Internal osel error | fail; report it ([support-escalation.md](support-escalation.md)) |

## Security in CI (required reading)

- Use `pull_request`, **never `pull_request_target`**, for evaluation jobs. A fork's PR can change the config or
  system code and osel will execute it.
- Give the job `permissions: contents: read` and **no secrets**. If your system needs an API key to produce
  predictions, generate predictions in a separate, trusted job and evaluate the saved predictions file.
- Pin osel to a commit SHA (and pin third-party actions to SHAs if your policy requires it).
