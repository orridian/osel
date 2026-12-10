# Run-record gap analysis and proposal (Task 1.4)

Audited from a real record (`examples/quickstart`, schema `RUN_SCHEMA_VERSION` in `src/osel/record.py`).

| Item | Recorded? | Where |
|---|---|---|
| Dataset identity (content hash) and schema version | Yes | `dataset.identity`, `dataset.schema_version` |
| Input data reference | Path only | `dataset.path`, `config.predictions` |
| Model identifier | Only through the free-form `name` and config | `config` |
| Prompt / config identity | Full config (secrets redacted), no hash | `config` |
| Metric names and versions | Yes | `metrics.*.version` |
| Seeds | Yes | `statistics.seed`, `config.seed` |
| Python version, implementation, platform | Yes | `environment` |
| Dependency versions | **No → added in this branch** | `environment.dependencies` |
| Execution settings (confidence, bootstrap samples) | Yes | `statistics` |
| Timestamp | Yes (UTC) | `created_at` |
| Git commit / dirty flag | Yes, when run inside a repo | `environment.git` |
| Predictions file identity | Per-example predictions stored (default); no file hash | `examples[].prediction` |
| System code identity (`system:` function) | Name only; not its source hash | `config.system` |

## Implemented (additive, no schema bump)
`environment.dependencies = {"PyYAML": "<version>"}`. Old records still load, because `environment` is a free-form object and `from_dict` does not validate its keys. Test: `test_environment_records_dependency_versions`.

## Proposed for a future schema version (needs a decision)
1. `inputs.predictions_identity` (sha256 of the predictions file) and `inputs.config_identity` (hash of the redacted canonical config).
2. Optional `model` field (a free string set by the user, e.g. `model: gpt-x-2026-10`), so comparisons can show model names.
3. Hash of the `system:` module source, if it is a single file.

Migration: bump `RUN_SCHEMA_VERSION`, make `from_dict` accept both versions and fill missing fields with `null`, and have `compare_runs` ignore the new fields for compatibility. Add a test that loads a v1 record fixture.

## What a record is *not*
These are metadata, not a guarantee of deterministic execution. A model API can return different outputs for the same prompt, and osel cannot detect that. Re-running predictions is outside osel's control. Same dataset + same predictions + same config + same osel version gives identical statistics (tested in `examples/demos/01-reproducibility`).
