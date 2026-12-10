# Issue drafts (not filed)

Drafted 2026-12-09 for maintainer review. **None of these have been filed.** They avoid the open issues #2, #3, #6,
#24, #25, #26, #27 and the closed #4, #5, #28, #29. Labels: existing labels where they fit; `difficulty: *` and the
area labels are **proposed** (see [audit.md](audit.md) finding 7). Every "current behaviour" statement was
checked on commit 08f83b6 with the commands shown.

| # | Title | Area | Difficulty |
|---|---|---|---|
| D1 | Explain pre-release installs (`pip index versions` hides alphas) | documentation / packaging | beginner |
| D2 | Show PowerShell exit-code commands next to `echo $?` in the docs | documentation | beginner |
| D3 | Test that the quick-start outputs in the docs match real output | testing | intermediate |
| D4 | Regression test: dataset identity is the same for LF and CRLF files | testing / bug reproduction | beginner |
| D5 | Reproduce and document: predictions file with missing and extra ids | bug reproduction / docs | beginner |
| D6 | Example: noise-aware gating with `--require-ci` on ≥ 30 examples | examples | beginner |
| D7 | Example: evaluate a nondeterministic system across several runs | examples / statistics | intermediate |
| D8 | Packaging: test on Python 3.14 and decide whether to declare support | packaging / compatibility | intermediate |
| D9 | Statistical review: percentile bootstrap coverage for binary metrics near 0 or 1 | statistics | advanced |
| D10 | Accessibility review of CLI text output for screen-reader users | accessibility | intermediate |
| D11 | Docs: GitLab CI integration example | integrations / documentation | beginner |
| D12 | Docs: run an osel evaluation from a pytest test via the Python API | integrations / documentation | intermediate |

---

### D1. Explain pre-release installs (`pip index versions` hides alphas)

- **Problem:** osel is on PyPI only as a pre-release (`0.1.0a1`). `pip install osel` works today because no final release exists, but `pip index versions osel` prints "No matching distribution found" unless you pass `--pre`. A tester checking availability that way will wrongly conclude osel is not on PyPI (this happened during the 2026-12-09 audit). Once a final release exists, `pip install osel` will skip newer alphas.
- **Scope:** documentation only (`docs/installation.md`).
- **Expected behavior:** the installation page explains `--pre` and pinning (`pip install "osel==0.1.0a2"`).
- **Acceptance criteria:** the note is added; `mkdocs build --strict` passes.
- **Files:** `docs/installation.md`.
- **Testing:** in a fresh venv, run `pip index versions osel` and `pip index versions osel --pre`, and confirm the docs describe both outputs.
- **Difficulty:** beginner.

### D2. Show PowerShell exit-code commands next to `echo $?` in the docs

- **Labels:** `documentation`, `good first issue`, `compatibility` · proposed `difficulty: beginner`
- **Problem:** `docs/quickstart.md` shows `echo $?` to read `osel check`'s exit code. In PowerShell, `$?` prints
  `True`/`False`, not the exit code. `grep -rn LASTEXITCODE docs` returns nothing.
- **Scope:** every docs page that reads an exit code.
- **Expected behavior:** each `echo $?` has a `# PowerShell: $LASTEXITCODE` comment or a tabbed alternative.
- **Acceptance criteria:** `grep -rn 'echo \$?' docs` lines all have a PowerShell equivalent nearby; `mkdocs build --strict` passes.
- **Files:** `docs/quickstart.md`, `docs/tutorial-paired-ci.md` (the two files `grep -rln 'echo \$?' docs` found)
- **Testing:** run the quick start in PowerShell and confirm `$LASTEXITCODE` prints `1` after the failing check.

### D3. Test that the quick-start outputs in the docs match real output

- **Labels:** `documentation`, `help wanted` · proposed `testing`, `difficulty: intermediate`
- **Problem:** `docs/quickstart.md` contains literal output blocks (`VALID: data.jsonl: 10 examples, ...`, the
  compare table). If output formatting changes, the docs silently drift. `tests/test_examples.py` checks numbers
  but not the documented text.
- **Scope:** one new test module; no change to osel behaviour.
- **Expected behavior:** the test runs the quick-start commands in a temp copy of `examples/quickstart` and asserts
  each documented line (excluding run IDs and timestamps) appears in the real output.
- **Acceptance criteria:** test fails if a documented line is edited to something osel doesn't print; passes on
  Linux/macOS/Windows in CI; runs in under 10 s. (`tests/test_workshop.py` shows one way to do it.)
