# Example organizational workflow

A *hypothetical* team, "a team that ships a support-ticket classifier", showing where osel fits. It's an
illustration, not a description of any real organization.

## Layout

```text
repo/
  src/classifier/...
  evals/
    tickets.jsonl          # versioned evaluation set (≥ 30 examples; more is better)
    config.yaml            # predictions: or system: + metrics, seed
    baseline.json          # committed run record of the current production model
  .github/workflows/eval.yml
```

Step-by-step setup for an existing repo: [docs/howto-existing-project.md](../../docs/howto-existing-project.md).

## Roles

| Role | Responsibility |
|---|---|
| Eval owner (one named person + a backup) | Owns `evals/`, thresholds and baseline refreshes |
| PR author | Runs `osel eval run` + `osel compare` locally before opening a PR that touches the model |
| Reviewer | Reads the compare table in the CI summary; questions any threshold or baseline change |
| Security reviewer | One-time review of [security-privacy.md](security-privacy.md) and the CI job's permissions |

## Lifecycle

1. **Change.** The author changes the model or prompt on a branch.
2. **Local check.** `osel dataset validate evals/tickets.jsonl`, `osel eval run evals/config.yaml --output current.json`,
   `osel compare evals/baseline.json current.json`.
3. **PR.** CI runs the same evaluation and `osel check --baseline evals/baseline.json --current current.json --max-drop <metric>=<agreed>`.
   Exit 1 blocks the merge; exit 2 means the setup changed and needs a deliberate baseline refresh.
4. **Decision.** If the paired interval includes 0, the PR description says so; "improved" is not claimed.
5. **Baseline refresh.** After a release, the eval owner opens a PR that replaces `baseline.json`, with the
   reason and the compare output in the description.
6. **Dataset change.** New examples → new dataset identity → regenerate the baseline in the same PR.
7. **Quarterly.** Review thresholds, dataset coverage and the osel version pin.

The commands in steps 2–3 are the same ones exercised in the
[workshop solutions](../workshop/solutions/README.md), where their real output is shown.
