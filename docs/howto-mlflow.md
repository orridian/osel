# MLflow: gate a prompt change

[MLflow](https://github.com/mlflow/mlflow) evaluations report a mean per metric for each run. When a
new prompt moves those means, the numbers alone can't tell you whether the change is real or noise
from which questions happen to be in your evaluation set, and checking several metrics at once makes
a false alarm more likely. osel can import MLflow's per-row results table and compare two runs row
by row, with exact paired tests and a Holm correction across metrics.

osel reads files only: it does not import `mlflow`, talk to a tracking server or re-score anything.

## 1. Find the results table

`mlflow.evaluate()` logs a per-row table, `eval_results_table.json`, whenever at least one metric
gives per-row scores (every LLM-judge metric does, and so does a custom `make_metric` metric that
returns `MetricValue(scores=...)`). Locally it is at

```text
mlruns/<experiment_id>/<run_id>/artifacts/eval_results_table.json
```

This is the same with MLflow 3's default `sqlite:///mlflow.db` backend and with the older
`./mlruns` file store: the run metadata moved to the database, the artifacts did not. With a
tracking server, download it with `mlflow artifacts download --run-id RUN_ID
--artifact-path eval_results_table.json`.

The file is a table (`{"columns": [...], "data": [[...], ...]}`) with, in order, your dataset's
columns, the target column, the model's answers (`outputs`, or the column you passed as
`predictions=`), then one column per metric: `<metric>/score` or `<metric>/<version>/score`
(`answer_correctness/v1/score`), `<metric>/justification` for LLM judges, and `token_count` /
`latency`.

### `mlflow.genai.evaluate()`

`mlflow.genai.evaluate()` stores its per-row results as traces and assessments in the tracking
database, not as a file. Log its result table as an artifact of the same run, once per evaluation:

```python
result = mlflow.genai.evaluate(data=eval_data, predict_fn=my_app, scorers=[...])
with mlflow.start_run(run_id=result.run_id):
    mlflow.log_table(result.result_df.drop(columns=["trace"]), "eval_results_table.json")
```

Scorer results are in `<scorer>/value` columns. osel reads the `assessments` column to tell scores
from expectations (which also appear as `<name>/value`), and identifies rows by `request` plus the
expectations, because trace IDs are new on every run.

## 2. Import each run

