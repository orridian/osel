---
layout: ../../layouts/Post.astro
title: "Comparing two models on the same test set? Pair the examples"
date: "2026-12-10"
summary: "Two models' confidence intervals overlap, yet the paired interval excludes zero. Why comparing per-example differences is the right test when both models see the same examples."
---

A common way to compare two models: compute each model's accuracy with a confidence interval, and
call the difference real if the intervals don't overlap. When both models answered **the same
questions**, that test throws away information. This article shows what a paired comparison adds,
using two synthetic models on 240 questions.

> **About the data.** The data is synthetic, from OSEL's
> [model-comparison demo](https://github.com/orridian/osel/tree/main/examples/reference/model-comparison) (seeded,
> standard-library generator). Each answer is exact, partially right or wrong, and the two
> "models" tend to succeed and fail on the same questions. It says nothing about any real model.

## Setup

```bash
git clone https://github.com/orridian/osel.git && cd osel
pip install -e .        # Markdown reports and the n column are newer than the 0.1.0a1 release
cd examples/reference/model-comparison
osel eval run model_a.yaml -o a.json
osel eval run model_b.yaml -o b.json
```

Pick your primary metric **before** looking: here `exact_match`. `token_f1` (partial credit) is
supporting evidence.

## The unpaired view

`osel report RUN --format markdown` prints each run's means and 95% bootstrap intervals:

| run | metric | mean | 95% CI |
|---|---|---:|---:|
| model A | exact_match | 0.5167 | [0.4500, 0.5751] |
| model B | exact_match | 0.6417 | [0.5833, 0.7042] |
| model A | token_f1 | 0.7533 | [0.7042, 0.7984] |
| model B | token_f1 | 0.8317 | [0.7942, 0.8675] |

For `token_f1` the intervals overlap (A reaches 0.7984; B starts at 0.7942). The overlap rule
would say "can't tell".

## The paired view

```bash
osel compare a.json b.json
```

```text
  metric            baseline   current     delta      n             paired 95% CI  result
  exact_match         0.5167    0.6417   +0.1250    240          [0.0750, 0.1792]  IMPROVED
  token_f1            0.7533    0.8317   +0.0783    240          [0.0416, 0.1225]  IMPROVED

  warnings:
    - 2 metrics compared, each at 95% confidence: if nothing really changed, the chance that at least one interval excludes 0 by noise alone is about 9.8% (if metrics were independent; up to 10.0% otherwise). Decide on one primary metric in advance.
```

Both paired intervals exclude zero, including `token_f1`, whose separate intervals overlapped.

## Why pairing helps

Some questions are hard for both models and some are easy for both. Each run's own interval
includes that question-to-question variation. When you look at the *difference on each question*
(B minus A), the shared difficulty cancels out. What's left is the variation in how the models
*disagree*, which is smaller. OSEL bootstraps the mean of those per-question differences:
resample questions with replacement, recompute the mean difference, repeat 1,000 times (seeded),
take the 2.5th and 97.5th percentiles.

Pairing needs the same examples in both runs. OSEL matches by example `id` (`n` is the number
matched) and refuses to compare runs whose dataset hash differs.

## Writing it up

For a pull request or issue, paste the `osel compare` table and each run's Markdown report:

```markdown
| metric | mean | 95% CI | n | errors |
| --- | ---: | ---: | ---: | ---: |
| exact_match | 0.6417 | [0.5833, 0.7042] | 240 | 0 |
| token_f1 | 0.8317 | [0.7942, 0.8675] | 240 | 0 |
```

(That is the table from `osel report b.json --format markdown`; the report also has a heading
with the run ID and a line with the dataset hash.) Say which metric was primary, and that you
chose it in advance.

## Assumptions and limitations

- The interval describes **these 240 questions**. It says nothing about inputs unlike them.
- Examples are assumed independent. Near-duplicates make intervals too narrow.
- One run per model ignores sampling randomness inside each model.
- Comparing several metrics raises the chance that one "wins" by noise; OSEL warns but does not
  correct the intervals.
- A paired interval that includes zero means "this data can't tell", not "no difference".

More: [Tutorial: did your model improve?](https://orridian.github.io/osel/docs/tutorial-paired-ci/) (a second worked example where
the separate intervals overlap), [Comparing runs & statistics](https://orridian.github.io/osel/docs/statistics/), [CLI reference](https://orridian.github.io/osel/docs/cli/).

## Feedback

Do you compare models with paired tests today? What would make this output easier to put in front
of your team? Share it in [GitHub Discussions](https://github.com/orridian/osel/discussions).

*Next: part 3, making evaluation runs reproducible enough to compare at all.*
