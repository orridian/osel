---
layout: ../../layouts/Post.astro
title: "osel 0.1.0a1: first public alpha, and our first outside contributor"
date: "2026-11-29"
summary: "osel is on PyPI as an alpha. What it does, what it doesn't, a first contribution from outside the project, and what we're asking testers for."
---

**osel 0.1.0a1** is out: the first public alpha of a small command-line tool and Python library for evaluation results you can reproduce, compare and gate in CI. It's on PyPI:

```bash
pip install --pre osel
```

(`--pre` is needed because it's an alpha.)

## What it does

You define an evaluation: a dataset, plus either a predictions file or a Python function, plus metrics. osel runs it and saves a run record with the dataset's content hash, the config (secrets redacted), metric versions, environment and git commit. You can then:

- **compare** two runs with *paired* confidence intervals. osel refuses the comparison if the dataset or a metric changed;
- **check** for regressions in CI with explicit thresholds, including examples that newly fail.

New to the idea? The tutorial [Did your model actually improve?](https://orridian.github.io/osel/docs/tutorial-paired-ci/) shows, with real output, a case where two overlapping confidence intervals say "can't tell" while the paired comparison clearly says "improved."

## Our first outside contributor

Within a few days of launch, [@henrivalle](https://github.com/henrivalle) picked up two of our good-first-issues. One added a [guide to evaluating a scikit-learn classifier](https://orridian.github.io/osel/docs/howto-sklearn/), and the other made `osel compare` show how many examples each comparison is based on. Both are merged. Thank you, Henrique!

More [good first issues](https://github.com/orridian/osel/issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22) are open, each with the relevant files and a definition of done.

## Since the release

After launch we audited the statistics and fixed a real problem: with very few examples, a zero-width interval could be reported as statistically meaningful. osel now says when an interval is not informative, and warns about small samples and about checking many metrics at once. These fixes are on `main` and will ship in the next alpha.

## What it is not (yet)

It's an alpha: file formats may change, and there's no hosted service, no accounts and no telemetry. Configs can run Python code and there is **no sandbox**, so only run configs you trust. The full list is in [Known limitations](https://orridian.github.io/osel/docs/known-limitations/).

## We're looking for testers

If you evaluate models, prompts or pipelines with scripts, we'd value 20 minutes of your time. Follow the [independent testing guide](https://github.com/orridian/osel/blob/main/programs/independent-testing.md) **without asking us for help**, and tell us where it got in the way, using the "Alpha feedback" issue form or [Discussions](https://github.com/orridian/osel/discussions).

We'll report what we learn, including what didn't work.
