---
title: "Compare two CSV files of eval scores: is the difference real?"
description: "You have a score per question for two models or prompts, in CSV or JSONL. One short Python script tells you whether the difference is larger than the noise."
---

# Compare two files of scores from your own script

Your script already grades each question and writes a score. You have one file for the old version
and one for the new version, and the averages differ. This page tells you whether that difference
is larger than the noise. You do not need a dataset file, a config or a new grader.

## 1. Check your two files

One row per question, with an `id` and a `score`:

```text
id,score
q001,1
q002,1
q003,1
```

- Both files must contain the same questions with the same ids. The order does not matter.
- Write pass/fail as `1` and `0`. Any other number works too, such as a 0-1 judge score.
- JSON Lines works as well: `{"id": "q001", "score": 1}` on each line.

If your columns have other names, change `row["id"]` and `row["score"]` in the script below.

## 2. Save this script as `compare_scores.py`

```bash
pip install osel
```

```python
import csv
import json
import sys

import osel
from osel.report import render_comparison


class Score:
    """Use the score your script already wrote. Nothing is graded again."""

    name = "score"
    version = "1"
    higher_is_better = True  # False for an error, a cost or a latency

    def score(self, prediction, example):
        return float(prediction)


def load(path):
    scores = {}
    with open(path, newline="", encoding="utf-8-sig") as f:
        if path.endswith(".csv"):
            rows = list(csv.DictReader(f))
        else:
            rows = [json.loads(line) for line in f if line.strip()]
        for row in rows:
            if str(row["id"]) in scores:
                sys.exit(f"{path}: id {row['id']} appears twice")
            scores[str(row["id"])] = row["score"]
    return scores


def as_run(scores, name):
    examples = [{"id": i, "input": i} for i in scores]
    return osel.evaluate(examples, predictions=scores, metrics=["__main__:Score"], name=name)


old_path, new_path = sys.argv[1:3]
old, new = load(old_path), load(new_path)
if old.keys() != new.keys():
    sys.exit(f"these ids are in only one file: {sorted(old.keys() ^ new.keys())[:10]}")

old_run, new_run = as_run(old, old_path), as_run(new, new_path)
osel.save_run(old_run, "old_run.json")
osel.save_run(new_run, "new_run.json")
print(render_comparison(osel.compare_runs(old_run, new_run, paired_method="auto")))
```

## 3. Run it

```bash
python compare_scores.py old.csv new.csv
```

With the 120 invented pass/fail scores in
[`examples/compare-scores`](https://github.com/orridian/osel/tree/main/examples/compare-scores),
it prints a line naming the two runs, then:

```text
  metric            baseline   current     delta      n             paired 95% CI  result
  score               0.7750    0.7333   -0.0417    120         [-0.1038, 0.0197]  DEGRADED (CI includes 0)
  score: exact paired interval (Newcombe score); flips 9 worse, 4 better; McNemar exact p = 0.2668
```

## 4. Read the answer

- **`delta`** is new minus old. Here the new version scores 4.2 points lower.
- **`paired 95% CI`** is the range of true differences that fits this data: from 10.4 points worse
  to 2.0 points better.
- **`CI includes 0`** means these questions cannot tell the two versions apart. It does not prove
  that they are equally good.
- **`flips 9 worse, 4 better`** counts the questions whose result changed. Only these carry
  information about which version is better.

If the interval does not include 0, the difference is larger than the noise from which questions
you happened to pick. If you tried ten variants and kept the best one, expect some of its lead to
be luck.

### Scores that are not 0 or 1

The same command works. osel then uses a bootstrap interval, and there are no flips to count:

```bash
python compare_scores.py old_judge.csv new_judge.csv
```

```text
  metric            baseline   current     delta      n             paired 95% CI  result
  score               0.6375    0.6508   +0.0133    120         [-0.0085, 0.0333]  IMPROVED (CI includes 0)
```

For an error, a cost or a latency, set `higher_is_better = False` so that a drop counts as an
improvement.

## If something goes wrong

| You see | What to do |
|---|---|
| `these ids are in only one file: [...]` | The two files cover different questions. Score both versions on the same ones |
| `id q001 appears twice` | You have several rows per question, for example repeated runs. Average them first, or keep one run |
| `failed examples 0 -> 1` in the output | A score was empty or not a number, for example `True` or `pass` in a CSV. Write `1` and `0` |
| `KeyError: 'score'` | Your column has another name. Change it in `load` |

## Next steps

The script also saves `old_run.json` and `new_run.json`, which the `osel` command can read.

- **Would more questions help?** `osel power --from-runs old_run.json new_run.json` prints, for
  the files above:

    ```text
    With 120 questions and 10.8% disagreement, the exact McNemar test detects a gap of 8.5 points or more with 80% power (alpha=0.05). Smaller true gaps will often look like ties.
    (Estimated from runs: metric score, 13 of 120 questions differ; observed gap -4.2 points.)
    ```

    This works for pass/fail scores only. See [Power](power.md).

- **Fail a build when the new version is worse.** `osel check --baseline old_run.json --current
  new_run.json --require-ci --paired-method auto` exits 1 only when the drop is larger than the
  noise. See [CI integration](ci-integration.md).
- **You can't add a dependency?** [Copy one file](vendor.md) with the same statistics.
