---
title: "Is the gap between two models real? Compare two lm-eval runs"
description: "Compare two lm-evaluation-harness models from their --log_samples files, with a paired confidence interval and an exact McNemar test."
---

# Compare two lm-evaluation-harness runs

[lm-evaluation-harness](https://github.com/EleutherAI/lm-evaluation-harness) reports one number per
task. When two models (or two prompts, or two checkpoints) differ by a point or two, that number
alone can't tell you whether the difference is real or noise from which questions happened to be in
the benchmark. osel can import lm-eval's per-sample logs and compare the two runs question by
question with a paired confidence interval.

## 1. Run lm-eval with `--log_samples`

```bash
lm_eval --model hf --model_args pretrained=MODEL_A --tasks gsm8k \
        --output_path out_a --log_samples
lm_eval --model hf --model_args pretrained=MODEL_B --tasks gsm8k \
        --output_path out_b --log_samples
```

Each run writes one `samples_<task>_<timestamp>.jsonl` file per task under the output directory.
Both runs must use the same task (and the same `--limit`, if any), so they score the same documents.

To list the files to import:

```bash
find out_a out_b -name "samples_*.jsonl"
# PowerShell: Get-ChildItem out_a, out_b -Recurse -Filter samples_*.jsonl
```

## 2. Import each file

Replace the paths, the metric and the filter with your own. If you don't know the metric or filter
names, leave the options out: when the file has more than one, osel lists them.

```bash
osel import lm-eval out_a/.../samples_gsm8k_2026-12-21T10-00-00.jsonl \
     --metric exact_match --filter strict-match -o a.json
osel import lm-eval out_b/.../samples_gsm8k_2026-12-21T11-00-00.jsonl \
     --metric exact_match --filter strict-match -o b.json
```

- `--metric` picks which lm-eval metric to import. Repeat it to import several. You can leave it out
  when the file has only one metric.
- `--filter` picks one of lm-eval's answer-extraction filters (gsm8k logs both `strict-match` and
  `flexible-extract`). It is required when the file has more than one.
- `--lower-is-better METRIC` marks a metric where smaller is better (for example a perplexity-like
  score). By default higher is better.
- The run is saved to the osel run store like `osel eval run`; `-o` also writes it to a file.

osel does not re-score anything: every example's score is the value lm-eval logged for that
document.

## 3. Compare

```bash
osel compare a.json b.json --paired-method auto
```

For 0/1 metrics such as `acc` or `exact_match`, `--paired-method auto` gives an exact paired
interval and McNemar test, and shows how many questions flipped in each direction. In CI,
`osel check --baseline a.json --current b.json --require-ci --paired-method auto` fails the build
only when a drop is larger than the noise (see [CI integration](ci-integration.md)).

## How the runs are matched

Each lm-eval sample becomes one osel example whose ID is its `doc_id`. The dataset identity is
computed from lm-eval's `doc_hash` and `target_hash` (or from the document and target themselves in
older logs that don't have the hashes). The prompt is **not** part of the identity, so a run with a
different prompt, few-shot setting or model is still comparable: that is usually the change you
want to measure. If the documents differ (another task version, another `--limit`), osel refuses to
compare the runs.

## Limitations

- Only metrics with a numeric value per sample can be imported. Corpus-level metrics such as `bleu`
  or some `f1` aggregations store intermediate values per sample and are rejected with an error.
- One file is one task. Import each task's samples file separately.
- The import uses lm-eval's per-sample value as-is. If any value is not exactly 0 or 1 (for
  example `pass@1` averaged over several generations), `--paired-method auto` uses the bootstrap
  interval for that metric instead of the exact 0/1 method.

## From Python

```python
import osel

a = osel.import_lm_eval("samples_gsm8k_a.jsonl", metrics=["exact_match"], filter="strict-match")
b = osel.import_lm_eval("samples_gsm8k_b.jsonl", metrics=["exact_match"], filter="strict-match")
print(osel.compare_runs(a, b, paired_method="auto").metrics[0])
```
