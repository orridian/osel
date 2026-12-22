# Compare two Langfuse experiments

[Langfuse](https://github.com/langfuse/langfuse) shows each score's mean for every experiment
(dataset run). When a new prompt or model moves that mean by a few points, the number alone can't
tell you whether the change is real or noise from which items happen to be in the dataset
([langfuse discussion #14850](https://github.com/orgs/langfuse/discussions/14850) asks for
confidence intervals, and a paired interval when comparing two runs on the same items). osel can
import the per-item scores of two experiments and compare them item by item: a paired confidence
interval for every score, and an exact McNemar test for boolean ones.

osel reads a file you export. It does not call Langfuse, need your API keys or import Langfuse's
packages.

## 1. Export each experiment

Langfuse's public API lists experiment items with their scores
(`GET /api/public/experiment-items`). With the Langfuse Python SDK (5.x), write one experiment to
a JSON Lines file:

```python
import datetime as dt

from langfuse import get_client

langfuse = get_client()  # uses LANGFUSE_PUBLIC_KEY, LANGFUSE_SECRET_KEY, LANGFUSE_HOST
since = dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc)  # any time before the run started

with open("baseline.jsonl", "w", encoding="utf-8") as f:
    cursor = None
    while True:
        page = langfuse.api.experiments.list_items(
            experiment_name="qa-baseline",          # or experiment_id="..."
            from_start_time=since,
            fields="core,dataset,io,scores",
            limit=100,
            cursor=cursor,
        )
        for item in page.data:
            f.write(item.json() + "\n")
        cursor = page.meta.cursor
        if not cursor:
            break
```

Do the same for the other experiment (`candidate.jsonl`). Both experiments must run on the same
dataset. Keep `io` in `fields`: it lets osel detect an edited dataset item (see below). A raw API
response page (`{"data": [...], "meta": {...}}`), a list of pages or a JSON list of items also work.

**Straight from `run_experiment`.** If you run the experiment from Python on a Langfuse dataset,
you can write the file from the result instead of fetching it again:

```python
import json

dataset = langfuse.get_dataset("qa")
result = dataset.run_experiment(
    name="qa", run_name="qa-candidate", task=task, evaluators=evaluators
)
with open("candidate.jsonl", "w", encoding="utf-8") as f:
    for r in result.item_results:
        f.write(json.dumps({
            "experimentItemId": r.item.id,
            "experimentId": result.experiment_id,
            "experimentName": result.run_name,
            "input": r.item.input,
            "expectedOutput": r.item.expected_output,
            "scores": [{"name": e.name, "value": e.value} for e in r.evaluations],
        }, default=str) + "\n")
```

Without a `dataType`, osel treats a `true`/`false` value as BOOLEAN, a number as NUMERIC and a
string as CATEGORICAL.

## 2. Import each file

```bash
osel import langfuse baseline.jsonl -o a.json
osel import langfuse candidate.jsonl -o b.json
```

Each dataset item becomes one osel example, and each score name one metric, with Langfuse's value
per item; osel does not re-score anything.

| Langfuse score type | Imported as |
|---|---|
| `NUMERIC` | the value |
| `BOOLEAN` | 1 for true, 0 for false |
| `CATEGORICAL` | only with `--pass-label NAME=LABEL`: 1 for that label, 0 for any other |
| `TEXT`, `CORRECTION` | ignored (listed in a warning) |

osel never turns a category into a number on its own. A categorical score's numeric `value` comes
from a score config and is not used. To import one, say which label counts as a pass:

```bash
osel import langfuse baseline.jsonl --pass-label verdict=pass -o a.json
```

Repeat the option to accept several labels. `--metric NAME` (repeatable) imports only some scores,
and `--lower-is-better NAME` marks one where lower is better. If the file holds several experiments,
osel lists them; pick one with `--experiment NAME_OR_ID`.

An item with no value for a score (for example because its trace failed and no evaluator ran) is
recorded as an error for that metric rather than given a score. `osel compare` shows how many items
failed on each side, and `osel check --max-new-errors N` can fail a build on them.

## 3. Compare

```bash
osel compare a.json b.json --paired-method auto
```

For example, with the two 20-item experiments in osel's test suite
(`tests/fixtures/langfuse/items_baseline.jsonl` and `items_current.json`, imported with
`--pass-label verdict=pass`):

```text
  metric            baseline   current     delta      n             paired 95% CI  result
  exact_match         0.6000    0.8947   +0.2947     19         [-0.0438, 0.5151]  IMPROVED (CI includes 0)
  helpfulness         0.7375    0.7300   -0.0075     19         [-0.0071, 0.0171]  DEGRADED (CI includes 0)
  verdict             0.6000    0.8947   +0.2947     19         [-0.0438, 0.5151]  IMPROVED (CI includes 0)
  exact_match: exact paired interval (Newcombe score); flips 2 worse, 7 better; McNemar exact p = 0.1797
```

The candidate looks 29 points better on `exact_match`, but on 19 paired items (2 got worse, 7 got
better) the interval still includes 0, so the improvement is not shown. In CI,
`osel check --baseline a.json --current b.json --require-ci --paired-method auto` fails the build
only when a drop is larger than the noise (see [CI integration](ci-integration.md)).

Decide in advance which score is your primary one: comparing several metrics at 95% each raises
the chance that one of them looks significant by noise alone.

## How the runs are matched

Items are paired by `experimentItemId`. For an experiment on a Langfuse dataset this is the dataset
item's ID: Langfuse assigns it when the item is created, and every run on that dataset uses it, so
two experiments on the same dataset share it. (For an experiment on local data, the Python SDK sets
it to a hash of the item's input, which is also stable from run to run.)

If the file includes the items' `input` and `expectedOutput` (`fields=io`), osel's dataset identity
also includes a hash of them. If an item was edited between the two runs, if items were added or
removed, or if the runs used different datasets, the identities differ and osel refuses to compare
them ("dataset changed") instead of pairing different items. Without `io`, osel pairs by ID only
and warns that it cannot detect an edited item. The output, model and prompt are **not** part of
the identity: they are usually what you are comparing. Export both runs the same way.

## Repeated items

Re-running an experiment with the same run name adds to the same experiment in Langfuse, so one
item can appear several times. Those runs are not independent items, and osel refuses the file
unless you pass `--aggregate mean`, which averages each item's runs per score and adds a warning.
Items, not runs, are then the independent units; boolean scores become fractions, so they get the
paired bootstrap rather than McNemar. If any run of an item has no value for a score, that item is
recorded as an error for that metric rather than averaged over its other runs (failures are rarely
random); a warning gives the number of items affected per metric. To keep runs apart, give each run its own run name and compare
several runs per side with `osel compare-repeated`.

## Limitations

- This importer has been checked against Langfuse's published API spec and SDK models, not
  against a file exported from a real Langfuse server.
- Two scores with the same name on one item (an evaluator that ran twice, or a trace score and an
  observation score sharing a name) are ambiguous and refused; keep one per item before importing.
- The experiment-items endpoint returns at most 50 scores per item by default (`score_limit`).
- On a Langfuse server without the experiment-items endpoint, write the same JSON Lines yourself
  from the dataset run's items (`datasetItemId`) and their traces' scores (`name`, `value`,
  `dataType`, `stringValue`); osel accepts `datasetItemId` for `experimentItemId`.

## From Python

```python
import osel

a = osel.import_langfuse("baseline.jsonl", pass_labels={"verdict": "pass"})
b = osel.import_langfuse("candidate.jsonl", pass_labels={"verdict": "pass"})
print(osel.compare_runs(a, b, paired_method="auto").metrics[0])

c = osel.import_langfuse("both.json", experiment="qa-candidate")
```
