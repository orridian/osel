# Participant guide: Reproducible AI Evaluation with Python and OSEL

You'll evaluate three versions of a (pretend) sentiment model on 40 product reviews, compare them, decide which
differences are real, and turn the decision into a CI check. Every number you see should match
[solutions/README.md](solutions/README.md) exactly, except run IDs and timestamps.

## Setup (before the workshop, about 10 minutes)

You need Python 3.10 or newer and git.

```bash
git clone https://github.com/orridian/osel.git
cd osel
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install .
osel --version
```

You should see `osel 0.1.0a1` (or newer). If not, see [troubleshooting](troubleshooting.md). Install from this source checkout as shown, not an older release: the exercises rely on output (the `n` column in `compare`) that the `v0.1.0a1` tag does not have.

Then go to the starter folder. All commands below are run from here:

```bash
cd programs/workshop/starter
```

> **Safety note.** osel runs locally and sends nothing anywhere. A config can also name Python code to run
> (`system:` or a custom metric), and osel runs it with *your* permissions. osel is **not a sandbox**. Today's
> configs only read prediction files.

## Exercise 1: Validate the dataset (10 min)

```bash
osel dataset validate reviews.jsonl
osel dataset validate reviews_broken.jsonl
```

1. Write down the first 12 characters of the identity of `reviews.jsonl`.
2. How many problems does the broken file have? Why would a misspelled field be dangerous if it were ignored?
3. Copy `reviews.jsonl` to `reviews_edit.jsonl`, change one label, and validate the copy. What happened to the identity?

## Exercise 2: Run an evaluation (12 min)

```bash
osel eval run config_v1.yaml --output baseline.json
```

1. What is v1's accuracy (`exact_match` mean), and what is its 95% interval?
2. Open `baseline.json`. Find the dataset identity, the seed and the osel version.
3. Run the same command again. What changed and what stayed the same?

## Exercise 3: Compare two runs (15 min)

```bash
osel eval run config_v2.yaml --output candidate_v2.json
osel compare baseline.json candidate_v2.json
python ../solutions/changed_examples.py baseline.json candidate_v2.json
```

1. Is v2 better or worse, by how much, and does the paired interval include 0?
2. Look up the "broken" ids in `reviews.jsonl`. What do they have in common?

## Exercise 4: How sure are we? (13 min)

```bash
osel eval run config_v3.yaml --output candidate_v3.json
osel compare baseline.json candidate_v3.json
python ../solutions/changed_examples.py baseline.json candidate_v3.json
```

1. The result says `IMPROVED (CI includes 0)`. Would you ship v3 because it's "better"? Why or why not?
2. How many examples did v3 fix, and how many did it break?
3. What would you need to tell a change this small apart from noise?

## Exercise 5: Gate it in CI (14 min)

```bash
osel check --baseline baseline.json --current candidate_v2.json
echo $?          # PowerShell: $LASTEXITCODE
osel check --baseline baseline.json --current candidate_v3.json
echo $?
osel check --baseline baseline.json --current candidate_v2.json --max-drop exact_match=0.2
echo $?
```

1. Which check fails, and with which exit code?
2. What does the third command show about choosing a threshold *after* seeing the result?
3. Stretch: run v2 against your edited `reviews_edit.jsonl` (copy `config_v2.yaml` and change `dataset:`), then
   `osel check` it against `baseline.json`. What happens, and why is that the right behaviour?
4. Stretch: read [solutions/osel-eval.yml](solutions/osel-eval.yml). Why does it use `pull_request` and no secrets?

## Exit codes

| Code | Meaning |
|---|---|
| 0 | OK / no regression beyond tolerance |
| 1 | Regression detected |
| 2 | Invalid input (missing file, invalid dataset, runs not comparable) |
| 3 | Internal error in osel. Please report it |

## Next steps

- Try osel on one of your own evaluations: [docs/howto-existing-project.md](../../docs/howto-existing-project.md).
- Add it to CI: [docs/ci-integration.md](../../docs/ci-integration.md).
- Tell us what got in the way: [feedback form](feedback-form.md), or the [tester program](../testers/quickstart.md).
- Contribute: [good first issues](../good-first-issues.md) and [CONTRIBUTING.md](../../CONTRIBUTING.md).
