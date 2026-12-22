# Add an importer for evalite

**Labels:** `importer`, `help wanted`, difficulty: **Easy**
**Status:** draft, not posted. Check there is no open issue or in-flight PR for evalite before posting.

## Why

evalite (mattpocock/evalite; 1,733 GitHub stars (checked 2026-12-22)) reports aggregate scores. Users comparing two runs (a new prompt, model or retriever) can't tell whether a few-point change is real or noise. With an importer, `osel compare` gives a paired interval and an exact test example by example, as it already does for lm-evaluation-harness and promptfoo.

## The local file to import

`evalite export [--output=DIR] [--run-id=N]` writes a static bundle whose `data/*.json` files are the pre-computed API responses for runs, evals and results (each result has `input`, `output`, `expected`, and `scores` with `name`/`score`). Docs: https://github.com/mattpocock/evalite/blob/main/apps/evalite-docs/src/content/docs/guides/ci.mdx

## Pairing key

Eval name + hash of `input` (and `expected`); evalite's result IDs are database row IDs. Results with the same eval and input in one run are repeats (`trialCount`): refuse.

## Notes and edge cases

Input is the export directory; require `--eval NAME` when it contains several evals. Confirm the JSON shape against the exporter source (`packages/evalite/src/export-static.ts`) at the pinned version; TypeScript tool, so fixtures must come from a real `evalite` run (Node needed only to make fixtures).

## Acceptance criteria

- [ ] `python scripts/new_importer.py evalite` used as the starting point; `osel import evalite FILE` and `osel.import_evalite(...)` work.
- [ ] Fixtures in `tests/fixtures/evalite/` were written by a real evalite run (version and command in its README.md).
- [ ] Pairing key as described above; a test shows that inserting or reordering a test case does not silently mis-pair.
- [ ] The mean of each imported metric equals evalite's own summary for the fixture.
- [ ] Repeats / duplicates refused as described above.
- [ ] Case enabled in `tests/test_importer_conformance.py` and passing.
- [ ] `docs/howto-evalite.md` in the nav; CHANGELOG line.
- [ ] Every item of the reviewer checklist in [Contributing an importer](../../docs/contributing-an-importer.md) addressed.

**Test command:** `pytest tests/test_import_evalite.py tests/test_importer_conformance.py && ruff check . && mypy src`

**Start here:** [Contributing an importer](../../docs/contributing-an-importer.md); look at `src/osel/importers/promptfoo.py` as a worked example.
