# Add an importer for TruLens

**Labels:** `importer`, `help wanted`, difficulty: **Hard**
**Status:** draft, not posted. Check there is no open issue or in-flight PR for TruLens before posting.

## Why

TruLens (truera/trulens; 3,731 GitHub stars (checked 2026-12-22)) reports aggregate scores. Users comparing two runs (a new prompt, model or retriever) can't tell whether a few-point change is real or noise. With an importer, `osel compare` gives a paired interval and an exact test example by example, as it already does for lm-evaluation-harness and promptfoo.

## The local file to import

TruLens stores records and feedback results in a SQLAlchemy database (default `default.sqlite`). `TruSession().get_records_and_feedback(app_ids=[...])` returns a DataFrame with `record_id`, `input`, `output`, `app_id` and one column per feedback function. Repo: https://github.com/truera/trulens

## Pairing key

Hash of the record's `input` (TruLens `record_id`s are random per run, so they cannot pair two app versions). Two records with the same input in one app version are repeats: refuse.

## Notes and edge cases

Decide between reading the SQLite file directly (schema is versioned via migrations; must check `alembic_version`) and reading an exported DataFrame (CSV/JSON); the second is simpler and preferred for v1. One run = one `app_id`/`app_version`; require `--app` when the file holds several.

## Acceptance criteria

- [ ] `python scripts/new_importer.py trulens` used as the starting point; `osel import trulens FILE` and `osel.import_trulens(...)` work.
- [ ] Fixtures in `tests/fixtures/trulens/` were written by a real TruLens run (version and command in its README.md).
- [ ] Pairing key as described above; a test shows that inserting or reordering a test case does not silently mis-pair.
- [ ] The mean of each imported metric equals TruLens's own summary for the fixture.
- [ ] Repeats / duplicates refused as described above.
- [ ] Case enabled in `tests/test_importer_conformance.py` and passing.
- [ ] `docs/howto-trulens.md` in the nav; CHANGELOG line.
- [ ] Every item of the reviewer checklist in [Contributing an importer](../../docs/contributing-an-importer.md) addressed.

**Test command:** `pytest tests/test_import_trulens.py tests/test_importer_conformance.py && ruff check . && mypy src`

**Start here:** [Contributing an importer](../../docs/contributing-an-importer.md); look at `src/osel/importers/promptfoo.py` as a worked example.
