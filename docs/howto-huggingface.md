# Publish a result to Hugging Face

Hugging Face model repos can hold evaluation results as YAML files in a `.eval_results/` folder. The Hub shows them on the model page and on the benchmark's leaderboard. The [format](https://huggingface.co/docs/hub/eval-results) is marked "work in progress" by Hugging Face and may change; this page describes it as of 2026-12-22.

`osel export hf-eval-results` writes such a file from a run. It writes local files only: it does not upload anything and needs no token.

```bash
osel export hf-eval-results latest \
  --model my-org/my-model \
  --dataset openai/gsm8k --task gsm8k \
  --metric exact_match --scale percent \
  --notes "8-shot CoT, greedy decoding" \
  -o .eval_results/gsm8k.yaml --card uncertainty.md
```

The file looks like this:

```yaml
# Self-reported result for my-org/my-model, exported by osel. Not verified.
- dataset:
    id: openai/gsm8k
    task_id: gsm8k
  value: 62.5
  date: '2026-12-22T10:00:00Z'
  notes: 8-shot CoT, greedy decoding; 95% CI 47.50 to 77.50 (percentile bootstrap of the mean); n=40 scored examples; metric exact_match (0-100 scale); self-reported, osel 0.1.0a6
```

## What you must supply

A run does not know these, and osel does not guess them:

- `--model`: the model you evaluated. The format has no model field, because the file lives in the model's repo; osel uses it in the comment line and the card block.
- `--dataset` and `--task`: the benchmark's dataset id and a task `id` from the `eval.yaml` file in that dataset repo. Only registered benchmarks have a leaderboard. osel works offline, so it cannot check that they exist.
- `--scale`: `percent` multiplies a 0-1 score by 100, `as-is` leaves it alone. Hugging Face does not document a scale, and its own examples use both 20.90 and 0.412. What we observed on 2026-12-22 on four boards (GPQA, GSM8K, MMLU-Pro and HLE) is that all but one of 447 entries were above 1, which suggests a 0-100 scale there. That is an observation, not a rule, so look at your leaderboard first: a 0.62 on a 0-100 board reads as 0.62%.

It is also up to you that your metric, split and prompts match what the benchmark defines. If you ran a subset, say so in `--notes`.

## Where the uncertainty goes

The format has one `value` per result and no field for an interval, a standard error or a sample size. osel adds no fields of its own. Instead it writes them in two places:

1. **`notes`**, the format's free-text field.
2. **A Markdown block** for the model card (`README.md`), printed to the terminal or written with `--card FILE.md`. Paste it in yourself.

If every example has the same score, the bootstrap interval has zero width. That is not certainty, so osel writes "not informative (zero-width interval)" instead of the bounds.

The command prints all warnings stored in the run. Those that may undermine the score or its interval, for example that promptfoo tests may be repetitions rather than independent examples, also go into the notes and the card.

## What osel will not do

- **Claim verification.** The Hub's "verified" badge needs a `verifyToken` from an evaluation run on Hugging Face's infrastructure. osel never writes one, and marks each result as self-reported.
- **Hide failed examples.** osel's mean leaves out examples that could not be scored, so a run with failures is refused. `--allow-errors` exports it and states the count.
- **Invent a date.** `date` is filled in only when osel called your system itself. For imported results and prediction files, pass `--date` as `2026-01-15` or `2026-01-15T10:30:00Z` (UTC, at most milliseconds); without one, the Hub uses the time the file was committed.
- **Replace files.** An existing file is kept unless you pass `--force`. The run being exported is never overwritten, even with `--force`.

Each export holds one metric. For several, export to separate files, which also keeps each one under the Hub's 10 kB limit.
