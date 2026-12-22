# Add an importer for HELM (Stanford CRFM)

**Labels:** `importer`, `help wanted`, difficulty: **Medium**
**Status:** draft, not posted. Check there is no open issue or in-flight PR for HELM (Stanford CRFM) before posting.

## Why

HELM (Stanford CRFM) (stanford-crfm/helm; 2,995 GitHub stars (checked 2026-12-22)) reports aggregate scores. Users comparing two runs (a new prompt, model or retriever) can't tell whether a few-point change is real or noise. With an importer, `osel compare` gives a paired interval and an exact test example by example, as it already does for lm-evaluation-harness and promptfoo.

## The local file to import

`helm-run` writes `benchmark_output/runs/<suite>/<run_spec>/` containing `per_instance_stats.json` (one entry per instance and train-trial with a list of `stats`), `scenario_state.json` and `stats.json`. Docs: https://crfm-helm.readthedocs.io/en/latest/tutorial/ ; writer: `src/helm/benchmark/runner.py`.

## Pairing key

HELM's `instance_id` (plus `perturbation` name when present, since perturbed copies share the ID). `train_trial_index` > 0 means several trials: refuse unless the user picks one.

## Notes and edge cases

Input is a run directory (or its `per_instance_stats.json`). Import per-instance stats with `split == test` such as `exact_match`, `quasi_exact_match`; refuse stats that are only aggregate. Means must match `stats.json`. Many public HELM runs are downloadable, which makes real fixtures easy.

## Acceptance criteria

- [ ] `python scripts/new_importer.py helm` used as the starting point; `osel import helm FILE` and `osel.import_helm(...)` work.
- [ ] Fixtures in `tests/fixtures/helm/` were written by a real HELM (Stanford CRFM) run (version and command in its README.md).
- [ ] Pairing key as described above; a test shows that inserting or reordering a test case does not silently mis-pair.
- [ ] The mean of each imported metric equals HELM (Stanford CRFM)'s own summary for the fixture.
- [ ] Repeats / duplicates refused as described above.
- [ ] Case enabled in `tests/test_importer_conformance.py` and passing.
- [ ] `docs/howto-helm.md` in the nav; CHANGELOG line.
- [ ] Every item of the reviewer checklist in [Contributing an importer](../../docs/contributing-an-importer.md) addressed.

**Test command:** `pytest tests/test_import_helm.py tests/test_importer_conformance.py && ruff check . && mypy src`

**Start here:** [Contributing an importer](../../docs/contributing-an-importer.md); look at `src/osel/importers/promptfoo.py` as a worked example.
