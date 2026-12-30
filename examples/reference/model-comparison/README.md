# Reference demo B: comparing two models on the same examples

**Problem.** You have outputs from two models on the same 240 questions and need a comparison you
can paste into a pull request or issue: means, uncertainty, the paired difference, and caveats.

**The data is synthetic** (written by `generate.py`, seeded, standard library only). Each answer is
exact, partially right (one word dropped) or wrong, and the two "models" tend to succeed and fail
on the same questions. It shows how the method behaves. It says nothing about any real model.

## Run it

```bash
pip install -e .                       # from the OSEL repository root
cd examples/reference/model-comparison
python generate.py                     # optional: the data is already committed
osel eval run model_a.yaml -o a.json
osel eval run model_b.yaml -o b.json
osel compare a.json b.json
osel report a.json --format markdown
osel report b.json --format markdown
```

Both configs score `exact_match` and `token_f1`. **Decide which one is primary before looking at
results.** Here it is `exact_match`; `token_f1` (partial credit) is supporting evidence.

## Expected output

```text
  metric            baseline   current     delta      n             paired 95% CI  result
  exact_match         0.5167    0.6417   +0.1250    240          [0.0750, 0.1792]  IMPROVED
  token_f1            0.7533    0.8317   +0.0783    240          [0.0416, 0.1225]  IMPROVED
  exact_match: effect size d_z = +0.291
  token_f1: effect size d_z = +0.247

  warnings:
    - 2 metrics compared, each at 95% confidence: if nothing really changed, the chance that at least one interval excludes 0 by noise alone is about 9.8% (if metrics were independent; up to 10.0% otherwise). Decide on one primary metric in advance.
```

`osel report b.json --format markdown` (run ID and timestamp differ on every run):

```markdown
# qa-model-b (20261210T005751Z-6ccc2f7a)

Created: 2026-12-10T00:57:51.075298Z · osel 0.1.0a1
Dataset: data.jsonl [240 examples, sha256:2abebb7416da8e29a351e69e64d57e9aaf6ef92717f592c6d38ba2fa3d681a3b]

| metric | mean | 95% CI | n | errors |
| --- | ---: | ---: | ---: | ---: |
| exact_match | 0.6417 | [0.5833, 0.7042] | 240 | 0 |
| token_f1 | 0.8317 | [0.7942, 0.8675] | 240 | 0 |

95% CI: percentile bootstrap. For 0/1 metrics, osel run show prints a Wilson interval instead.
```

Model A's report has the same layout: `exact_match` 0.5167 [0.4500, 0.5751], `token_f1` 0.7533
[0.7042, 0.7984].

## How to read it

- **Paired examples.** `compare` matches the two runs by example `id` and bootstraps the
  per-example difference (B − A). `n = 240` means every question was scored in both runs. osel
  refuses to compare runs whose dataset hash differs (exit 2).
- **The paired interval is the evidence.** For `exact_match`, B − A is +12.5 points, with a 95%
  interval of +7.5 to +17.9 points. It excludes zero.
- **The separate run intervals are not the test.** For `token_f1` they overlap (A up to 0.7984,
  B from 0.7942), yet the paired interval excludes zero. Overlap of separate intervals is a poor
  test when both runs share examples; see [docs/tutorial-paired-ci.md](../../../docs/tutorial-paired-ci.md).
- **The multiple-metrics warning** is why you pick one primary metric up front.

## Limitations

- The interval describes *these 240 questions*. It says nothing about inputs unlike them.
- It assumes examples are independent. Near-duplicate questions make intervals too narrow.
- One run per model ignores sampling randomness inside the model; rerun to measure it.
- A 95% interval is not "95% chance B is better", and osel gives no p-values. See
  [docs/statistics.md](../../../docs/statistics.md#what-the-intervals-mean-and-what-they-dont).
- `osel report` documents one run; it does not include the paired comparison. Paste the
  `osel compare` table next to it (or use `osel compare --json`).

Related: [docs/cli.md](../../../docs/cli.md) (all `report` formats),
[Demo A](../prompt-regression/README.md) (turning a comparison into a gate).
