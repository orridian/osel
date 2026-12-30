---
title: "Flaky LLM evals in CI: why the score drops when nothing changed"
description: "An unchanged prompt can score lower on 40% of runs. How to measure the noise of an LLM eval, and how to stop CI from failing on it."
---

# My eval fails in CI, but nothing changed

**A model can answer the same question differently each time, so the score moves by itself.** A check
that fails whenever the score is lower than last time will fail often, even if you changed nothing.

Take 50 tests: 38 always pass, 4 always fail, and 8 pass half of the time. Run the same prompt twice:

| The build fails when the second run is lower by | Chance, with no change at all |
|---|---:|
| 1 test or more (any drop) | 40% |
| 2 tests or more (4 points) | 23% |
| 3 tests or more (6 points) | 11% |
| 4 tests or more (8 points) | 4% |

A wider allowed drop makes the build quieter, but it also hides real problems of that size.

## 1. Measure the noise first

Run the version you have twice, with caching off, and compare the two runs with each other. Every test
that changed is noise, because nothing else did.

```bash
osel import scores run1.csv -o run1.json
osel import scores run2.csv -o run2.json
osel compare run1.json run2.json --paired-method auto
```

Look at the number of flips, not only at the score. If 4 tests broke and 4 others were fixed, the score is
the same, but at least 8 tests are unstable. Two runs miss some of them: a test that passes half of the
time gives the same result twice in half of the cases. Files from [promptfoo](howto-promptfoo.md),
[DeepEval](howto-deepeval.md) and [lm-evaluation-harness](howto-lm-eval.md) can be imported too.

## 2. Remove the noise you can

- **Read the unstable tests.** Many are unclear questions, or a check that is too strict about wording.
- **Separate errors from wrong answers.** A timeout is not a bad answer. Retry it or stop the job.
- **Fix the model version** and the judge's version, if your provider allows it.
- **Temperature 0 helps, but does not promise equal answers.** Measure it with step 1.
- **Don't retry until it passes.** That hides a test that has become worse.

## 3. Compare test by test, not by total

Ask whether more tests broke than were fixed, and by more than luck would give:

```bash
osel check --baseline baseline.json --current current.json --require-ci --paired-method auto
```

For the score, this fails only when it drops **and** the 95% interval of the drop excludes 0. It also
fails if a metric is missing or more tests end in errors. In the example above, the score check fails on less than 1% of unchanged runs, instead of 40%. For a complete workflow, see
[promptfoo in CI](promptfoo-ci.md).

**The price:** a small set can only show large drops. A pass means "no clear drop", not "nothing got
worse". `osel power --questions 50 --disagreement 0.2` shows how large a change your set can detect if 20% of
the tests give a different result. Replace 0.2 with your own estimate. If only 8% differ, 50 tests can't
reliably detect any change.
Keep tests that must never fail, such as safety tests, in a separate job that stops on any failure.

## 4. If it is close, repeat both versions

With 8 unstable tests out of 50, the difference between two runs varies by about 4 points (one standard
deviation). Averaging more runs of each version reduces that part of the noise:

| Runs of each version | Noise from the model |
|---:|---:|
| 1 | 4.0 points |
| 3 | 2.3 points |
| 5 | 1.8 points |
| 10 | 1.3 points |

```bash
osel compare-repeated --baseline old1.json old2.json old3.json --current new1.json new2.json new3.json
```

The output shows how much of the uncertainty comes from the runs and how much from having few tests. If
most of it comes from the tests, more runs won't help: [add tests](power.md) instead. Never count three
runs of 50 tests as 150 tests.

??? note "Reproduce the numbers"

    ```python
    from math import comb, sqrt
    from osel.stats import newcombe_paired_interval

    coin = [comb(8, k) / 2**8 for k in range(9)]  # how many of the 8 unstable tests pass
    for drop in (1, 2, 3, 4):
        chance = sum(coin[a] * coin[b] for a in range(9) for b in range(9) if a - b >= drop)
        print(f"lower by {drop} or more: {chance:.0%}")

    # The paired check. Each unstable test breaks, is fixed, or stays the same.
    fails = 0.0
    for broke in range(9):
        for fixed in range(9 - broke):
            for both in range(9 - broke - fixed):
                neither = 8 - broke - fixed - both
                ways = comb(8, broke) * comb(8 - broke, fixed) * comb(8 - broke - fixed, both)
                interval = newcombe_paired_interval(38 + both, broke, fixed, 4 + neither)
                fails += ways / 4**8 * (interval.high < 0)
    print(f"paired check fails: {fails:.1%}")

    for runs in (1, 3, 5, 10):
        print(runs, f"{100 * sqrt(2 * 8 * 0.25 / runs) / 50:.1f} points")
    ```

## Limits of this page

The 50 tests are an example, not a measurement of a real model. Your set may be steadier or much less
steady, which is why step 1 comes first. The table also assumes that tests vary independently. A bad day at
your provider can break many tests at once, and no comparison of two runs can tell that from a real drop.
