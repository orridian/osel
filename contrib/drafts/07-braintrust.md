# Add an importer for Braintrust experiment export

**Labels:** `importer`, `help wanted`, difficulty: **Medium**
**Status:** draft, not posted. Check there is no open issue or in-flight PR for Braintrust experiment export before posting.

## Why

Braintrust experiment export (braintrustdata/braintrust-sdk; widely used hosted platform; SDK on GitHub) reports aggregate scores. Users comparing two runs (a new prompt, model or retriever) can't tell whether a few-point change is real or noise. With an importer, `osel compare` gives a paired interval and an exact test example by example, as it already does for lm-evaluation-harness and promptfoo.

## The local file to import

Experiments (from `Eval(...)` / `braintrust eval`) can be exported from the UI as JSON/CSV, or read with the SDK (`init_experiment(..., open=True)` / `fetch`), one record per row with `input`, `output`, `expected`, `scores` (dict, values 0..1 or null) and `metadata`; rows linked to a dataset carry the dataset record ID. Docs: https://www.braintrust.dev/docs/guides/evals

## Pairing key

The dataset record ID (`origin`/dataset row id) when present, else a hash of `input` + `expected`. Not the span or row ID (new per experiment).

## Notes and edge cases

Import every key of `scores`; `null` means the scorer did not run: refuse with the row and scorer named. Only root spans are rows (skip child spans/LLM calls). `trialCount > 1` must be refused.

## Acceptance criteria

- [ ] `python scripts/new_importer.py braintrust` used as the starting point; `osel import braintrust FILE` and `osel.import_braintrust(...)` work.
- [ ] Fixtures in `tests/fixtures/braintrust/` were written by a real Braintrust experiment export run (version and command in its README.md).
- [ ] Pairing key as described above; a test shows that inserting or reordering a test case does not silently mis-pair.
- [ ] The mean of each imported metric equals Braintrust experiment export's own summary for the fixture.
- [ ] Repeats / duplicates refused as described above.
- [ ] Case enabled in `tests/test_importer_conformance.py` and passing.
- [ ] `docs/howto-braintrust.md` in the nav; CHANGELOG line.
- [ ] Every item of the reviewer checklist in [Contributing an importer](../../docs/contributing-an-importer.md) addressed.

**Test command:** `pytest tests/test_import_braintrust.py tests/test_importer_conformance.py && ruff check . && mypy src`

**Start here:** [Contributing an importer](../../docs/contributing-an-importer.md); look at `src/osel/importers/promptfoo.py` as a worked example.
