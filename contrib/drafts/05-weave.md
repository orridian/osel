# Add an importer for Weights & Biases Weave evaluations

**Labels:** `importer`, `help wanted`, difficulty: **Hard**
**Status:** draft, not posted. Check there is no open issue or in-flight PR for Weights & Biases Weave evaluations before posting.

## Why

Weights & Biases Weave evaluations (wandb/weave; 1,156 GitHub stars (checked 2026-12-22)) reports aggregate scores. Users comparing two runs (a new prompt, model or retriever) can't tell whether a few-point change is real or noise. With an importer, `osel compare` gives a paired interval and an exact test example by example, as it already does for lm-evaluation-harness and promptfoo.

## The local file to import

A `weave.Evaluation` run produces an evaluation call with one child `predict_and_score` call per dataset row, holding the row (`example`), `output` and per-scorer results. Calls can be fetched with `client.get_calls(...)` and saved as JSON. Docs: https://weave-docs.wandb.ai/guides/core-types/evaluations

## Pairing key

The dataset row's ref/digest if present, else a hash of the row's input fields. Never the call ID (new per run).

## Notes and edge cases

Scope v1 to a documented JSON export the user produces with a short snippet in the how-to (no network access from osel). Scorer outputs are nested dicts (e.g. `{"correct": true}`); flatten to `scorer.field` metric names and refuse non-numeric leaves. `trials > 1` must be refused.

## Acceptance criteria

- [ ] `python scripts/new_importer.py weave` used as the starting point; `osel import weave FILE` and `osel.import_weave(...)` work.
- [ ] Fixtures in `tests/fixtures/weave/` were written by a real Weights & Biases Weave evaluations run (version and command in its README.md).
- [ ] Pairing key as described above; a test shows that inserting or reordering a test case does not silently mis-pair.
- [ ] The mean of each imported metric equals Weights & Biases Weave evaluations's own summary for the fixture.
- [ ] Repeats / duplicates refused as described above.
- [ ] Case enabled in `tests/test_importer_conformance.py` and passing.
- [ ] `docs/howto-weave.md` in the nav; CHANGELOG line.
- [ ] Every item of the reviewer checklist in [Contributing an importer](../../docs/contributing-an-importer.md) addressed.

**Test command:** `pytest tests/test_import_weave.py tests/test_importer_conformance.py && ruff check . && mypy src`

**Start here:** [Contributing an importer](../../docs/contributing-an-importer.md); look at `src/osel/importers/promptfoo.py` as a worked example.
