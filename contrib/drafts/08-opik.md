# Add an importer for Opik (Comet) experiments

**Labels:** `importer`, `help wanted`, difficulty: **Medium**
**Status:** draft, not posted. Check there is no open issue or in-flight PR for Opik (Comet) experiments before posting.

## Why

Opik (Comet) experiments (comet-ml/opik; 23,692 GitHub stars (checked 2026-12-22)) reports aggregate scores. Users comparing two runs (a new prompt, model or retriever) can't tell whether a few-point change is real or noise. With an importer, `osel compare` gives a paired interval and an exact test example by example, as it already does for lm-evaluation-harness and promptfoo.

## The local file to import

The Opik Python SDK has an `opik export` CLI (`sdks/python/src/opik/cli/exports/experiment.py`) writing experiments as JSON or CSV with experiment items: `dataset_item_id`, `trace_id`, input/output and `feedback_scores` (name, value). Repo: https://github.com/comet-ml/opik (docs: https://www.comet.com/docs/opik/).

## Pairing key

`dataset_item_id`: stable across experiments over the same dataset, which is what Opik itself uses to compare experiments.

## Notes and edge cases

Verify the exact export layout against the current CLI first (it is new and may change); pin the supported Opik version in the docs. Several items per `dataset_item_id` (`nb_samples`/trials) must be refused.

## Acceptance criteria

- [ ] `python scripts/new_importer.py opik` used as the starting point; `osel import opik FILE` and `osel.import_opik(...)` work.
- [ ] Fixtures in `tests/fixtures/opik/` were written by a real Opik (Comet) experiments run (version and command in its README.md).
- [ ] Pairing key as described above; a test shows that inserting or reordering a test case does not silently mis-pair.
- [ ] The mean of each imported metric equals Opik (Comet) experiments's own summary for the fixture.
- [ ] Repeats / duplicates refused as described above.
- [ ] Case enabled in `tests/test_importer_conformance.py` and passing.
- [ ] `docs/howto-opik.md` in the nav; CHANGELOG line.
- [ ] Every item of the reviewer checklist in [Contributing an importer](../../docs/contributing-an-importer.md) addressed.

**Test command:** `pytest tests/test_import_opik.py tests/test_importer_conformance.py && ruff check . && mypy src`

**Start here:** [Contributing an importer](../../docs/contributing-an-importer.md); look at `src/osel/importers/promptfoo.py` as a worked example.
