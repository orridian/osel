# First-use audit (Task 1.1)

**Date:** 2026-12-09. **Auditor:** maintainer agent, acting as a new Python developer.
**Environment:** Windows 11, CPython 3.14.0, a fresh `python -m venv`, `pip install osel` from PyPI (resolved to `osel 0.1.0a1`, install took 8 s). Docs read from `main` (commit `08f83b6`).

## Journey and evidence

| Step | What happened | Friction |
|---|---|---|
| Find | The GitHub description and topics are good. The website `<meta description>` was generic ("Reliable, reproducible tools…") and `robots.txt` advertised `https://osel.example/sitemap-index.xml` (verified with `curl https://orridian.github.io/osel/robots.txt`). | **F1** |
| Understand | The homepage hero described the *organization* first and the tool second. There was no install command on the homepage. | **F2** |
| Install | README ("Not yet published to PyPI"), `docs/quickstart.md` ("PyPI release pending"), `docs/installation.md` and `docs/known-limitations.md` all said osel was not on PyPI and told people to install from git. In reality `pip install osel` works. | **F3 (P0)** |
| Get example data | The PyPI wheel does not ship the examples, so a new user must `git clone` the repo to follow the quickstart. The docs say so, which is acceptable, but it is still a second step. | F4 |
| Validate dataset | `osel dataset validate data.jsonl` gives `VALID … 10 examples`, exit 0. Bad row: clear row-level messages, exit 2. Missing file: `error: dataset not found`, exit 2. | none |
| Run evaluation | Clear table; the small-n warning is shown. | none |
| Compare | **PyPI 0.1.0a1 output differs from the docs**: no `n` column, no warnings section, no multiplicity warning. The statistical-safety fix (#19, "CI not informative") is also only on `main`. A PyPI user sees `DEGRADED (CI includes 0)` with no explanation. | **F5 (P0)** |
| Interpret | `DEGRADED (CI includes 0)` reads like a verdict and a disclaimer at once. A new user may not realise it means "not distinguishable from noise". | F6 |
| Regression check | `osel check` fails (exit 1) on *any* mean drop by default (`--tolerance 0`), even when the CI includes 0. `--require-ci` exists, but the quickstart does not mention it. | F7 |
| Help | `osel check --help` had no help text for `--baseline`, `--current` and `--missing-baseline`. | F8 |
| Report | `osel report --format markdown` gives `invalid choice` on 0.1.0a1 (it exists on `main`). | part of F5 |
| Run list | `osel run list` prints only IDs (already tracked as #25). | known |

Commands to reproduce (any shell):

```bash
python -m venv v && v/bin/pip install osel        # Windows: v\Scripts\
git clone https://github.com/orridian/osel && cd osel/examples/quickstart
../../../v/bin/osel eval run config.yaml --output baseline.json
../../../v/bin/osel eval run config_v2.yaml --output current.json
../../../v/bin/osel compare baseline.json current.json   # compare with docs/quickstart.md
curl -s https://orridian.github.io/osel/robots.txt
```

## Prioritized issue list

| ID | Priority | Problem | Status in this branch |
|---|---|---|---|
| F3 | P0 | Docs say "not on PyPI" | **Fixed** (README, quickstart, installation, known-limitations) |
| F5 | P0 | PyPI build lacks the statistical-safety fix and warnings that the docs show | **Needs a 0.1.0a2 release (human approval).** Docs now say which features are on `main` only. |
| F1 | P1 | robots.txt points to a placeholder domain; vague meta description | **Fixed** (`website/src/pages/robots.txt.ts`, `site.ts` tagline) |
| F2 | P1 | Homepage leads with the organization, no install line | **Fixed** (`index.astro`) |
| F7 | P1 | `check` default fails on noise-level drops; `--require-ci` not in the quickstart | Proposed: document `--require-ci` in the quickstart. Changing the default is a semantic change and needs a maintainer decision. |
| F6 | P2 | `DEGRADED (CI includes 0)` wording | Proposed: `lower (not distinguishable from noise)`. This is a user-visible wording change, so it needs a decision. |
| F8 | P2 | Missing `check --help` text | **Fixed** + test |
| F4 | P3 | Examples not in the wheel | Proposed: `osel init --example` later; there is no evidence yet that users need it |
