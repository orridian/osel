# Tester quickstart (about 20–30 minutes)

Thank you for testing osel. It's an alpha. **Where you get stuck is the most useful thing you can tell us**, so
please don't ask for help mid-test. Write down what happened instead and keep going if you can.

Before you start, open the [first-use checklist](first-use-checklist.md) and note the time.

## Safety first (1 minute)

- osel runs on your machine. It sends nothing anywhere: no account, no telemetry.
- An osel config can name Python code to run, and osel runs it **with your permissions**. osel is **not a
  sandbox**. In this test you only run configs from the osel repository.
- Don't put secrets, API keys or private data in anything you send us.

## 1. Install (note the time)

You need Python 3.10–3.13 and git.

```bash
git clone https://github.com/orridian/osel.git
cd osel
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install .
osel --version
```

Expected: `osel 0.1.0a1` (or newer). If `osel` isn't found, try `python -m osel --version` and write that down.

## 2. First evaluation (note the time you see a result)

```bash
cd examples/quickstart
osel dataset validate data.jsonl
osel eval run config.yaml --output baseline.json
```

Expected first line: `VALID: data.jsonl: 10 examples, identity sha256:d989320b...`. The run prints a table and
ends with `Also written to baseline.json`.

## 3. Compare and gate

```bash
osel eval run config_v2.yaml --output current.json
osel compare baseline.json current.json
osel check --baseline baseline.json --current current.json
echo $?          # PowerShell: $LASTEXITCODE
```

Expected: `compare` shows `exact_match` going from 0.8000 to 0.6000 with `DEGRADED (CI includes 0)`; `check`
exits 1. Before reading the [docs](../../docs/quickstart.md), write one sentence on what you think
"CI includes 0" means. There's no wrong answer: we're testing the output, not you.

## 4. Optional: your own data (10 minutes)

Save some predictions from any model or prompt you work with as `{"id": ..., "output": ...}` lines and evaluate
them ([how-to](../../docs/howto-existing-project.md)). Stop whenever it gets frustrating, but note where.
Don't send us the data.

## 5. Tell us

Use the [feedback form](feedback-form.md). For a reproducible bug, use the
[bug report template](bug-report-template.md). Security problems go **only** to
[private vulnerability reporting](https://github.com/orridian/osel/security/advisories/new).
