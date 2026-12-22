# OSEL — Open Source Engineering Lab

**`osel`: define an evaluation, run it, record exactly what produced the result, compare it with a baseline, and fail CI on regressions. Local-first, file-based, no account needed.**

> **Status: alpha (`0.1.0a4`).** Interfaces may change before 1.0. Install with `pip install osel`. OSEL is the flagship initiative of [Orridian](https://orridian.github.io).

## What it does

- **Validates datasets** (JSON/JSONL) with row-level errors, and computes a content-derived **dataset identity**.
- **Runs evaluations** from a predictions file or directly against a Python function.
- **Records runs** as inspectable JSON: dataset identity, config (secrets redacted), metric versions, environment, git commit, per-example scores.
- **Compares runs honestly.** It refuses incompatible comparisons (changed dataset or metric version) and reports paired bootstrap confidence intervals with stated assumptions.
- **Checks for regressions in CI**, with explicit thresholds and stable exit codes.
- **No dependency wanted?** Copy [`vendor/osel_paired.py`](vendor/osel_paired.py): one standard-library file with the same paired statistics (McNemar, Newcombe, Holm, bootstrap). See [Copy one file](https://orridian.github.io/osel/docs/vendor/).

> ⚠️ **Security:** an osel config can name Python code to run (`system:` and custom metrics), and osel runs it with **no sandbox**. Only run configs you trust. See [docs/config.md](docs/config.md).

## Quick start

Requires Python 3.10+. `pip install osel` installs the tool; to run the bundled example, clone the repository:

```bash
git clone https://github.com/orridian/osel.git && cd osel
pip install .
cd examples/quickstart
osel dataset validate data.jsonl
osel eval run config.yaml --output baseline.json
osel eval run config_v2.yaml --output current.json
osel compare baseline.json current.json
osel check --baseline baseline.json --current current.json   # exits 1: v2 regressed
```

Expected results are documented in [examples/quickstart/README.md](examples/quickstart/README.md) and verified in CI.

It worked? Tell us in 30 seconds with the [I ran osel](https://github.com/orridian/osel/issues/new?template=i_ran_osel.yml) check-in. osel has no telemetry, so this is the only way we know. Using it in a project? See [ADOPTERS.md](ADOPTERS.md).

## Commands

| Command | Purpose |
|---|---|
| `osel dataset validate FILE` | Validate data and schema |
| `osel eval run CONFIG` | Execute a configured evaluation and store the run |
| `osel run show RUN_ID` / `osel run list` | Inspect stored runs (`.osel/runs/`) |
| `osel compare BASELINE CURRENT` | Compare compatible runs |
| `osel report RUN_ID --format json` | Export a report |
| `osel check --baseline B --current C` | CI-friendly regression check |

Exit codes: `0` ok · `1` regression detected · `2` invalid input · `3` internal error.

## Supported environments

Python 3.10–3.13 on Linux, macOS and Windows (tested in CI). The only runtime dependency is PyYAML.

## Documentation

Live docs: **https://orridian.github.io/osel/docs/**. Source in [docs/](docs/) (built with MkDocs: `pip install -e ".[docs]" && mkdocs serve`).

New here? Start with the tutorial [Did your model actually improve?](https://orridian.github.io/osel/docs/tutorial-paired-ci/) or the [scikit-learn guide](https://orridian.github.io/osel/docs/howto-sklearn/).

## Project

- About OSEL: [FOUNDING.md](FOUNDING.md) · [MISSION.md](MISSION.md) · [VISION.md](VISION.md) · [ROADMAP.md](ROADMAP.md) · [GOVERNANCE.md](GOVERNANCE.md)
- Contribute: [CONTRIBUTING.md](CONTRIBUTING.md) · [Code of Conduct](CODE_OF_CONDUCT.md)
- Security: [SECURITY.md](SECURITY.md). Report vulnerabilities privately, never in public issues.
- Policies: [policies/](policies/)
- Cite: [CITATION.cff](CITATION.cff)

## Contributors

Thank you to everyone who has improved OSEL:

- [@henrivalle](https://github.com/henrivalle): scikit-learn how-to guide ([#20](https://github.com/orridian/osel/pull/20)), paired sample counts in `osel compare` ([#21](https://github.com/orridian/osel/pull/21))
- [@MudassarGill](https://github.com/MudassarGill): "Add OSEL to an existing project" guide ([#31](https://github.com/orridian/osel/pull/31))
- [@shengwen0928](https://github.com/shengwen0928): Markdown output for `osel report` ([#33](https://github.com/orridian/osel/pull/33))
- [@Beehtrix](https://github.com/Beehtrix): installation, PowerShell and prediction-id docs ([#58](https://github.com/orridian/osel/pull/58), [#59](https://github.com/orridian/osel/pull/59), [#60](https://github.com/orridian/osel/pull/60))
- [@suirindo](https://github.com/suirindo): tests that the quickstart output in the docs is real ([#57](https://github.com/orridian/osel/pull/57))
- [@Iamgs05](https://github.com/Iamgs05): GitLab CI example ([#61](https://github.com/orridian/osel/pull/61))
- [@lumen482](https://github.com/lumen482): dataset identity tests, `run list --json`, `eval run --quiet`, `regex_match` ([#56](https://github.com/orridian/osel/pull/56), [#63](https://github.com/orridian/osel/pull/63), [#64](https://github.com/orridian/osel/pull/64), [#66](https://github.com/orridian/osel/pull/66))

## Help wanted

osel is small and young, so a single PR makes a visible difference. Open work, sorted by how much context it needs:

- **First contribution (an hour or two):** [good first issues](https://github.com/orridian/osel/issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22): Wilson intervals, effect sizes, a "too few flips" warning, Markdown comparison reports, a quickstart translation.
- **Research:** [add a benchmark to the leaderboard audit](https://github.com/orridian/osel/issues?q=is%3Aissue+is%3Aopen+label%3Aresearch). Your result lands in a public table.
- **Integrations:** [importers for lm-evaluation-harness and Inspect AI](https://github.com/orridian/osel/issues?q=is%3Aissue+is%3Aopen+label%3Aintegration).
- **Statistics:** [Holm correction](https://github.com/orridian/osel/issues/77), [repeated runs in `osel check`](https://github.com/orridian/osel/issues/78).

Comment on an issue to claim it. **Every PR gets a first review within 48 hours.** Docs, examples and bug reports count as contributions too; see [CONTRIBUTING.md](CONTRIBUTING.md).

## Privacy

`osel` has **no telemetry** and makes no network requests. See [policies/telemetry.md](policies/telemetry.md).

## License

MIT. See [LICENSE](LICENSE).
