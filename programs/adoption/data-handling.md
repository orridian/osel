# Data handling

What osel reads, what it writes, and where. Verified against a run record produced on 2026-12-09
(see [docs/run-record.md](../../docs/run-record.md) for the full schema).

## Reads

- The dataset file (JSON/JSONL) named in the config. The whole file is loaded into memory.
- The predictions file, **or** it calls your system function on each example's `input`.
- Any Python modules the config names.

## Writes

| What | Where | Contains |
|---|---|---|
| Run record | `.osel/runs/<run_id>.json` in the current directory (change with `--store`) | See below |
| Copy of the run record | The `--output` path, if given | Same |
| Reports | The `osel report --output` path, if given | Aggregates (and per-example results with `--full`) |

A run record contains: the config as written (secret-looking values redacted), the dataset **path**,
identity hash and example count, metric names and versions, environment (osel/Python version, platform string,
machine type, git commit and dirty flag), statistics settings, aggregate scores, warnings, and **per-example
records: id, scores, error type and message, and the prediction** (unless `record_predictions: false`).

It does **not** contain the dataset inputs or references, environment variables, tracebacks, user names or
hostnames. The platform string (e.g. `Windows-11-10.0.26300-SP0`) and any paths in the config *are* stored.

## Recommendations

- **Classify run records like the predictions they contain.** If predictions may contain personal or
  confidential data, set `record_predictions: false`, or don't commit run records and don't upload them as CI
  artifacts.
- Keep datasets containing personal data out of public repositories; the dataset identity hash is not a privacy
  mechanism (anyone with the data can recompute it).
- Add `.osel/` to `.gitignore` (osel's own repository does) and commit only the deliberate baseline file.
- Retention: delete `.osel/runs/` contents on your normal schedule. osel never deletes them.
- Don't paste real run records into public issues. Use a minimal invented example
  ([tester bug template](../testers/bug-report-template.md)).
