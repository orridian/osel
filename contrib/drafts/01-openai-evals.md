# Add an importer for OpenAI Evals

**Labels:** `importer`, `help wanted`, difficulty: **Medium**
**Status:** draft, not posted. Check there is no open issue or in-flight PR for OpenAI Evals before posting.

## Why

OpenAI Evals (openai/evals; 19,985 GitHub stars (checked 2026-12-22)) reports aggregate scores. Users comparing two runs (a new prompt, model or retriever) can't tell whether a few-point change is real or noise. With an importer, `osel compare` gives a paired interval and an exact test example by example, as it already does for lm-evaluation-harness and promptfoo.

## The local file to import

`oaieval <completion_fn> <eval> --record_path run.jsonl` writes a JSON Lines event log: a `spec` line, then `sampling` and `match` (or `metrics`) events, each with a `sample_id` such as `<eval>.<split>.<n>`, then a `final_report` line. Docs: https://github.com/openai/evals/blob/main/docs/run-evals.md ; writer: `evals/record.py` (`LocalRecorder`).

## Pairing key

`sample_id` (stable per dataset row); combine with a hash of the sample's prompt from the `sampling` event only if `sample_id`s are positional in the samples file.

## Notes and edge cases

Import `correct` from `match` events as a 0/1 metric; for `metrics` events import numeric fields. Refuse an eval run with `n_samples`/several match events per `sample_id` (repeats). Check means against `final_report` (e.g. `accuracy`). The repo is no longer actively developed but many published result logs exist.

## Acceptance criteria

- [ ] `python scripts/new_importer.py openai-evals` used as the starting point; `osel import openai-evals FILE` and `osel.import_openai_evals(...)` work.
- [ ] Fixtures in `tests/fixtures/openai_evals/` were written by a real OpenAI Evals run (version and command in its README.md).
- [ ] Pairing key as described above; a test shows that inserting or reordering a test case does not silently mis-pair.
- [ ] The mean of each imported metric equals OpenAI Evals's own summary for the fixture.
- [ ] Repeats / duplicates refused as described above.
- [ ] Case enabled in `tests/test_importer_conformance.py` and passing.
- [ ] `docs/howto-openai-evals.md` in the nav; CHANGELOG line.
- [ ] Every item of the reviewer checklist in [Contributing an importer](../../docs/contributing-an-importer.md) addressed.

**Test command:** `pytest tests/test_import_openai_evals.py tests/test_importer_conformance.py && ruff check . && mypy src`

**Start here:** [Contributing an importer](../../docs/contributing-an-importer.md); look at `src/osel/importers/promptfoo.py` as a worked example.
