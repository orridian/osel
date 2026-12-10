# Assumptions behind OSEL's intervals and regression gate

Each assumption is stated with what breaks if it fails. None is checked by the code unless noted.

1. **Examples are i.i.d. draws from the population of interest.** The bootstrap resamples single examples. Clustering (several prompts per document, templated variants, multi-turn items from one conversation, near-duplicates) makes intervals too narrow.
2. **The dataset is fixed and identical across runs.** Checked: `dataset.identity` must match, or compare refuses.
3. **The metric is identical across runs.** Checked: metric `version` and `higher_is_better` must match.
4. **One run per system represents the system.** Randomness inside the system (sampling temperature, nondeterministic kernels, API drift) is not modelled. The interval reflects example sampling only.
5. **Scores are finite real numbers.** Checked at scoring time (`check_score`). **Not** re-checked when a run record is loaded from disk (see limitations, finding F1).
6. **Pairing by example ID is meaningful.** The same ID must denote the same input in both runs; this is implied by dataset identity but IDs themselves are trusted.
7. **Missing examples are ignorable for the mean.** Means and paired differences use scored examples only; failures are handled by a separate count rule. If failures correlate with difficulty, the means are biased; the count rule is the safeguard.
8. **The sampling distribution of the mean (difference) is close enough to its bootstrap estimate** for the percentile method to give near-nominal coverage. Reasonable for moderate n and non-degenerate scores; poor for small n, discrete metrics with few discordant pairs, and heavy tails.
9. **One pre-chosen primary metric.** Intervals are per metric with no multiplicity adjustment.
10. **The seed is not chosen after looking at results.** Bounds vary slightly with seed; picking the seed that "passes" invalidates the gate.
