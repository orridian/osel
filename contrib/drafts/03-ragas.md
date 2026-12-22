# Add an importer for Ragas

**Labels:** `importer`, `help wanted`, difficulty: **Good first issue / Easy**
**Status:** draft, not posted. Check there is no open issue or in-flight PR for Ragas before posting.

## Why

Ragas (explodinggradients/ragas (now vibrantlabsai/ragas); 16,665 GitHub stars (checked 2026-12-22)) reports aggregate scores. Users comparing two runs (a new prompt, model or retriever) can't tell whether a few-point change is real or noise. With an importer, `osel compare` gives a paired interval and an exact test example by example, as it already does for lm-evaluation-harness and promptfoo.

## The local file to import

`evaluate(...)` returns an `EvaluationResult`; `result.to_pandas()` gives one row per sample with the input columns (`user_input`, `response`, `retrieved_contexts`, `reference`, ...) and one column per metric (`faithfulness`, `answer_relevancy`, ...). Users save it with `df.to_csv`/`to_json(orient='records')`. Docs: https://docs.ragas.io/en/stable/

## Pairing key

Row position + hash of (`user_input`, `reference`): Ragas has no sample ID. Retrieved contexts and the response are *not* part of the key (they change between the pipelines being compared).

## Notes and edge cases

Accept CSV and `records` JSON from `to_pandas()`. Ragas metrics can be NaN when an LLM judge fails: refuse with a message naming the row and metric (or offer `--drop-nan` that is recorded in the run config). Document the exact two-line export in the how-to.

## Acceptance criteria

- [ ] `python scripts/new_importer.py ragas` used as the starting point; `osel import ragas FILE` and `osel.import_ragas(...)` work.
- [ ] Fixtures in `tests/fixtures/ragas/` were written by a real Ragas run (version and command in its README.md).
- [ ] Pairing key as described above; a test shows that inserting or reordering a test case does not silently mis-pair.
- [ ] The mean of each imported metric equals Ragas's own summary for the fixture.
- [ ] Repeats / duplicates refused as described above.
- [ ] Case enabled in `tests/test_importer_conformance.py` and passing.
- [ ] `docs/howto-ragas.md` in the nav; CHANGELOG line.
- [ ] Every item of the reviewer checklist in [Contributing an importer](../../docs/contributing-an-importer.md) addressed.

**Test command:** `pytest tests/test_import_ragas.py tests/test_importer_conformance.py && ruff check . && mypy src`

**Start here:** [Contributing an importer](../../docs/contributing-an-importer.md); look at `src/osel/importers/promptfoo.py` as a worked example.
