---
title: "Bootstrap confidence intervals on a small LLM eval: can you trust them?"
description: "With 20 pass/fail tests, a 95% bootstrap interval can contain the true pass rate only 64% of the time. When it fails, why, and what to use instead."
---

# Can you bootstrap a small eval?

**For pass/fail tests, usually not.** The usual percentile bootstrap gives an interval that is too
narrow, and the closer the pass rate is to 100%, the more tests it needs: more than 50 at 95%, and
more than 100 at 98%. For pass/fail results, the Wilson interval stays much closer to 95% on small
sets, and it is just as easy to use.

For graded scores, such as 0 to 5 from a judge, osel uses the bootstrap and warns below 30 questions.
Treat 30 as a rule of thumb, not a guarantee. If almost every score is the same, such as mostly 5 out
of 5, the bootstrap can fail in the same way as for pass/fail.

## The clearest failure: every test passed

Your model passes 20 of 20 tests. The bootstrap draws new sets of 20 from your results, but every
result is a pass, so every new set scores 100%. The interval is 100% to 100%, as if you were certain.

The Wilson interval for the same result is 83.9% to 100%. A model that really fails 1 test in 10
still passes 20 of 20 about 12% of the time.

| Passed | Bootstrap 95% interval | Wilson 95% interval |
|---:|---|---|
| 10 of 10 | 100% to 100% | 72.2% to 100% |
| 20 of 20 | 100% to 100% | 83.9% to 100% |
| 19 of 20 | 85% to 100% | 76.4% to 99.1% |
| 18 of 20 | 75% to 100% | 69.9% to 97.2% |

## How often is it wrong?

A 95% interval should contain the true pass rate 95% of the time. These values are exact, not
simulated:

| Tests | True rate 80%: bootstrap | Wilson | True rate 95%: bootstrap | Wilson |
|---:|---:|---:|---:|---:|
| 10 | 89% | 97% | **40%** | 91% |
| 20 | 92% | 96% | **64%** | 92% |
| 30 | 95% | 96% | **78%** | 94% |
| 50 | 94% | 95% | 91% | 96% |
| 100 | 96% | 94% | 96% | 97% |

At 80% the bootstrap is nearly right from 20 tests. At 95% it needs more than 50, because a small set
often contains no failure at all, and the bootstrap can't imagine what it has not seen.

## Comparing two versions

The same thing happens to the difference between two versions. Say 4 of 20 tests go from fail to
pass and none go the other way, from 14 to 18 passes:

| Method | Result |
|---|---|
| Paired bootstrap | +5 to +40 points |
| Newcombe paired interval | -1.0 to +40.7 points |
| Exact McNemar test | p = 0.125 |

The bootstrap says the new version is better. The other two say that 4 changed tests are not enough
to tell. With the 5% limit, McNemar's test needs at least
[6 changes, all in the same direction](mcnemar-test-llm-evals.md#how-many-flips-do-you-need).

## What to use

| Your scores | One version | Two versions, same tests |
|---|---|---|
| Pass/fail | Wilson interval | Newcombe interval and McNemar's exact test |
| Graded, 30 tests or more, scores spread out | Bootstrap | Paired bootstrap |
| Graded, fewer than 30 | Show every score | Show every difference, and add tests |

More bootstrap samples don't help. Going from 1,000 to 100,000 makes the interval steadier, not wider:
the missing information is in the tests you did not write.

## With osel

osel compares two files of scores, matched by test ID. For pass/fail scores, use the
Newcombe interval and McNemar's test with `--paired-method auto`:

```bash
pip install "osel==0.1.0a8"
osel import scores old.csv -o old.json
osel import scores new.csv -o new.json
osel compare old.json new.json --paired-method auto
```

For one run, osel's text summary shows the Wilson interval for pass/fail scores in versions after
0.1.0a8. See [Wilson intervals](statistics.md#wilson-intervals-for-single-run-pass-rates).

For two runs, the default is still the bootstrap, and osel warns when it is used on pass/fail scores or on fewer
than 30 tests. [Compare two files of scores](compare-scores.md) shows the file format. No files, only
counts? Use the [calculator](calculator.md).

??? note "Reproduce the numbers"

    ```python
    from math import comb
    from osel.stats import mcnemar_exact, newcombe_paired_interval, wilson


    def binomial(n, p):
        return [comb(n, k) * p**k * (1 - p) ** (n - k) for k in range(n + 1)]


    def bootstrap(k, n):
        """The interval that a percentile bootstrap approaches with unlimited resamples."""
        total, low, high = 0.0, None, None
        for i, chance in enumerate(binomial(n, k / n)):
            total += chance
            if low is None and total >= 0.025:
                low = i / n
            if high is None and total >= 0.975 - 1e-12:
                high = i / n
        return low, high


    for true_rate in (0.80, 0.95):
        for n in (10, 20, 30, 50, 100):
            hit = {"bootstrap": 0.0, "wilson": 0.0}
            for k, chance in enumerate(binomial(n, true_rate)):
                low, high = bootstrap(k, n)
                hit["bootstrap"] += chance * (low - 1e-9 <= true_rate <= high + 1e-9)
                w = wilson(k, n)
                hit["wilson"] += chance * (w.low <= true_rate <= w.high)
            print(true_rate, n, {name: f"{value:.0%}" for name, value in hit.items()})

    print(newcombe_paired_interval(14, 0, 4, 2), mcnemar_exact(0, 4))
    ```

## Limits of this page

- All of these methods assume that the tests are independent. Ten questions about one document are
  closer to one test than to ten.
- They describe tests like the ones you have. No interval covers cases that your set leaves out.
- One run per version does not show how much the model varies between runs. See
  [flaky evals](flaky-evals.md).
