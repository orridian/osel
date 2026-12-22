# Compare two Arize Phoenix experiments

[Phoenix](https://github.com/Arize-ai/phoenix)'s experiment compare page shows each evaluator's
mean score for a base and a candidate experiment, with no sample size or uncertainty. On a small
dataset, a "+6%" can be noise from which examples happen to be in it
([Arize-ai/phoenix#16956](https://github.com/Arize-ai/phoenix/issues/16956) asks for a paired
interval and a regression tolerance). osel can import Phoenix's own experiment download and compare
two experiments example by example: a paired confidence interval for every evaluator, and an exact
McNemar test for pass/fail ones.

osel reads a file you download. It does not call Phoenix, need an API key or import Phoenix's
packages.

## 1. Download each experiment

In the Phoenix UI, open the experiment and use **Download → Download JSON** (or **Download CSV**).
Both come from Phoenix's REST API, so you can also fetch them directly:

```bash
curl -H "Authorization: Bearer $PHOENIX_API_KEY" \
  "$PHOENIX_BASE_URL/v1/experiments/$BASELINE_EXPERIMENT_ID/json" -o baseline.json
curl -H "Authorization: Bearer $PHOENIX_API_KEY" \
  "$PHOENIX_BASE_URL/v1/experiments/$CANDIDATE_EXPERIMENT_ID/json" -o candidate.json
```

(`$PHOENIX_BASE_URL` is your Phoenix server, e.g. `http://localhost:6006`; leave out the header if
your server has no authentication.) `phoenix.client`'s `experiments.get_experiment(...)` reads this
same JSON endpoint. Both experiments must run on the same dataset.

## 2. Import each file

```bash
osel import phoenix baseline.json -o a.json
osel import phoenix candidate.json -o b.json
```

Each dataset example becomes one osel example. Each evaluator that returned numeric scores becomes
one metric with Phoenix's score per example; osel does not re-grade anything. The run is saved to
the osel run store like `osel eval run`; `-o` also writes it to a file. `--metric NAME` (repeatable)
imports only some evaluators, and `--lower-is-better NAME` marks one where lower is better (for
example a hallucination rate).

A run whose evaluator failed (the evaluation has an `error`), or whose task failed so the evaluator
never ran, is recorded as an error for that metric rather than given a score. `osel compare` shows
how many examples failed on each side, and `osel check --max-new-errors N` can fail a build on them.

### Evaluators that return only labels

Phoenix evaluators can return a label, a score or both. osel never turns a label into a number on
its own. An evaluator with labels but no scores is listed in a warning and skipped, unless you say
which label counts as a pass:

```bash
osel import phoenix baseline.json --pass-label correctness=correct -o a.json
```

The metric `correctness` is then 1 when the label is `correct` and 0 for any other label. Repeat
the option to accept several labels (`--pass-label tone=friendly --pass-label tone=neutral`). If
the evaluator also returns scores, an explicit `--pass-label` is used instead of the score.

## 3. Compare

```bash
osel compare a.json b.json --paired-method auto
```

For example, with the two 20-example experiments in osel's test suite
(`tests/fixtures/phoenix/experiment_baseline.json` and `experiment_current.json`):

```text
  metric            baseline   current     delta      n             paired 95% CI  result
  correctness         0.6000    0.8889   +0.2889     18         [-0.0452, 0.5369]  IMPROVED (CI includes 0)
  relevance           0.7375    0.7300   -0.0075     19         [-0.0076, 0.0176]  DEGRADED (CI includes 0)
  correctness: failed examples 0 -> 2 (scored 20 -> 18; means use scored examples only)
  correctness: exact paired interval (Newcombe score); flips 2 worse, 7 better; McNemar exact p = 0.1797
```

The candidate looks 29 points better on `correctness`, but on 18 paired examples (2 got worse, 7
got better) the interval still includes 0, so the improvement is not shown. `relevance` is not 0/1,
so `--paired-method auto` uses the paired bootstrap for it.

**Regression tolerance.** To see whether a regression larger than a tolerance is ruled out, read
the lower end of the paired interval: here it is -0.045 for `correctness`, so a drop of more than
3 points is *not* ruled out yet. In CI,
`osel check --baseline a.json --current b.json --require-ci --paired-method auto --max-drop correctness=0.03`
fails only when a metric drops by more than 0.03 *and* the interval excludes 0 (see
[CI integration](ci-integration.md)).

Decide in advance which evaluator is your primary one: comparing several metrics at 95% each raises
the chance that one of them looks significant by noise alone.

## How the runs are matched

Examples are paired by Phoenix's `example_id`, the dataset example's ID (`DatasetExample:<n>`,
base64-encoded). Phoenix assigns it when the example is added to the dataset and keeps it across
dataset versions and across every experiment on that dataset, so two experiments on the same
dataset share it.

osel's dataset identity also includes a hash of each example's `input` and `reference_output`, as
recorded in the export (the dataset version the experiment ran on). If an example was edited
between the two experiments, if examples were added or removed, or if the experiments ran on
different datasets or splits, the identities differ and osel refuses to compare the runs ("dataset
changed") instead of pairing different examples. The task output, model and prompt are **not**
part of the identity: they are usually what you are comparing.

## Repetitions

Phoenix can run each example several times (`repetitions`). Repetitions of one example are not
independent examples: 10 examples x 10 repetitions is still 10 examples. osel refuses such a file
and offers two ways forward:

- `--aggregate mean` averages each example's repetitions, per evaluator, and compares the
  per-example means. Items, not runs, are the independent units, as the Phoenix issue proposes.
  0/1 evaluators become fractions (2 of 3 repetitions correct is 0.667), so they get the paired
  bootstrap rather than McNemar. osel adds a warning saying how many runs were averaged. If any
  repetition of an example has no score for an evaluator (the evaluator failed, did not run, or the
  task failed), that example is recorded as an error for that metric rather than averaged over the
  remaining repetitions, because failures are rarely random; a warning gives the number of
  examples affected per metric.
- `--repetition N` imports only repetition N. Import each repetition of each experiment and use
  `osel compare-repeated --baseline a1.json a2.json a3.json --current b1.json b2.json b3.json`,
  which also splits the uncertainty into run-to-run and example-to-example parts.

## Limitations

- The file must be one experiment: a run that appears twice (same example and repetition) is
  refused.
- The CSV download keeps only the last evaluation when an evaluator ran twice on one run, so osel
  cannot detect that case in CSV; the JSON download lists every evaluation and osel refuses
  duplicates.

## From Python

```python
import osel

a = osel.import_phoenix("baseline.json")
b = osel.import_phoenix("candidate.json")
print(osel.compare_runs(a, b, paired_method="auto").metrics[0])

c = osel.import_phoenix("repeated.json", aggregate="mean", pass_labels={"tone": "friendly"})
```
