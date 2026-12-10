---
status: draft (not published)
title: "An eval number you can't reproduce is a rumour"
series: OSEL tutorials, part 3 of 4
---

# An eval number you can't reproduce is a rumour

"The new model scores 64%." On which version of the test set? With which metric code? Was the
interval computed with the same seed? Two numbers can only be compared if you can answer those
questions, and usually nobody wrote the answers down.

This article shows three things with OSEL: that a run repeats exactly, what a run record stores
so that it can be checked later, and what happens when the data quietly changes.

> **About the data.** The examples use synthetic data from OSEL's
> [model-comparison demo](https://github.com/orridian/osel/tree/main/examples/reference/model-comparison). It says nothing
> about any real model.

## Setup

Work on a copy so you can edit the data safely:

```bash
git clone https://github.com/orridian/osel.git && cd osel
pip install -e .
cp -r examples/reference/model-comparison /tmp/repro && cd /tmp/repro
```

## 1. The same inputs give the same result

```bash
osel eval run model_a.yaml -o run1.json
osel eval run model_a.yaml -o run2.json
osel compare run1.json run2.json ; echo "exit $?"
```

```text
Run 20261210T010112Z-286c3aac  (qa-model-a)
  created:  2026-12-10T01:01:12.951683Z   osel 0.1.0a1
  dataset:  data.jsonl  [240 examples, sha256:2abebb7416da8e29a351e69e64d57e9aaf6ef92717f592c6d38ba2fa3d681a3b]

  metric                mean                95% CI      n  errors  better
  exact_match         0.5167      [0.4500, 0.5751]    240       0  higher
  token_f1            0.7533      [0.7042, 0.7984]    240       0  higher
```

```text
  metric            baseline   current     delta      n             paired 95% CI  result
  exact_match         0.5167    0.5167   +0.0000    240          [0.0000, 0.0000]  UNCHANGED
  token_f1            0.7533    0.7533   +0.0000    240          [0.0000, 0.0000]  UNCHANGED
...
exit 0
```

The run IDs and timestamps differ; everything computed is identical, including the bootstrap
intervals, because the bootstrap is seeded (`seed: 0` in the config). Your run IDs and times will
differ from the ones shown.

## 2. What a run record keeps

Each run is a JSON file (also saved under `.osel/runs/`). The parts that make it checkable:

```json
  "config": {
    "name": "qa-model-a",
    "dataset": "data.jsonl",
    "predictions": "predictions_model_a.jsonl",
    "metrics": ["exact_match", "token_f1"],
    "seed": 0
  },
  "dataset": {
    "path": "data.jsonl",
    "identity": "sha256:2abebb7416da8e29a351e69e64d57e9aaf6ef92717f592c6d38ba2fa3d681a3b",
    "n_examples": 240,
    "schema_version": "1"
  },
  "statistics": {
    "method": "percentile bootstrap of the mean",
    "confidence": 0.95,
    "bootstrap_samples": 1000,
    "seed": 0
  }
```

(The `metrics` list is reformatted onto one line here.) The record also has an `environment`
block with `osel_version`, `python_version`, `python_implementation`, `platform`, `machine`,
`byteorder`, `dependencies` and `git` (commit and whether the tree was dirty), plus each
metric's `version` and per-example scores. Environment variables are never recorded, and
secret-looking config values are redacted.

## 3. Changed data is refused, not silently compared

Edit one word in one reference answer, then compare against the first run:

```bash
python - <<'PY'
from pathlib import Path
p = Path("data.jsonl")
lines = p.read_text(encoding="utf-8").splitlines(keepends=True)
lines[0] = lines[0].replace("seven", "eight")
p.write_text("".join(lines), encoding="utf-8")
PY
osel eval run model_a.yaml -o run3.json
osel compare run1.json run3.json ; echo "exit $?"
```

```text
error: runs are not comparable
  - dataset changed: baseline sha256:2abebb7416da8e29a351e69e64d57e9aaf6ef92717f592c6d38ba2fa3d681a3b vs current sha256:dc01a042524067fefcf0da061f842456e6b5639584f6c8a025baf97258c59dca
exit 2
```

One edited label out of 240 is enough. The same applies when a metric's `version` changes. You
can override with `--allow-incompatible`, which shows aggregate deltas only, with no paired
statistics, labelled `INCOMPATIBLE`.

## A workflow that holds up

1. Keep the dataset, config and (if used) prediction files in version control.
2. Fix the seed in the config.
3. Save every run file; compare run files, not numbers copied into a spreadsheet.
4. When the data or a metric must change, regenerate the baseline on purpose and say why.

## Assumptions and limitations

- **Reproducible scoring is not reproducible generation.** OSEL guarantees the same outputs are
  scored the same way. If your system is non-deterministic (temperature, remote APIs, changing
  model versions), rerunning it gives different outputs. Store the predictions, or run several
  times and look at the spread.
- **The dataset hash covers the dataset file**, not files your system reads on its own.
- **Bootstrap bounds depend on the seed.** A different seed gives slightly different bounds;
  treat them as approximate.
- **Recorded environment is descriptive.** OSEL records versions; it does not recreate the
  environment for you.

More: [Concepts](https://orridian.github.io/osel/docs/concepts/), [Run record format](https://orridian.github.io/osel/docs/run-record/),
[Evaluation config](https://orridian.github.io/osel/docs/config/), [Known limitations](https://orridian.github.io/osel/docs/known-limitations/).

## Feedback

What breaks reproducibility in your evaluation setup today? We'd like to hear about cases this
doesn't cover, in [GitHub Discussions](https://github.com/orridian/osel/discussions).

*Next: part 4, turning all of this into a pull-request gate in GitHub Actions.*
