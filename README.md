# osel: is your new model really better, or did it get lucky?

You changed a prompt or a model, and the eval score went from 72% to 75%. Is that an improvement or noise?
**`osel` answers that from the eval results you already have.** It compares two runs question by question, tells you
whether luck alone could explain the difference, and can fail your CI when the evidence shows a drop.

![Two score changes checked by osel, with made-up scores. 72% to 75%: 13 questions got better, 10 got worse; luck often does this. 72% to 58%: 4 got better, 18 got worse; luck rarely does this.](https://raw.githubusercontent.com/orridian/osel/main/docs/assets/lucky-or-real.svg)

Works with result files from **promptfoo**, **lm-evaluation-harness**, **lighteval** and **DeepEval**, or a CSV of your
own scores. Runs locally: no account, no API key, no telemetry.

## Try it in one minute

Needs Python 3.10+. The demo shows two made-up score changes, one that luck often produces and one that it rarely does:

```bash
pip install osel
osel demo
```

![Terminal recording of osel demo: a rise from 72% to 75% that luck often produces, then a drop from 72% to 58% that luck rarely produces](https://raw.githubusercontent.com/orridian/osel/main/docs/assets/osel-demo.gif)

Then compare two real files. These are small promptfoo results from this repository:

```bash
curl -O https://raw.githubusercontent.com/orridian/osel/main/tests/fixtures/promptfoo/results_baseline.json
curl -O https://raw.githubusercontent.com/orridian/osel/main/tests/fixtures/promptfoo/results_current.json
osel import promptfoo results_baseline.json -o a.json
osel import promptfoo results_current.json -o b.json
osel compare a.json b.json --paired-method auto
```

Part of the output:

```text
  metric            baseline   current     delta      n             paired 95% CI  result
  pass                0.7500    0.4000   -0.3500     20        [-0.5645, -0.0630]  DEGRADED
  ...
  pass: exact paired interval (Newcombe score); flips 8 worse, 1 better; McNemar exact p = 0.03906
```

Eight questions got worse and one got better, and luck alone rarely does that.

**Nothing to install:** [drop two result files in your browser](https://orridian.github.io/osel/docs/compare-files/)

**Use your own results:** [promptfoo](https://orridian.github.io/osel/docs/howto-promptfoo/) ·
[lm-evaluation-harness](https://orridian.github.io/osel/docs/howto-lm-eval/) ·
[scikit-learn](https://orridian.github.io/osel/docs/howto-sklearn/) ·
[any other project](https://orridian.github.io/osel/docs/howto-existing-project/)

**It worked, or it didn't?** Tell us in 30 seconds: [I ran osel](https://github.com/orridian/osel/issues/new?template=i_ran_osel.yml).
osel has no telemetry, so this is the only way we find out.

## Is your eval set big enough?

Many aren't. Ask before you spend money on a run:

```bash
osel power --questions 164 --disagreement 0.15
```

```text
With 164 questions and 15.0% disagreement, the exact McNemar test detects a gap of 8.7 points or more with 80% power (alpha=0.05). Smaller true gaps will often look like ties.
```

164 questions is the size of HumanEval. [See the same number for 69 benchmarks](https://orridian.github.io/osel/docs/benchmark-power/).

## Which tool do you need?

osel does not replace your eval tool. It reads the results that tool already wrote.

| You want to | Use |
|---|---|
| Run prompts or benchmarks against a model | promptfoo, lm-evaluation-harness, lighteval or DeepEval |
| Know if the change between two of those runs could be luck | **osel** |
| Fail a pull request on a score drop only when the paired 95% interval excludes zero | **osel** (`osel check --require-ci --paired-method auto`; new errors and missing metrics also fail) |
| Test one 2x2 table inside your own Python code | `mcnemar` in statsmodels |
| Check that vLLM and Hugging Face give the same lm-evaluation-harness scores for one model | its `scripts/model_comparator.py` |

## What you get

- **An honest comparison.** Paired intervals, exact McNemar p-values and the number of questions that flipped each way. If the questions changed between runs, osel refuses to compare them.
- **A CI check.** `osel check --baseline a.json --current b.json --require-ci --paired-method auto` exits 1 when the paired 95% interval shows a drop, or when examples newly fail to run. There is a [GitHub Action](https://orridian.github.io/osel/docs/ci-integration/).
- **A record of every run.** Plain JSON: dataset identity, config with secrets redacted, metric versions, git commit and per-question scores.
- **No dependency wanted?** Copy [one file](https://orridian.github.io/osel/docs/vendor/) with the same statistics.
- **Teaching this?** There is a [45-minute class notebook](https://orridian.github.io/osel/docs/teaching/) and a [workshop kit](https://orridian.github.io/osel/docs/workshop/).

> **Status: alpha.** Interfaces may change before 1.0. See [known limitations](https://orridian.github.io/osel/docs/known-limitations/).

> ⚠️ **Security:** an osel config can name Python code to run (`system:` and custom metrics), and osel runs it with **no sandbox**. Only run configs you trust. See [the config docs](https://orridian.github.io/osel/docs/config/).

## Commands

| Command | Purpose |
|---|---|
| `osel demo` | See two example comparisons, no files needed |
| `osel import promptfoo FILE` (also `lm-eval`, `lighteval`, `deepeval`) | Turn another tool's results into an osel run |
| `osel import scores FILE` | Turn your own CSV, TSV, JSON or JSONL scores into an osel run |
| `osel power` | How big a gap your eval set can detect |
| `osel dataset validate FILE` | Validate data and schema |
| `osel eval run CONFIG` | Execute a configured evaluation and store the run |
| `osel run show RUN_ID` / `osel run list` | Inspect stored runs (`.osel/runs/`) |
| `osel compare BASELINE CURRENT` | Compare compatible runs |
| `osel report RUN_ID --format json` | Export a report |
| `osel check --baseline B --current C` | CI-friendly regression check |

Exit codes: `0` ok · `1` regression detected · `2` invalid input · `3` internal error.

## Supported environments

Python 3.10–3.14 on Linux, macOS and Windows (tested in CI). The only runtime dependency is PyYAML.

## Documentation

OSEL (Open Source Engineering Lab) is the flagship initiative of [Orridian](https://orridian.github.io).

Live docs: **https://orridian.github.io/osel/docs/**. Source in [docs/](docs/) (built with MkDocs: `pip install -e ".[docs]" && mkdocs serve`).

Quick start translations: [বাংলা (Bengali)](docs/i18n/bn/quickstart.md).

Want something to copy? There are [ten small demo repositories](https://orridian.github.io/osel/docs/example-projects/#copy-a-ready-made-repository), for example for [promptfoo](https://github.com/orridian/osel-promptfoo-demo), [lm-eval](https://github.com/orridian/osel-lm-eval-demo), [DeepEval](https://github.com/orridian/osel-deepeval-demo) and [pytest](https://github.com/orridian/osel-pytest-ci-demo).

New here? Start with the tutorial [Did your model actually improve?](https://orridian.github.io/osel/docs/tutorial-paired-ci/) or the [scikit-learn guide](https://orridian.github.io/osel/docs/howto-sklearn/).

## Project

- About OSEL: [FOUNDING.md](FOUNDING.md) · [MISSION.md](MISSION.md) · [VISION.md](VISION.md) · [ROADMAP.md](ROADMAP.md) · [GOVERNANCE.md](GOVERNANCE.md)
- Contribute: [CONTRIBUTING.md](CONTRIBUTING.md) · [Code of Conduct](CODE_OF_CONDUCT.md)
- Security: [SECURITY.md](SECURITY.md). Report vulnerabilities privately, never in public issues.
- Policies: [policies/](policies/)
- Cite: [CITATION.cff](CITATION.cff)

## Contributors

Thank you to everyone who has improved OSEL:

- [@henrivalle](https://github.com/henrivalle): scikit-learn how-to guide ([#20](https://github.com/orridian/osel/pull/20)), paired sample counts in `osel compare` ([#21](https://github.com/orridian/osel/pull/21)), a clearer YAML tab error ([#32](https://github.com/orridian/osel/pull/32))
- [@MudassarGill](https://github.com/MudassarGill): "Add OSEL to an existing project" guide ([#31](https://github.com/orridian/osel/pull/31))
- [@shengwen0928](https://github.com/shengwen0928): Markdown output for `osel report` ([#33](https://github.com/orridian/osel/pull/33))
- [@Beehtrix](https://github.com/Beehtrix): installation, PowerShell and prediction-id docs ([#58](https://github.com/orridian/osel/pull/58), [#59](https://github.com/orridian/osel/pull/59), [#60](https://github.com/orridian/osel/pull/60)), BigCodeBench in the leaderboard audit ([#167](https://github.com/orridian/osel/pull/167))
- [@suirindo](https://github.com/suirindo): tests that the quickstart output in the docs is real ([#57](https://github.com/orridian/osel/pull/57))
- [@Iamgs05](https://github.com/Iamgs05): GitLab CI example ([#61](https://github.com/orridian/osel/pull/61))
- [@lumen482](https://github.com/lumen482): dataset identity tests, `run list --json`, `eval run --quiet`, `regex_match` ([#56](https://github.com/orridian/osel/pull/56), [#63](https://github.com/orridian/osel/pull/63), [#64](https://github.com/orridian/osel/pull/64), [#66](https://github.com/orridian/osel/pull/66)), run names and dates in `run list` ([#67](https://github.com/orridian/osel/pull/67))
- [@takaokensei](https://github.com/takaokensei): CSV reports ([#108](https://github.com/orridian/osel/pull/108)), built-in metrics in the config docs ([#154](https://github.com/orridian/osel/pull/154))
- [@olaf6630](https://github.com/olaf6630): lm-eval regression check in GitHub Actions ([#112](https://github.com/orridian/osel/pull/112))
- [@prascli](https://github.com/prascli): a warning when both sides are the same run ([#109](https://github.com/orridian/osel/pull/109))
- [@neelmali182](https://github.com/neelmali182): Holm correction in `osel check` ([#94](https://github.com/orridian/osel/pull/94))
- [@zakehowell](https://github.com/zakehowell): consistent handling of unreadable runs in `run list` ([#168](https://github.com/orridian/osel/pull/168))

## Help wanted

osel is small and young, so a single PR makes a visible difference. Open work, sorted by how much context it needs:

- **First contribution (an hour or two):** [good first issues](https://github.com/orridian/osel/issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22): each one names the files to change and when it is done.
- **Research:** [add a benchmark to the leaderboard audit](https://github.com/orridian/osel/issues?q=is%3Aissue+is%3Aopen+label%3Aresearch). Your result lands in a public table.
- **Integrations:** [an importer for Inspect AI and other tools](https://github.com/orridian/osel/issues?q=is%3Aissue+is%3Aopen+label%3Aintegration).
- **Statistics:** [repeated runs in `osel check`](https://github.com/orridian/osel/issues/78).

Comment on an issue to claim it. **Every PR gets a first review within 48 hours.** Docs, examples and bug reports count as contributions too; see [CONTRIBUTING.md](CONTRIBUTING.md).

## Privacy

`osel` has **no telemetry** and makes no network requests. See [policies/telemetry.md](policies/telemetry.md).

## License

MIT. See [LICENSE](LICENSE). One exception: the [MathArena result tables](https://github.com/orridian/osel/tree/main/research/leaderboard-audit/results-matharena) are CC BY-NC-SA 4.0.