- **Files:** new `tests/test_docs_quickstart.py`
- **Testing:** `pytest tests/test_docs_quickstart.py`; then change one number in the docs and confirm it fails.

### D4. Regression test: dataset identity is the same for LF and CRLF files

- **Labels:** `good first issue`, `compatibility` · proposed `testing`, `difficulty: beginner`
- **Problem:** Windows users may save datasets with CRLF line endings. Today the identity is unaffected
  (converting the workshop's `reviews.jsonl` to CRLF still validates as
  `sha256:bb0ecd05...aadaad3`), but no test protects this, so a future parser change could break cross-platform
  comparability silently.
- **Scope:** tests only.
- **Expected behavior:** identical identity for LF, CRLF and UTF-8-with-BOM versions of the same JSONL.
- **Acceptance criteria:** a parametrized test in `tests/test_dataset.py` covering LF / CRLF / BOM; passes on all CI OSes.
- **Files:** `tests/test_dataset.py`
- **Testing:** `pytest tests/test_dataset.py`

### D5. Reproduce and document: predictions file with missing and extra ids

- **Labels:** `documentation`, `good first issue` · proposed `difficulty: beginner`
- **Problem:** users export predictions from other tools and often have a missing or extra id. Current
  behaviour (reproduced with 39 of 40 predictions plus one unknown id `zzz`): exit 0, `r40: [predict]
  LookupError: no prediction for id 'r40'`, `n` = 39, `errors` = 1, and warnings
  `1 prediction(s) have ids not in the dataset and were ignored`. This is reasonable but not documented in
  `docs/dataset-schema.md` or `docs/troubleshooting.md`, and users may not notice that `n` dropped.
- **Scope:** docs + a test pinning the behaviour. No behaviour change (propose one separately if desired).
- **Expected behavior:** troubleshooting entry explains missing/extra ids and that `osel check` fails on new
  errors by default (`--max-new-errors 0`).
- **Acceptance criteria:** docs entry with the real output; a test asserting `n_errors == 1` and the warning.
- **Files:** `docs/troubleshooting.md`, `tests/test_runner_record.py`
- **Testing:** `pytest tests/test_runner_record.py`; `mkdocs build --strict`

### D6. Example: noise-aware gating with `--require-ci` on ≥ 30 examples

- **Labels:** `documentation`, `good first issue` · proposed `examples`, `difficulty: beginner`
- **Problem:** `--require-ci` is in `osel check --help` and tested (`tests/test_compare.py::test_require_ci_ignores_noise`),
  but no shipped example shows when to use it. The quick start has only 10 examples, so its intervals always include 0.
- **Scope:** a small example folder and a docs section. The workshop starter (`programs/workshop/starter`) can be
  reused or referenced, not duplicated.
- **Expected behavior:** an example where a small change passes with `--require-ci` and fails without it, and a
  real regression fails both ways.
- **Acceptance criteria:** example runs from a clean checkout; expected outputs in docs are real; a test in
  `tests/test_examples.py` covers both exit codes.
- **Files:** `examples/` (new folder) or `docs/ci-integration.md`, `tests/test_examples.py`
- **Testing:** `pytest tests/test_examples.py`

### D7. Example: evaluate a nondeterministic system across several runs

- **Labels:** `documentation`, `help wanted` · proposed `examples`, `statistics`, `difficulty: intermediate`
- **Problem:** `docs/known-limitations.md` says randomness inside the system isn't captured by one run ("Run it
  several times"), but there's no example of doing that and summarizing the spread.
- **Scope:** an example using a seeded random toy system (no network, no model download) run N times via a
  shell loop or the Python API; docs explaining what the spread means vs. the bootstrap interval.
- **Expected behavior:** users can see run-to-run variation separately from sampling uncertainty.
- **Acceptance criteria:** deterministic (seeds fixed); no new runtime dependency; statistics wording reviewed by a
  maintainer; test added.
- **Files:** `examples/` (new), `docs/statistics.md`, `tests/test_examples.py`
- **Testing:** `pytest tests/test_examples.py`; `mkdocs build --strict`

### D8. Packaging: test on Python 3.14 and decide whether to declare support

- **Labels:** `compatibility`, `needs design` · proposed `packaging`, `difficulty: intermediate`
- **Problem:** CI tests 3.10–3.13 and `pyproject.toml` classifiers stop at 3.13. Locally, the full suite ran on
  Python 3.14.0 (`156 passed, 2 xfailed`, Windows 11, 2026-12-09), but that's one machine.
