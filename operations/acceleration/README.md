# OSEL acceleration program: execution directory and final report

Started 2026-12-09 on branch `acceleration-2026-12`. Everything here was verified against the live repository, PyPI and the website; nothing is assumed from the supplied baseline. **Nothing was merged, released, sent, posted or filed.** Private material (target lists, outreach, metrics) lives outside this repository in `OSEL-private/acceleration/`.

## Verification (whole branch)
| Check | Result |
|---|---|
| `pytest` | **156 passed, 2 xfailed** (the 2 xfails are the proposed SDK API, by design) |
| `ruff check .` / `mypy src` (strict) | pass / pass |
| `mkdocs build --strict` | pass |
| Website build + `check-links` (as in CI, base `/osel/`) | 33 pages, 762 internal links, 0 broken |
| `python -m build` + `twine check` | PASSED (wheel + sdist) |

## Task status
| Task | Status | Files | Human approval? | Next action |
|---|---|---|---|---|
| Repo audit + gap report | Done | `technical-audit.md` | — | — |
| 1.1 First-use audit | Done; 4 of 8 issues fixed | `first-use-audit.md`; fixes in `README.md`, `docs/quickstart.md`, `docs/installation.md`, `docs/known-limitations.md` | Release decision (F5), wording decisions (F6/F7) | Release 0.1.0a2 |
| 1.2 Three reference demos | Done, tested | `examples/reference/*`, `tests/test_reference_demos.py` (7 tests) | Merge | The example workflow has never run on GitHub; run it once after merge |
| 1.3 SDK | Acceptance criteria + tests | `sdk-acceptance.md`, `tests/test_sdk_acceptance.py` (6 pass, 2 strict xfail) | Approve the API shape | Implement `osel.evaluate` |
| 1.4 Reproducibility | Gap analysis; `environment.dependencies` added | `reproducibility-proposal.md`, `src/osel/record.py`, test | Schema v2 decision | — |
| 1.5 Statistical quality | Review package, coverage simulation, 28 edge-case tests; **1 real bug fixed** (NaN scores in loaded runs could hide a regression → now exit 2) | `statistics/*`, `src/osel/compare.py`, `tests/test_stat_review_edge_cases.py` | Find an independent reviewer | Send `statistics/review-checklist.md` to a reviewer. **Not independently validated.** |
| 1.6 Integrations | Evaluated; no new code (GitHub Action and JSON already exist; the others need user evidence) | `integration-evaluations.md` | — | Run-record JSON Schema |
| 2.1 Website first impression | Done | `website/src/pages/index.astro`, `website/src/site.ts` | Merge (deploys on merge) | — |
| 2.2 PyPI metadata | Done (#24 + classifiers, URLs, keywords); `twine check` passes | `pyproject.toml`, `metadata-and-search-audit.md` | Goes live with the next release | — |
| 2.3 Four tutorials | Drafts, real outputs | `articles/01–04` | **Yes, to publish** | Review, then publish 01 and 02 |
| 2.4 Search/discovery | Audit; robots.txt placeholder-domain bug fixed | `metadata-and-search-audit.md`, `website/src/pages/robots.txt.ts` | Merge | — |
| 3 Research program | Public docs + proposed study 001 + artifact template | `research/` | Publishing = merge | Verify dataset licenses (marked TO VERIFY) |
| 3 Research targets + MLCommons | Done (private) | `OSEL-private/acceleration/research-targets.md`, `mlcommons.md` | Joining needs a CLA → parent | Don't join yet; use the Croissant GitHub Discussions |
| 4.1 30 contacts | Done (private); most emails UNVERIFIED | `OSEL-private/acceleration/contacts-30.md` | **Yes, to send** | Verify each contact route before use |
| 4.2 Outreach revisions + calendar | Done (private) | `OSEL-private/acceleration/outreach-revisions.md` | **Yes** | Update the Gmail drafts from the revisions; check Reddit rules manually |
| 4.3 Tester onboarding | Done | `programs/testers/` | Sending invitations | Recruit 3–5 testers |
| 5 Contributor pathway | Done; 12 issue drafts | `programs/contributors/pathway.md`, `contributors/` | **Yes, to file issues** | File D1–D12 |
| 6 Workshop | Full package, tested (`tests/test_workshop.py`, 10 tests) | `programs/workshop/` | **Yes**, a pilot needs an adult and the host's consent | Pilot plan |
| 7 Organizational adoption | Done | `programs/adoption/` | — | — |
| 8 Metrics | Definitions, never-count list, baseline, weekly template (private) | `OSEL-private/acceleration/metrics.md`, `weekly-report-template.md` | — | First weekly report on Monday |
| Board, backlog, 60-day roadmap | Done | `execution-board.md` | — | — |

## Corrections made during verification
- One workstream reported that "PyPI install is broken". This was **wrong**: `pip index versions` hides pre-releases unless you pass `--pre`. `pip install osel` was verified working in a clean venv. The audit and issue draft D1 have been corrected.
- Stars are **2**, not 3 as in the supplied baseline (GitHub API, 2026-12-09).

## Remaining risks
- PyPI users run pre-fix statistics until 0.1.0a2 ships.
- All demo, workshop and article data is synthetic; every file says so.
- Workshop and demo outputs were produced on Windows with Python 3.14; CI covers 3.10–3.13 on three OSes once merged.
- The coverage simulation is exploratory (200 repetitions); its 0.605 coverage at n=10 with a real effect supports the small-n warning, but it is not a validation.
- Single maintainer reviews everything.
