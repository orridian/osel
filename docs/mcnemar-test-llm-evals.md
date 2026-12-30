---
title: "McNemar test for LLM evals: is model B really better than model A?"
description: "How to compare two models or prompts on the same questions with McNemar's exact test: a worked example, when it applies, and the mistakes to avoid."
---

# McNemar's test for LLM evals

Two models answered the same questions. One scores higher. McNemar's test asks whether that difference is larger than chance would give, and it only needs two numbers:

- **b**: questions the old model got right and the new one got wrong
- **c**: questions the old model got wrong and the new one got right

Questions where both were right, or both were wrong, say nothing about which model is better, so the test ignores them.

Have the four counts already? The [McNemar test calculator](calculator.md) runs in your browser.

## A worked example

On 120 simulated questions, the score falls from 77.5% to 73.3%. Question by question, 9 got worse and 4 got better.

If the two versions were equally good, each of those 13 changed questions would be a coin flip. The exact p-value is the chance of a split at least as uneven as 9 to 4 in 13 flips:

```python
from math import comb

b, c = 9, 4
n = b + c
p = min(1.0, 2 * sum(comb(n, k) for k in range(min(b, c) + 1)) / 2**n)
print(round(p, 4))  # 0.2668
```

A split like this happens about 27% of the time by luck alone. This data does not show that the new version is worse. It does not show that both are equal, either.

## With osel

osel matches the questions by ID, counts the flips and adds a confidence interval for the size of the change. The files are in [`examples/compare-scores`](https://github.com/orridian/osel/tree/main/examples/compare-scores):

```bash
osel import scores old.csv -o old.json
osel import scores new.csv -o new.json
osel compare old.json new.json --paired-method auto
```

```text
  metric            baseline   current     delta      n             paired 95% CI  result
  score               0.7750    0.7333   -0.0417    120         [-0.1038, 0.0197]  DEGRADED (CI includes 0)
  score: effect size d_z = -0.127
```

Results from [promptfoo](howto-promptfoo.md), [lm-evaluation-harness](howto-lm-eval.md), [DeepEval](howto-deepeval.md) and [lighteval](howto-lighteval.md) can be imported directly.

## How many flips do you need?

With the usual 5% limit, at least **6** questions must change, and if only 6 change, all must go the same way: 2 × 0.5⁶ = 0.031. With 5 it is 0.0625, whatever the size of the test set. To plan the number of questions, see [power](power.md).

## Common mistakes

- **Comparing two separate confidence intervals.** Overlapping intervals do not mean that the difference is noise. Both models saw the same questions, and a paired test uses that.
- **Counting repeated runs as new questions.** Ten answers to one question are not ten questions. Average them first, or use `osel compare-repeated`.
- **Using it for scores that are not 0 or 1.** For partial scores, use a paired interval instead. osel chooses it for you.
- **Testing many models and reporting the best p-value.** Some will look significant by luck. See [statistics](statistics.md).
- **Reading p > 0.05 as "no difference".** Look at the interval: it shows which changes are still possible.
