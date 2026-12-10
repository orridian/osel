# In-memory SDK: acceptance criteria (Task 1.3)

## What exists (verified)
`load_dataset`, `config_from_mapping(raw, base_dir)`, `run_evaluation`, `save_run`/`load_run`, `compare_runs`, `osel.compare.find_regressions` and the `osel.report.render_*` functions. Every evaluation still needs a **dataset file** and either a **predictions file** or a `"module:function"` **string**. You cannot evaluate a Python list with a Python callable.

## Smallest stable public API proposed for 0.1.0a2

```python
osel.evaluate(
    examples,                 # Dataset | iterable of {"id","input","reference",...} dicts
    *, predict=None,          # callable(Example) -> output   (exactly one of predict / predictions)
    predictions=None,         # mapping id -> output
    metrics,                  # list of metric names (same names as YAML configs)
    name="run", seed=0, confidence=0.95, bootstrap_samples=1000,
) -> RunRecord
```

Also export `find_regressions` and `config_from_mapping` from `osel` (#27).

Design rules:
- It must produce a `RunRecord` **identical in schema** to a CLI run. Dataset identity is computed with the same `compute_identity`, so an in-memory run and a file run of the same examples are comparable.
- No new classes or "Evaluator" object; one function.
- `dataset.path` is recorded as `"<memory>"`; `config.system` as the callable's `module:qualname`, for the record only.
- No compatibility promise beyond the alpha.

## Acceptance tests
`tests/test_sdk_acceptance.py`. Six tests pin current behavior (dataset identity, config without a file, result access + round trip, compare semantics matching the CLI, refusal of incompatible runs, error details). Two `xfail(strict=True)` tests define the proposed `osel.evaluate` and the top-level exports. Strict means they *fail CI* once implemented, until someone removes the marker.

Result on 2026-12-09: `6 passed, 2 xfailed`.

## Still to test when implemented
CLI/SDK parity (the same examples through both paths give the same aggregates and identity); exceptions in `predict` are recorded per example as in the CLI; non-JSON outputs follow the `repr` rule.