- **Scope:** add 3.14 to the CI matrix (allowed to fail at first); if green across OSes, add the classifier and
  update `docs/installation.md`.
- **Expected behavior:** supported versions in docs, classifiers and CI agree.
- **Acceptance criteria:** CI job for 3.14 on all three OSes; classifier + docs updated only if green; CHANGELOG entry.
- **Files:** `.github/workflows/ci.yml`, `pyproject.toml`, `docs/installation.md`, `CHANGELOG.md`
- **Testing:** CI run on the PR.

### D9. Statistical review: percentile bootstrap coverage for binary metrics near 0 or 1

- **Labels:** `help wanted`, `needs design` · proposed `statistics`, `difficulty: advanced`
- **Problem:** `docs/known-limitations.md` says the percentile bootstrap "can be too narrow for binary metrics near
  0 or 1". There's no quantified statement of how narrow, or at what n, and no documented alternative.
  `operations/acceleration/statistics/coverage_sim.py` exists as a starting point.
- **Scope:** a written review (simulation + recommendation). Code changes only after maintainers agree.
- **Expected behavior:** a short report: empirical coverage of the 95% interval for accuracy p ∈ {0.5, 0.9, 0.95, 0.99}
  and n ∈ {30, 100, 1000}, for both the single-run and the paired interval, with a recommendation (warn, document,
  or offer e.g. a Wilson interval for single binary runs).
- **Acceptance criteria:** simulation is seeded and reproducible; results table committed; reviewed by someone with
  statistics background; any doc change in `docs/statistics.md`.
- **Files:** `operations/acceleration/statistics/`, `docs/statistics.md`
- **Testing:** re-run the simulation script; numbers reproduce exactly.

### D10. Accessibility review of CLI text output for screen-reader users

- **Labels:** `accessibility`, `help wanted` · proposed `difficulty: intermediate`
- **Problem:** `osel eval run` and `osel compare` print space-aligned tables (e.g. `exact_match  0.8500  [0.7250, 0.9500]  40  0  higher`).
  Column alignment carries meaning and is hard to follow with a screen reader. `--json` exists for `compare`/`check`
  and `osel report --format markdown` exists, but the docs don't point to them as accessible alternatives. osel
  doesn't use colour (no ANSI codes in `src/osel`), which is good.
- **Scope:** review with at least one screen reader (NVDA, VoiceOver or Orca); document findings; propose (not
  implement) output changes.
- **Expected behavior:** docs list accessible output options; findings filed as separate issues.
- **Acceptance criteria:** written findings with the screen reader + OS used; `docs/cli.md` section on accessible
  output; no behaviour change in this issue.
- **Files:** `docs/cli.md`, `policies/accessibility.md` (reference)
- **Testing:** `mkdocs build --strict`

### D11. Docs: GitLab CI integration example

- **Labels:** `documentation`, `good first issue` · proposed `integrations`, `difficulty: beginner`
- **Problem:** `docs/ci-integration.md` covers GitHub Actions and "any CI" commands; GitLab users have no example.
  No file in `docs/` or `integrations/` mentions GitLab.
- **Scope:** a `.gitlab-ci.yml` snippet in `docs/ci-integration.md`, using the existing any-CI commands.
- **Expected behavior:** a job that installs a pinned osel, runs the eval, runs `osel check`, and fails on exit 1/2/3.
- **Acceptance criteria:** snippet tested on a real GitLab pipeline (link or screenshot in the PR) or clearly marked
  untested; includes the security note about merge requests from forks and secrets.
- **Files:** `docs/ci-integration.md`
- **Testing:** `mkdocs build --strict`; pipeline run if possible.

### D12. Docs: run an osel evaluation from a pytest test via the Python API

- **Labels:** `documentation`, `help wanted` · proposed `integrations`, `difficulty: intermediate`
- **Problem:** many teams already gate on `pytest`. `tests/test_examples.py` shows `load_config` + `run_evaluation`
  used inside pytest, but `docs/api.md` has no "use it from your test suite" recipe. (Top-level exports are #27;
  this issue should use whatever import path is current and not duplicate #27.)
- **Scope:** a docs recipe plus a tiny example test.
- **Expected behavior:** a user can copy a ~15-line pytest test that runs an evaluation and asserts a minimum mean
  or no regression against a baseline file.
- **Acceptance criteria:** recipe code is executed by the test suite (not just shown); `mkdocs build --strict` passes.
- **Files:** `docs/api.md`, `tests/` (recipe test)
- **Testing:** `pytest`; `mkdocs build --strict`
