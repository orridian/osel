# Leaderboard audit: how many adjacent ranks are actually resolved?

**Result.** Across 27 public benchmarks and 1,016 adjacent leaderboard pairs, **854 (84%) are not statistically resolved** at the 5% level by an exact paired test. On **14 of 27** benchmarks, the #1 model is not statistically distinguishable from #2. Some of these benchmarks share questions, so they are not 27 independent results; see [Overlapping benchmarks](#overlapping-benchmarks).

This does not mean the leaderboards are wrong. It means that, for most adjacent pairs, the published data cannot tell which of the two models is better. A rank difference alone is not evidence of a better model.

## Data

Per-question pass/fail results collected by the [eval-arena](https://github.com/all-the-noises/eval-arena) project (Sida I. Wang, *Measuring all the noises of LLM Evals*, arXiv 2512.21326), release [`data-12-25-25`](https://github.com/all-the-noises/eval-arena/releases/tag/data-12-25-25). The raw data is not redistributed here. Download it from that release and run the script.

The benchmarks include HumanEval(+), MBPP(+), SWE-bench (Verified, Lite, full test, bash-only, multimodal), LiveCodeBench, Terminal-Bench 2.0, DS-1000, MMLU, GSM8K, HellaSwag, ARC-Challenge, PIQA, SIQA, NQ, TriviaQA, AGIEval, SAFIM and CRUXEval.

## Method

For each benchmark:

1. Keep models whose scores are all 0 or 1. Fractional pass@1 averages are excluded, which drops some benchmarks entirely.
2. Restrict to questions that every kept model answered, so every comparison is on identical items.
3. Rank models by accuracy on those questions.
4. For each adjacent pair (rank *k* vs rank *k*+1), compare per question with osel's exact paired method (`osel.stats.paired_binary`): an exact McNemar test on the discordant questions and Newcombe's (1998, method 10) paired score interval. A pair is **resolved** if p < 0.05 and the interval excludes 0.
5. For comparison, a paired percentile bootstrap (2,000 resamples) is also run. It is sampled from the exact multinomial law of the resampled counts, which gives the same distribution as resampling rows.

No multiple-comparison correction is applied. A correction would make *more* pairs unresolved, so 84% is conservative.

## Results

[`results/summary.csv`](results/summary.csv) has one row per benchmark, and [`results/adjacent_pairs.csv`](results/adjacent_pairs.csv) has one row per adjacent pair, with discordant counts, p-value and interval.

| Benchmark | Questions | Models | Adjacent pairs unresolved | #1 vs #2 gap (pts) | #1 vs #2 p |
|---|---:|---:|---:|---:|---:|
| SWE-bench Verified | 500 | 131 | 126 / 130 | 1.40 | 0.46 |
| SWE-bench Lite | 300 | 84 | 82 / 83 | 0.33 | 1.00 |
| DS-1000 | 1000 | 105 | 103 / 104 | 0.30 | 0.90 |
| HumanEval | 164 | 49 | 48 / 48 | 1.22 | 0.85 |
| MBPP+ | 378 | 59 | 58 / 58 | 0.53 | 0.90 |
| Terminal-Bench 2.0 | 89 | 4 | 3 / 3 | 2.25 | 0.80 |
| GSM8K | 1319 | 37 | 24 / 36 | 1.36 | 0.25 |
| MMLU | 14042 | 36 | 15 / 35 | 2.43 | <0.001 |
| HellaSwag | 10042 | 36 | 18 / 35 | 1.85 | <0.001 |

All 27 benchmarks are in `summary.csv`.

Other findings:

- **Large gaps can still be noise on small benchmarks.** The largest unresolved gap is 9.0 points: on Terminal-Bench 2.0 (89 tasks), the two systems split 23 vs 15 discordant tasks, p = 0.26. On HumanEval (164 problems), a 7.3-point gap is unresolved (29 vs 17 flips, p = 0.10). Fifty unresolved pairs have gaps of at least 2 points.
- **What matters is the number of discordant questions, not the size of the benchmark.** At the top of SWE-bench Verified, models 1 and 2 (78.8% vs 77.4%) disagree on only 65 of 500 tasks, split 36 vs 29.
- **The bootstrap and the exact test mostly agree at this scale.** At leaderboard sizes the bootstrap is only slightly liberal: 5 of 1,016 pairs are resolved by the bootstrap but not by the exact test, all with p between 0.05 and 0.07. The gap between the methods is much larger on small eval sets; see [the coverage notes](../../docs/statistics.md).

## Limitations

- Each model is one run. Run-to-run (prediction) noise is not included, so real uncertainty is **larger** than shown (see Wang, arXiv 2512.21326).
- Questions are treated as independent. Clustered items, such as several questions from one repository, would widen intervals further.
- Restricting to commonly answered questions and to binary scores changes some leaderboards from their published form. Ranks here are ranks *on that subset*.
- "Unresolved" is not "equal". It means the data cannot distinguish the pair at this level.

## Overlapping benchmarks

**Family rule.** Two benchmarks that share at least one question id are in the same family, directly or through a third benchmark. The 27 benchmarks form 19 families, four of them with more than one benchmark:

| Family | Shared questions | #1 tied |
|---|---|---:|
| humaneval, humaneval+, humaneval_hf | the same 164 | 3 of 3 |
| mbpp, mbpp+ | the same 378 | 1 of 2 |
| lcb_codegen_v5, lcb_codegen_v6, lcb_codegen_v6_080124 | v6 contains all of both others | 0 of 3 |
| swebench-test, swebench-verified, swebench-bash-only, swebench-lite | test contains all of the others; verified and bash-only are the same 500 | 3 of 4 |

**Sensitivity check.** Each family counts once, scored by the share of its benchmarks where #1 is tied. #1 is then tied on 9.25 of 19 (49%), against 14 of 27 (52%). At least one benchmark is tied in 10 of 19 families, and every benchmark is tied in 8 of 19. The rule was fixed before this figure was computed, but after the results for each benchmark were public.

The rule looks only at question ids. SWE-bench Multimodal shares no ids with the other SWE-bench sets, so it stays separate. The two CRUXEval sets use different ids for the same 800 functions, so this rule keeps them separate; merging them gives 9.25 of 18 (51%). Families can also share models: 29 models appear in all 10 `_hf` benchmarks. The 84% of adjacent pairs has the same overlap and was not recomputed per family.

## Reproduce

```bash
pip install osel
gh release download data-12-25-25 -R all-the-noises/eval-arena -p data.tar.gz
tar xzf data.tar.gz
python research/leaderboard-audit/audit.py data results
```

The run is deterministic (seeded bootstrap) and takes about 2–3 minutes in pure Python.

## Tied with #1

`tied_groups.py DATA_DIR results docs/leaderboard-ties.md` compares each benchmark's #1 with every other model (same filters and the same exact test) and writes `results/tied_with_top.csv` and the docs page [Leaderboard ties](../../docs/leaderboard-ties.md). On 14 of 27 benchmarks, #1 is statistically tied with at least one other model. By family, see [Overlapping benchmarks](#overlapping-benchmarks).

Related work, read 2026-12-23: [The Leaderboard Lottery](https://icml.cc/virtual/2026/80012) (Jain, ICML 2026 Hypothesis Testing Workshop; abstract only) and [Liu et al.](https://arxiv.org/abs/2609.17394) (arXiv 2609.17394, abstract and section 5). The docs page says what each one found.
