---
title: "Compare two Ragas experiments: is the improvement real?"
description: "Compare two Ragas experiment CSV files question by question, with an exact paired interval and McNemar test. Also covers evaluate() results and questions missing after an error."
---

# Compare two Ragas experiments

[Ragas](https://github.com/vibrantlabsai/ragas) saves each experiment as a CSV file with one row per
question. Comparing the two pass rates tells you which run scored higher. It doesn't tell you
whether the gap is bigger than luck. osel reads the same two files, matches the
questions and shows how large the difference could be, given how few questions you have.

Nothing is re-scored: osel uses the scores Ragas saved. This page was tested with Ragas 0.4.4 and
osel 0.1.0a8, on made-up answers.

## Quickest: in the browser

If your metric is `pass`/`fail`, drop the two CSV files on
[Compare two result files](compare-files.md) and choose the id and score columns. There is nothing to
install, and the files stay in your browser.

## 1. Give every question an id

Put an `id` column in your dataset and return it from the experiment. `{**row, ...}` does that:

```python
import asyncio
from ragas import experiment

@experiment()
async def run_experiment(row, prompt):
    response = await my_app(row["question"], prompt)
    result = await correct.ascore(response=response, expected=row["expected"])
    return {**row, "response": response, "correct": result.value}

async def main():
    await run_experiment.arun(dataset, name="old_prompt", prompt=OLD)
    await run_experiment.arun(dataset, name="new_prompt", prompt=NEW)

asyncio.run(main())
```

Here `dataset`, `OLD`, `NEW`, your application `my_app` and your Ragas metric `correct` are yours to
define. With the `local/csv` backend this writes `old_prompt.csv` and `new_prompt.csv` to the
`experiments/` folder under your dataset's `root_dir`.

**Don't line the two files up by row number.** Ragas writes rows in the order the questions finish, so
row 5 can be a different question in each file. osel matches rows by id.

## 2. Import both files

```bash
pip install osel
osel import scores experiments/old_prompt.csv --score correct -o old.json
osel import scores experiments/new_prompt.csv --score correct -o new.json
```

`pass` and `fail` are read as 1 and 0. Numbers are kept as they are. If your id column has another
name, add `--id NAME`. A metric with other labels, such as `good`/`ok`/`bad`, has to be turned into
numbers first.

## 3. Compare

```bash
osel compare old.json new.json --paired-method auto
```

In our made-up example the pass rate goes from 70% to 80% on 40 questions (output shortened):

```text
  metric            baseline   current     delta      n             paired 95% CI  result
  correct             0.7000    0.8000   +0.1000     40         [-0.0947, 0.2856]  IMPROVED (CI includes 0)
  correct: exact paired interval (Newcombe score); flips 6 worse, 10 better; McNemar exact p = 0.4545
```

`IMPROVED` only says that the score went up. `CI includes 0` says that these 40 questions can't rule
out no change: 10 answers got better and 6 got worse. [Too few questions?](bootstrap-small-evals.md)
explains what to do next.

## If a question failed with an error

When a question raises an error, Ragas prints `Warning: Task failed with error` and leaves that row
out of the CSV. The two averages may then cover different questions, and nothing in the file says so.

If the two files hold different ids, osel stops:

```text
error: runs are not comparable
  - dataset changed: ...
```

If the same question is missing from both files, osel can't tell, so compare the row count with your
dataset.

Run the failed questions again. Or keep the row with an empty score, by catching
errors from both your application and your metric. This replaces the three lines inside
`run_experiment`:

```python
    response, score = None, None
    try:
        response = await my_app(row["question"], prompt)
        result = await correct.ascore(response=response, expected=row["expected"])
        score = result.value
    except Exception as error:
        print(f"{row['id']}: {error!r}")
    return {**row, "response": response, "correct": score}
```

osel then compares the questions scored in both runs and warns you how many were left out. Look at
those before you trust the result. Leaving them out can bias it either way.

## Results from `evaluate()`

`evaluate()` returns a table with one column per metric. Save it, and use `user_input` as the id if
every question is different:

```python
result.to_pandas().to_csv("old_eval.csv", index=False)
# do the same for the new run, as new_eval.csv
```

```bash
osel import scores old_eval.csv --id user_input --score faithfulness -o old.json
osel import scores new_eval.csv --id user_input --score faithfulness -o new.json
osel compare old.json new.json
```

osel's run files then contain your question texts, since they are the ids. This covers `old.json`,
`new.json` and the copies osel saves in `.osel/runs/`, so check them before you share or commit them.
osel refuses repeated ids, and even a small change to a question's text makes it a different question.

Metrics such as faithfulness are graded from 0 to 1, so osel uses a paired bootstrap interval for
them. It is less reliable below 30 questions, or when almost every score is the same. A score that
Ragas could not compute is empty in the CSV, and osel counts it as unscored.

## Stop a regression in CI

```bash
osel check --baseline old.json --current new.json --paired-method auto --require-ci
```

This fails when the score drops and the paired interval excludes zero, or when the new run has more
unscored questions than the old one. It also fails if the metric is missing or nothing could be scored.
A pass means "no clear drop", not "nothing got worse". The check compares only the number of unscored
questions, not which ones.

## Good to know

- The interval covers luck in which questions you picked, if they are independent and typical of your
  use. It doesn't measure how much your app or an LLM judge varies between runs.
  [Flaky evals](flaky-evals.md) shows how to measure both together.
- Use `await metric.ascore(...)` inside an experiment, as above. In our test with Ragas 0.4.4, calling
  `.score()` there stopped responding on Python 3.14 and ended with an error on Python 3.13.
