# Architecture

![Your files go through reading and checking, scoring, the run record and the comparison to a report and an exit code. Results of other tools enter at the run record through the importers.](assets/architecture-light.svg#only-light)
![The same diagram for the dark theme.](assets/architecture-dark.svg#only-dark)

osel makes no network calls of its own. A config can name your own Python code, which osel runs with your permissions and without a sandbox.

The source of the diagram is `docs/diagrams/architecture.json`.

| Module | Responsibility |
|---|---|
| `schema.py` | Example schema v1 and record validation |
| `dataset.py` | JSON/JSONL loading, row errors, encoding, content identity |
| `metrics.py` | Metric protocol, built-ins, `module:attr` resolution, score validation |
| `config.py` | YAML/JSON config parsing and validation |
| `runner.py` | Predictions/system execution, safe per-example error capture, aggregation |
| `stats.py` | Mean, std, quantiles, bootstrap CI, paired differences |
| `record.py` | Run record schema, secret redaction, environment metadata, local store |
| `compare.py` | Compatibility checks, comparisons, regression detection |
| `repeated.py` | Comparison of several baseline runs with several current runs |
| `agreement.py` | Agreement between two raters, such as people and an LLM judge |
| `importers/` | Turn results of promptfoo, lm-evaluation-harness, DeepEval, lighteval or a score file into run records |
| `importers/_detect.py` | Recognise another tool's file given by mistake, and name the right import command |
| `errors.py` | Error types, each with its exit code |
| `_jsonio.py` | Read untrusted JSON safely |
| `_outputs.py` | Guard for commands that write to a path the user chose |
| `report.py` | Terminal and JSON rendering |
| `report_html.py` | Self-contained HTML report of a comparison |
| `cli.py` | Commands, argument parsing, exit codes |

## Decisions (see the decision log)

- **Local files only.** No database or server. SQLite will be considered only if structured querying becomes necessary.
- **argparse, not Typer.** Zero extra dependencies; help output is good enough.
- **Dataclasses, not Pydantic.** The schemas are small; this avoids a heavy dependency.
- **Single runtime dependency** (PyYAML).
- **Telemetry:** none.