Pass the table, or the run directory. Unless your answers are in MLflow's default `outputs` column,
name the columns that identify a row (the question and the expected answer) with `--key`; see
[How rows are matched](#how-rows-are-matched):

```bash
osel import mlflow mlruns/1/0355ae052b10481c803ff53c834a7318 --key question --key expected -o baseline.json
osel import mlflow mlruns/1/c06ed5210ae44ae9a840b429385fc967 --key question --key expected -o new-prompt.json
```

Each row becomes one osel example. Every `/score` and `/value` column becomes a metric; choose some
with `--metric answer_correctness/v1` (repeatable). `token_count` and `latency` are imported only
when named with `--metric`.

| MLflow value | osel score |
|---|---|
| a number (`5`, `0.83`) | the number |
| `true` / `false`, `yes` / `no`, `pass` / `fail` (any case) | 1 / 0 |
| `null` (e.g. a judge call that failed) | an error for that row and metric, not a score |

The table doesn't record which direction is better, so osel assumes **higher is better** for every
metric and says so in a warning on the run. Mark the others with `--lower-is-better METRIC`. The
warning is louder for names that usually mean lower is better (`token_count`, `latency`, `cost`,
`toxicity`, `hallucination`, `error`, `perplexity`, the grade-level metrics). osel never guesses
direction from the values.

### Graded judges: `--pass-at`

MLflow's LLM judges score 1 to 5. osel compares such scores with a paired bootstrap interval, which
has no p-value, so a Holm correction can't include them. If you treat "4 or more" as a pass, say so:

```bash
osel import mlflow mlruns/1/<run> --key question --key ground_truth --pass-at answer_correctness/v1=4 -o baseline.json
```

The metric is then imported as `answer_correctness/v1>=4`, 1 if the judge gave at least 4, and gets
the exact McNemar test. Use the same threshold for both runs.

## 3. Compare, and gate with Holm

The worked example uses the two tables in osel's test suite (`tests/fixtures/mlflow/`), written by
MLflow 3.19 from a 40-question support bot evaluation with three custom metrics: `exact` (version
`v1`, answer equals the expected answer), `contains` (`"yes"`/`"no"`: the answer contains the
expected answer) and `brevity` (1 to 5). The new prompt fixes four "I am not sure" answers but makes
twelve answers chatty.

```bash
osel import mlflow support_bot_baseline.json --key question --key expected --pass-at brevity=4 -o a.json
osel import mlflow support_bot_new_prompt.json --key question --key expected --pass-at brevity=4 -o b.json
osel check --baseline a.json --current b.json --require-ci --paired-method auto --p-adjust holm
```

```text
  metric            baseline   current     delta      n             paired 95% CI  result
  exact/v1            0.8750    0.6500   -0.2250     40        [-0.4026, -0.0269]  DEGRADED
  contains            0.8750    0.9500   +0.0750     40         [-0.0546, 0.2128]  IMPROVED (CI includes 0)
  brevity>=4          1.0000    0.7000   -0.3000     40        [-0.4543, -0.1520]  DEGRADED
  exact/v1: exact paired interval (Newcombe score); flips 13 worse, 4 better; McNemar exact p = 0.04904
  contains: exact paired interval (Newcombe score); flips 1 worse, 4 better; McNemar exact p = 0.375
  brevity>=4: exact paired interval (Newcombe score); flips 12 worse, 0 better; McNemar exact p = 0.0004883

CHECK FAILED: 1 regression(s)
  - brevity>=4: mean degraded by 0.3 (allowed 0)
```

It exits 1, so a CI job fails. How to read it:

- **`brevity>=4` regressed.** 12 answers lost their brevity pass and none gained one. With three
  metrics, Holm multiplies the smallest p-value by 3: 0.00049 × 3 = 0.0015, still far below 0.05.
- **`exact/v1` dropped, but not convincingly.** 13 answers got worse and 4 got better (p = 0.049).
  Alone, that is just under 0.05; as the second of three tests, Holm compares 0.049 × 2 = 0.098
  with 0.05, so `check` does not count it. Without `--p-adjust holm`, both metrics fail the gate,
  and with three metrics at 95% each the chance of at least one false alarm is about 14%.
- **`contains` did not change significantly** (1 worse, 4 better).

Decide before the run which metrics you will gate on, and import only those (`--metric`): Holm
corrects for the metrics you compare, so adding metrics after seeing the results defeats it. For a
change that is meant to be neutral (a cheaper model, a prompt cleanup), see
[CI integration](ci-integration.md) for `--max-drop` margins.

`osel compare a.json b.json --paired-method auto` prints the same table without the pass/fail
verdict.

## How rows are matched

MLflow's table has no row ID. osel gives each row the first 16 hex digits of a SHA-256 of its *key
columns* (as JSON with sorted keys): the columns that hold the question and the expected answer,
never the model's answer. Row order does not matter. If a question or expected answer changes, its
ID changes and osel refuses the comparison ("dataset changed") instead of pairing different
questions.

osel chooses the key columns itself only for two layouts it can recognise with certainty:

- an `mlflow.evaluate()` table whose answers are in MLflow's default `outputs` column, with no other
  data column after it: the key is every column before `outputs`;
- an `mlflow.genai.evaluate()` table (`trace_id`, `request`, `assessments`): the key is `request`
  plus the expectation columns.

**Everything else needs `--key COLUMN` (repeatable).** That includes the common
`predictions="answer"` style, where the answers column has your own name, and tables with extra model
outputs (such as `source_documents`) after `outputs`. osel stops, lists the columns and asks rather
than guessing from position or names, because a wrong guess would pair changed questions silently.
The run record stores the key columns and the data columns left out (`config.key`). When you pass `--key`, osel warns which data columns are left out, since changes in them between runs can't be detected; only the model's answer column should be in that list. It also warns when the ID column is the only key column, or when a key column looks like the model's answer (`outputs`, `response`, `predictions`). Runs imported with different key columns never pair: osel reports a dataset change.

- **Duplicate rows are refused.** Two rows with the same key can't be paired unambiguously. This
  happens when the dataset repeats a question, or when the table was logged twice in one run
  (`mlflow.log_table` appends to an existing table).
- **`--id-column id`** pairs rows by an ID column instead. The key columns are still hashed into each
  example, so if the content behind an ID changes, osel still reports "dataset changed". It needs
  `--key` too, unless the layout is one of the two above.
- In genai tables, scores and expectations both appear as `<name>/value`, and only the `assessments`
  column says which is which. If `assessments` is missing, null or a string (for example after
  converting the frame to strings), osel refuses the table instead of treating an expected answer
  as a score.

## Limitations

- Only per-row metrics can be compared. Metrics that MLflow computes only as an aggregate (such as
  `mean_squared_error`) are not in the table.
- Tables logged with a `metric_prefix` are named `<prefix>eval_results_table.json`; osel finds them
  in a run directory and keeps the prefix in the metric names. A run with several such tables needs
  the file path.
- `meta.yaml` (file store) only supplies the run name; an unreadable one is ignored with a warning.
- A genai scorer with the same name as an expectation is refused, because the expectation would drop out of the key.
- `mlflow.genai.evaluate()` results must be logged as a table (step 1); osel does not read the
  tracking database.
- Tables in Parquet (`mlflow.log_table(..., "x.parquet")`) are not supported.

## From Python

```python
import osel

a = osel.import_mlflow("mlruns/1/0355ae052b10481c803ff53c834a7318", key=["question", "expected"], pass_at={"brevity": 4})
b = osel.import_mlflow("mlruns/1/c06ed5210ae44ae9a840b429385fc967", key=["question", "expected"], pass_at={"brevity": 4})
comparison = osel.compare_runs(a, b, paired_method="auto")
regressions = osel.find_regressions(comparison, require_ci=True, p_adjust="holm")
```
