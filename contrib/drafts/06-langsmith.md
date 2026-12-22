# Add an importer for LangSmith experiment export

**Labels:** `importer`, `help wanted`, difficulty: **Medium**
**Status:** draft, not posted. Check there is no open issue or in-flight PR for LangSmith experiment export before posting.

## Why

LangSmith experiment export (langchain-ai/langsmith-sdk; widely used hosted platform; SDK on GitHub) reports aggregate scores. Users comparing two runs (a new prompt, model or retriever) can't tell whether a few-point change is real or noise. With an importer, `osel compare` gives a paired interval and an exact test example by example, as it already does for lm-evaluation-harness and promptfoo.

## The local file to import

An experiment (from `langsmith.evaluate`) can be downloaded from the UI as CSV, or fetched with `client.list_runs(project_name=<experiment>)` plus feedback, or via `ExperimentResults.to_pandas()`, which gives one row per example with `example_id`, `inputs.*`, `outputs.*`, `reference.*` and `feedback.<key>` columns. Docs: https://docs.smith.langchain.com/

## Pairing key

LangSmith's `example_id` (stable dataset example UUID), which is exactly the right key: two experiments over the same dataset version share it.

## Notes and edge cases

Accept the `to_pandas()` export (CSV/JSON); import `feedback.*` numeric columns. Refuse `num_repetitions > 1` (several rows per `example_id`). Record the dataset version if present in the export.

## Acceptance criteria

- [ ] `python scripts/new_importer.py langsmith` used as the starting point; `osel import langsmith FILE` and `osel.import_langsmith(...)` work.
- [ ] Fixtures in `tests/fixtures/langsmith/` were written by a real LangSmith experiment export run (version and command in its README.md).
- [ ] Pairing key as described above; a test shows that inserting or reordering a test case does not silently mis-pair.
- [ ] The mean of each imported metric equals LangSmith experiment export's own summary for the fixture.
- [ ] Repeats / duplicates refused as described above.
- [ ] Case enabled in `tests/test_importer_conformance.py` and passing.
- [ ] `docs/howto-langsmith.md` in the nav; CHANGELOG line.
- [ ] Every item of the reviewer checklist in [Contributing an importer](../../docs/contributing-an-importer.md) addressed.

**Test command:** `pytest tests/test_import_langsmith.py tests/test_importer_conformance.py && ruff check . && mypy src`

**Start here:** [Contributing an importer](../../docs/contributing-an-importer.md); look at `src/osel/importers/promptfoo.py` as a worked example.
