"""Importing MLflow evaluation results tables (``eval_results_table.json``) as osel runs.

The fixtures in ``tests/fixtures/mlflow/`` were written by MLflow 3.19.0 (pandas 3.1.2) itself,
offline, with no LLM:

- ``support_bot_baseline.json`` / ``support_bot_new_prompt.json``: ``mlflow.evaluate()`` over a
  40-question static dataset (``predictions="answer"``, ``targets="expected"``) with three custom
  ``make_metric`` metrics: ``exact`` (version ``v1``, 0/1 with justifications), ``contains``
  (``"yes"``/``"no"``) and ``brevity`` (1-5). Copied unchanged from
  ``mlruns/<exp>/<run>/artifacts/``. The new prompt makes 12 answers chatty: ``exact`` flips 13
  worse / 4 better (McNemar p = 0.04904), ``brevity >= 4`` flips 12 worse / 0 better.
- ``genai_baseline.json`` / ``genai_new_prompt.json``: ``mlflow.genai.evaluate()``'s
  ``result_df`` (6 rows, ``@scorer`` functions returning a bool, ``"yes"``/``"no"`` and a float,
  one expectation ``answer``) logged with ``mlflow.log_table(..., "eval_results_table.json")``
  after dropping the ``trace`` object column; spans, the user name and local paths were blanked.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

import osel
from osel.cli import main
from osel.errors import InvalidInputError
from osel.importers.mlflow import key_hash

FIX = Path(__file__).parent / "fixtures" / "mlflow"
BASE = FIX / "support_bot_baseline.json"
NEW = FIX / "support_bot_new_prompt.json"
GENAI_BASE = FIX / "genai_baseline.json"
GENAI_NEW = FIX / "genai_new_prompt.json"


def _load(path: Path = BASE) -> dict[str, Any]:
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return data


def _write(tmp_path: Path, data: Any, name: str = "eval_results_table.json") -> Path:
    p = tmp_path / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")
    return p


def _table(columns: list[str], rows: list[list[Any]]) -> dict[str, Any]:
    return {"columns": columns, "data": rows}


def test_import_builds_a_run_with_every_score_column():
    rec = osel.import_mlflow(BASE)
    assert list(rec.aggregates) == ["exact/v1", "contains", "brevity"]
    assert rec.aggregates["exact/v1"]["mean"] == pytest.approx(35 / 40)
    assert rec.aggregates["contains"]["mean"] == pytest.approx(35 / 40)  # "yes"/"no" -> 1/0
    assert rec.aggregates["brevity"]["mean"] == pytest.approx(4.875)
    first = rec.examples[0]
    h = key_hash({"question": "What is the refund window for plan 0?", "expected": "10 days"})
    assert first["id"] == h[:16]
    assert rec.name == "support_bot_baseline"
    assert rec.config["importer"] == "mlflow"
    assert rec.config["source"] == "support_bot_baseline.json"
    assert rec.config["key"] == {"columns": ["question", "expected"]}
    assert rec.config["mlflow_run_id"] is None


def test_two_runs_share_identity_and_give_the_exact_mcnemar_result():
    base, new = osel.import_mlflow(BASE), osel.import_mlflow(NEW)
    assert base.dataset["identity"] == new.dataset["identity"]
    comp = osel.compare_runs(base, new, paired_method="auto")
    m = {r.metric: r for r in comp.metrics}
    assert (m["exact/v1"].discordant_b, m["exact/v1"].discordant_c) == (13, 4)
    assert m["exact/v1"].mcnemar_p == pytest.approx(0.049041748046875)
    assert (m["contains"].discordant_b, m["contains"].discordant_c) == (1, 4)
    assert m["brevity"].mcnemar_p is None  # 1-5 scores: bootstrap, no McNemar


def test_pass_at_turns_a_graded_score_into_pass_fail():
    base = osel.import_mlflow(BASE, pass_at={"brevity": 4})
    new = osel.import_mlflow(NEW, pass_at={"brevity": 4})
    assert "brevity>=4" in base.aggregates and "brevity" not in base.aggregates
    assert base.config["pass_at"] == {"brevity": 4}
    comp = osel.compare_runs(base, new, paired_method="auto")
    m = {r.metric: r for r in comp.metrics}["brevity>=4"]
    assert (m.discordant_b, m.discordant_c) == (12, 0)
    assert m.mcnemar_p == pytest.approx(2 / 2**12)


def test_pass_at_validation():
    with pytest.raises(InvalidInputError, match="not being imported"):
        osel.import_mlflow(BASE, metrics=["exact/v1"], pass_at={"brevity": 4})
    with pytest.raises(InvalidInputError, match="lower-is-better"):
        osel.import_mlflow(BASE, pass_at={"brevity": 4}, lower_is_better=["brevity"])
    with pytest.raises(InvalidInputError, match="finite"):
        osel.import_mlflow(BASE, pass_at={"brevity": float("nan")})


def test_cli_gate_with_holm_flags_only_the_confirmed_regression(tmp_path: Path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    store = str(tmp_path / "runs")
    for src, out in ((BASE, "base.json"), (NEW, "new.json")):
        assert main(["--store", store, "import", "mlflow", str(src),
                     "--pass-at", "brevity=4", "-o", out]) == 0
    assert "Saved run" in capsys.readouterr().out
    args = ["check", "--baseline", "base.json", "--current", "new.json",
            "--require-ci", "--paired-method", "auto"]
    assert main([*args, "--json"]) == 1
    plain = {r["metric"] for r in json.loads(capsys.readouterr().out)["regressions"]}
    assert plain == {"exact/v1", "brevity>=4"}
    assert main([*args, "--p-adjust", "holm", "--json"]) == 1
    holm = {r["metric"] for r in json.loads(capsys.readouterr().out)["regressions"]}
    assert holm == {"brevity>=4"}  # exact/v1: p = 0.049, Holm-adjusted 0.098


def test_cli_options_and_json(tmp_path: Path, capsys):
    store = str(tmp_path / "runs")
    assert main(["--store", store, "import", "mlflow", str(BASE), "--metric", "exact/v1",
                 "--key", "question", "--name", "v1", "--json"]) == 0
    summary = json.loads(capsys.readouterr().out)
    assert summary["name"] == "v1"
    assert list(summary["aggregates"]) == ["exact/v1"]


def test_cli_invalid_input_exits_2(tmp_path: Path, capsys):
    assert main(["--store", str(tmp_path / "runs"), "import", "mlflow", str(BASE),
                 "--pass-at", "brevity"]) == 2
    assert "METRIC=NUMBER" in capsys.readouterr().err
    assert main(["import", "mlflow", str(tmp_path / "missing.json")]) == 2


def test_run_directory_and_meta_yaml(tmp_path: Path):
    run = tmp_path / "mlruns" / "1234" / "0355ae052b10481c803ff53c834a7318"
    _write(run / "artifacts", BASE.read_text(encoding="utf-8"))
    # MLflow 3 with its default sqlite backend writes no meta.yaml: the run ID is the dir name.
    rec = osel.import_mlflow(run)
    assert rec.name == "0355ae052b10481c803ff53c834a7318"
    assert rec.config["mlflow_run_id"] == "0355ae052b10481c803ff53c834a7318"
    assert rec.config["source"] == "eval_results_table.json"
    # The legacy file store (MLFLOW_ALLOW_FILE_STORE=true) keeps run metadata in meta.yaml.
    (run / "meta.yaml").write_text(
        "experiment_id: '1234'\nrun_id: 0355ae052b10481c803ff53c834a7318\nrun_name: baseline\n",
        encoding="utf-8",
    )
    assert osel.import_mlflow(run / "artifacts").name == "baseline"
    assert osel.import_mlflow(run / "artifacts" / "eval_results_table.json").name == "baseline"
    (run / "meta.yaml").write_text(": not yaml : [", encoding="utf-8")
    assert osel.import_mlflow(run).name == "0355ae052b10481c803ff53c834a7318"


def test_run_directory_without_or_with_several_tables(tmp_path: Path):
    run = tmp_path / "run"
    (run / "artifacts").mkdir(parents=True)
    with pytest.raises(InvalidInputError, match="no eval_results_table.json"):
        osel.import_mlflow(run)
    _write(run / "artifacts", _load(), "eval_results_table.json")
    _write(run / "artifacts", _load(), "v2_eval_results_table.json")
    with pytest.raises(InvalidInputError, match="several results tables"):
        osel.import_mlflow(run)


def test_metric_prefix_tables(tmp_path: Path):
    cols = ["inputs", "outputs", "v2_token_count", "v2_latency", "v2_exact/score"]
    path = _write(tmp_path, _table(cols, [["a", "x", 3, 0.5, 1], ["b", "y", 4, 0.7, 0]]),
                  "v2_eval_results_table.json")
    rec = osel.import_mlflow(path)
    assert list(rec.aggregates) == ["v2_exact"]
    rec = osel.import_mlflow(path, metrics=["v2_latency", "v2_exact"])
    assert rec.metrics["v2_latency"]["higher_is_better"] is False
    assert rec.metrics["v2_exact"]["higher_is_better"] is True


def test_token_count_only_tables_need_metric(tmp_path: Path):
    cols = ["inputs", "ground_truth", "outputs", "token_count", "latency"]
    path = _write(tmp_path, _table(cols, [["q1", "a", "x", 3, 0.1], ["q2", "b", "y", 5, 0.2]]))
    with pytest.raises(InvalidInputError, match="pass --metric"):
        osel.import_mlflow(path)
    rec = osel.import_mlflow(path, metrics=["latency", "token_count"])
    assert rec.metrics["latency"]["higher_is_better"] is False
    assert rec.aggregates["token_count"]["mean"] == pytest.approx(4)


def test_builtin_lower_is_better_and_override(tmp_path: Path):
    cols = ["inputs", "outputs", "toxicity/v1/score", "answer_relevance/v1/score",
            "answer_relevance/v1/justification"]
    path = _write(tmp_path, _table(cols, [["q", "a", 0.01, 5, "ok"], ["r", "b", 0.2, 4, "ok"]]))
    rec = osel.import_mlflow(path)
    assert rec.metrics["toxicity/v1"]["higher_is_better"] is False
    assert rec.metrics["answer_relevance/v1"]["higher_is_better"] is True
    rec = osel.import_mlflow(path, lower_is_better=["answer_relevance/v1"])
    assert rec.metrics["answer_relevance/v1"]["higher_is_better"] is False
    with pytest.raises(InvalidInputError, match="not being imported"):
        osel.import_mlflow(path, metrics=["toxicity/v1"], lower_is_better=["answer_relevance/v1"])


def test_identity_ignores_outputs_and_row_order_but_not_the_inputs(tmp_path: Path):
    base = osel.import_mlflow(BASE)
    data = _load()
    data["data"].reverse()
    for row in data["data"]:
        row[2] = "something else entirely"
    assert osel.import_mlflow(_write(tmp_path, data)).dataset["identity"] == base.dataset["identity"]
    data["data"][0][1] = "a changed expected answer"
    changed = osel.import_mlflow(_write(tmp_path, data, "changed.json"))
    assert changed.dataset["identity"] != base.dataset["identity"]
    with pytest.raises(osel.IncompatibleRunsError):
        osel.compare_runs(base, changed)


def test_predictions_column_is_left_out_of_the_key(tmp_path: Path):
    # outputs named by predictions=, after the features and target columns
    path = _write(tmp_path, _table(["q", "gt", "my_answer", "m/score"], [["a", "1", "x", 1]]))
    assert osel.import_mlflow(path).config["key"] == {"columns": ["q", "gt"]}
    # extra model outputs follow the outputs column and are left out too
    cols = ["questions", "outputs", "source_documents", "faithfulness/v1/score"]
    path = _write(tmp_path, _table(cols, [["a", "x", ["d1"], 4]]), "b.json")
    assert osel.import_mlflow(path).config["key"] == {"columns": ["questions"]}


def test_duplicate_rows_are_refused(tmp_path: Path):
    data = _load()
    data["data"] += data["data"]  # mlflow.log_table appends when the table is logged twice
    with pytest.raises(InvalidInputError, match="rows 0 and 40 .* the same question, expected"):
        osel.import_mlflow(_write(tmp_path, data))


def test_id_column_and_key_override(tmp_path: Path):
    cols = ["id", "q", "outputs", "m/score"]
    rows = [[1, "same", "x", 1], [2, "same", "y", 0]]
    path = _write(tmp_path, _table(cols, rows))
    dup = _write(tmp_path, _table(cols, [[1, "same", "x", 1], [1, "same", "y", 0]]), "d.json")
    with pytest.raises(InvalidInputError, match="the same id, q"):
        osel.import_mlflow(dup)
    rec = osel.import_mlflow(path, id_column="id")
    assert [e["id"] for e in rec.examples] == ["1", "2"]
    assert rec.config["key"] == {"id_column": "id"}
    with pytest.raises(InvalidInputError, match="the same q"):
        osel.import_mlflow(path, key=["q"])
    with pytest.raises(InvalidInputError, match="id '1'"):
        osel.import_mlflow(
            _write(tmp_path, _table(cols, [[1, "a", "x", 1], [1, "b", "y", 0]]), "e.json"),
            id_column="id",
        )
    with pytest.raises(InvalidInputError, match="not both"):
        osel.import_mlflow(path, id_column="id", key=["q"])
    with pytest.raises(InvalidInputError, match="ID column 'nope'"):
        osel.import_mlflow(path, id_column="nope")
    with pytest.raises(InvalidInputError, match="key column"):
        osel.import_mlflow(path, key=["nope"])
    with pytest.raises(InvalidInputError, match="is a metric column"):
        osel.import_mlflow(path, key=["m/score"])
    bad_id = _write(tmp_path, _table(cols, [[None, "a", "x", 1]]), "f.json")
    with pytest.raises(InvalidInputError, match="expected a string or a number"):
        osel.import_mlflow(bad_id, id_column="id")


def test_genai_result_table_scores_feedback_and_keys_on_request_and_expectations():
    base, new = osel.import_mlflow(GENAI_BASE), osel.import_mlflow(GENAI_NEW)
    assert set(base.aggregates) == {"exact", "concise", "chars"}  # not the expectation 'answer'
    assert base.config["key"] == {"columns": ["answer/value", "request"]}
    assert base.dataset["identity"] == new.dataset["identity"]  # trace IDs differ, requests don't
    assert base.aggregates["exact"]["mean"] == pytest.approx(4 / 6)  # true/false -> 1/0
    assert base.aggregates["concise"]["mean"] == pytest.approx(1.0)  # "yes"/"no" -> 1/0
    comp = osel.compare_runs(base, new, paired_method="auto")
    exact = {r.metric: r for r in comp.metrics}["exact"]
    assert (exact.discordant_b, exact.discordant_c) == (2, 1)


def test_trace_table_logged_from_strings(tmp_path: Path):
    # mlflow.evaluate over a mlflow.search_traces() frame converted to strings
    cols = ["trace_id", "request_time", "request", "assessments", "outputs", "judge/score",
            "judge/justification"]
    rows = [["tr-1", 1, "{'q': 'a'}", "[]", "x", 1.0, "good"],
            ["tr-2", 2, "{'q': 'b'}", "[]", "y", 0.0, "bad"]]
    rec = osel.import_mlflow(_write(tmp_path, _table(cols, rows)))
    assert rec.config["key"] == {"columns": ["request"]}
    assert list(rec.aggregates) == ["judge"]


@pytest.mark.parametrize(
    ("value", "expected"),
    [(True, 1.0), (False, 0.0), ("Yes", 1.0), ("no", 0.0), ("PASS", 1.0), ("fail", 0.0),
     ("true", 1.0), (" 4 ", 4.0), (3, 3.0), (0.5, 0.5)],
)
def test_score_values(tmp_path: Path, value, expected):
    path = _write(tmp_path, _table(["q", "outputs", "m/value"], [["a", "x", value]]))
    assert osel.import_mlflow(path).examples[0]["scores"]["m"] == pytest.approx(expected)


def test_null_scores_are_per_example_errors(tmp_path: Path):
    path = _write(tmp_path, _table(["q", "outputs", "m/score"], [["a", "x", None], ["b", "y", 1]]))
    rec = osel.import_mlflow(path)
    assert rec.aggregates["m"]["n"] == 1
    assert rec.aggregates["m"]["n_errors"] == 1


@pytest.mark.parametrize("bad", ["maybe", "inf", {"v": 1}, [1]])
def test_unusable_scores_are_invalid_input(tmp_path: Path, bad):
    path = _write(tmp_path, _table(["q", "outputs", "m/score"], [["a", "x", bad]]))
    with pytest.raises(InvalidInputError, match="metric 'm' for row 0"):
        osel.import_mlflow(path)


def test_huge_numbers_are_invalid_input(tmp_path: Path):
    path = _write(tmp_path, '{"columns":["q","outputs","m/score"],"data":[["a","x",1e999]]}')
    with pytest.raises(InvalidInputError, match="not a finite number"):
        osel.import_mlflow(path)


def test_missing_bad_and_wrong_files(tmp_path: Path):
    with pytest.raises(InvalidInputError, match="file not found"):
        osel.import_mlflow(tmp_path / "missing.json")
    with pytest.raises(InvalidInputError, match="not valid JSON"):
        osel.import_mlflow(_write(tmp_path, "{nope", "a.json"))
    with pytest.raises(InvalidInputError, match="not an MLflow table"):
        osel.import_mlflow(_write(tmp_path, {"results": []}, "b.json"))
    with pytest.raises(InvalidInputError, match="no rows"):
        osel.import_mlflow(_write(tmp_path, _table(["q", "m/score"], []), "c.json"))
    with pytest.raises(InvalidInputError, match="row 0 is not a list of 2"):
        osel.import_mlflow(_write(tmp_path, _table(["q", "m/score"], [["a"]]), "d.json"))
    with pytest.raises(InvalidInputError, match="appears more than once"):
        osel.import_mlflow(_write(tmp_path, _table(["q", "q"], [["a", "b"]]), "e.json"))
    with pytest.raises(InvalidInputError, match="must be strings"):
        osel.import_mlflow(_write(tmp_path, _table(["q", 1], [["a", "b"]]), "f.json"))  # type: ignore[list-item]
    with pytest.raises(InvalidInputError, match="no per-row score columns"):
        osel.import_mlflow(_write(tmp_path, _table(["q", "outputs"], [["a", "b"]]), "g.json"))
    with pytest.raises(InvalidInputError, match="not in this table"):
        osel.import_mlflow(BASE, metrics=["faithfulness/v1"])
    with pytest.raises(InvalidInputError, match="both a /score and a /value"):
        osel.import_mlflow(
            _write(tmp_path, _table(["q", "outputs", "m/score", "m/value"], [["a", "b", 1, 1]]),
                   "h.json")
        )


def test_imported_run_matches_published_schema():
    jsonschema = pytest.importorskip("jsonschema")
    root = Path(__file__).resolve().parents[1]
    schema = json.loads((root / "schemas" / "run-record-v1.schema.json").read_text(encoding="utf-8"))
    for path in (NEW, GENAI_NEW):
        rec = osel.import_mlflow(path)
        jsonschema.Draft202012Validator(schema).validate(json.loads(json.dumps(rec.to_dict())))
