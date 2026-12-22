# Add an importer for OpenCompass

**Labels:** `importer`, `help wanted`, difficulty: **Medium**
**Status:** draft, not posted. Check there is no open issue or in-flight PR for OpenCompass before posting.

## Why

OpenCompass (open-compass/opencompass; 7,711 GitHub stars (checked 2026-12-22)) reports aggregate scores. Users comparing two runs (a new prompt, model or retriever) can't tell whether a few-point change is real or noise. With an importer, `osel compare` gives a paired interval and an exact test example by example, as it already does for lm-evaluation-harness and promptfoo.

## The local file to import

`opencompass` writes `outputs/<config>/<timestamp>/predictions/<model>/<dataset>.json` (prediction per index) and, with detailed results (`--dump-eval-details`, default in recent versions), `results/<model>/<dataset>.json` with a `details` list of per-sample `{pred, answer, correct}` entries alongside the aggregate. Docs: https://github.com/open-compass/opencompass/blob/main/docs/en/user_guides/results_and_summarizer.md

## Pairing key

Sample index within the dataset + hash of the gold `answer` (and origin prompt where present), so a changed dataset split doesn't pair silently.

## Notes and edge cases

Import `correct` (bool or list of bools for multi-sample: refuse lists of length > 1 as repeats) as 0/1. The mean must equal the aggregate `accuracy` in the same file. Refuse results files without `details` with a message to rerun with `--dump-eval-details`.

## Acceptance criteria

- [ ] `python scripts/new_importer.py opencompass` used as the starting point; `osel import opencompass FILE` and `osel.import_opencompass(...)` work.
- [ ] Fixtures in `tests/fixtures/opencompass/` were written by a real OpenCompass run (version and command in its README.md).
- [ ] Pairing key as described above; a test shows that inserting or reordering a test case does not silently mis-pair.
- [ ] The mean of each imported metric equals OpenCompass's own summary for the fixture.
- [ ] Repeats / duplicates refused as described above.
- [ ] Case enabled in `tests/test_importer_conformance.py` and passing.
- [ ] `docs/howto-opencompass.md` in the nav; CHANGELOG line.
- [ ] Every item of the reviewer checklist in [Contributing an importer](../../docs/contributing-an-importer.md) addressed.

**Test command:** `pytest tests/test_import_opencompass.py tests/test_importer_conformance.py && ruff check . && mypy src`

**Start here:** [Contributing an importer](../../docs/contributing-an-importer.md); look at `src/osel/importers/promptfoo.py` as a worked example.
