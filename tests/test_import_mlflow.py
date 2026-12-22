"""Importing MLflow evaluation results tables (``eval_results_table.json``) as osel runs.

The fixtures in ``tests/fixtures/mlflow/`` were written by MLflow 3.19.0 (pandas 3.1.2) itself,
offline, with no LLM:

- ``support_bot_baseline.json`` / ``support_bot_new_prompt.json``: ``mlflow.evaluate()`` over a
  40-question static dataset (``predictions="answer"``, ``targets="expected"``) with three custom
  ``make_metric`` metrics: ``exact`` (version ``v1``, 0/1 with justifications), ``contains``
  (``"yes"``/``"no"``) and ``brevity`` (1-5). Copied unchanged from
  ``mlruns/<exp>/<run>/artifacts/``. The new prompt makes 12 answers chatty: ``exact`` flips 13
  worse / 4 better (McNemar p = 0.04904), ``brevity >= 4`` flips 12 worse / 0 better. The answers
  column is ``answer`` (not MLflow's default ``outputs``), so these need ``key=KEY``.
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
KEY = ["question", "expected"]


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


def _ml(path: Path = BASE, **kw: Any) -> osel.RunRecord:
    kw.setdefault("key", KEY)
    return osel.import_mlflow(path, **kw)


def test_import_builds_a_run_with_every_score_column():
    rec = _ml()
    assert list(rec.aggregates) == ["exact/v1", "contains", "brevity"]
    assert rec.aggregates["exact/v1"]["mean"] == pytest.approx(35 / 40)
    assert rec.aggregates["contains"]["mean"] == pytest.approx(35 / 40)  # "yes"/"no" -> 1/0
    assert rec.aggregates["brevity"]["mean"] == pytest.approx(4.875)
    h = key_hash({"question": "What is the refund window for plan 0?", "expected": "10 days"})
    assert rec.examples[0]["id"] == h[:16]
    assert rec.name == "support_bot_baseline"
    assert rec.config["importer"] == "mlflow"
    assert rec.config["key"] == {"columns": KEY, "id_column": None, "left_out": ["answer"]}
    assert rec.config["mlflow_run_id"] is None


def test_answer_column_with_another_name_needs_key(tmp_path: Path, capsys):
    with pytest.raises(InvalidInputError, match="--key COLUMN") as info:
        osel.import_mlflow(BASE)
    assert "\n  answer\n" in str(info.value)
    assert main(["--store", str(tmp_path / "r"), "import", "mlflow", str(BASE)]) == 2


@pytest.mark.parametrize(
    "columns",
    [
        ["doc", "response", "question", "target", "outputs", "ok/score"],
        ["answer", "ok/score"],
        ["question", "target", "ok/score"],
        ["question", "outputs", "source_documents", "ok/score"],
        ["q", "gt", "my_answer", "ok/score"],
    ],
)
def test_reviewer_layouts_never_pair_changed_content(tmp_path: Path, columns):
    rows = [[f"{c}-{i}" for c in columns[:-1]] + [1] for i in range(3)]
    path = _write(tmp_path, _table(columns, rows))
    if columns[-2] == "outputs":
        # MLflow's own layout: every column before 'outputs' is in the key, so a changed
        # question or target changes the dataset.
        base = osel.import_mlflow(path)
        assert base.config["key"]["columns"] == columns[:-2]
        for i, c in enumerate(columns[:-2]):
            changed = [r[:] for r in rows]
            changed[0][i] = "changed"
            other = osel.import_mlflow(_write(tmp_path, _table(columns, changed), f"c{i}.json"))
            assert other.dataset["identity"] != base.dataset["identity"], c
            with pytest.raises(osel.IncompatibleRunsError):
                osel.compare_runs(base, other)
        answers = [r[:] for r in rows]
        answers[0][columns.index("outputs")] = "a different answer"
        same = osel.import_mlflow(_write(tmp_path, _table(columns, answers), "ans.json"))
        assert same.dataset["identity"] == base.dataset["identity"]
    else:
        with pytest.raises(InvalidInputError, match="won't guess"):
            osel.import_mlflow(path)


def test_two_runs_share_identity_and_give_the_exact_mcnemar_result():
    base, new = _ml(), _ml(NEW)
    assert base.dataset["identity"] == new.dataset["identity"]
    m = {r.metric: r for r in osel.compare_runs(base, new, paired_method="auto").metrics}
    assert (m["exact/v1"].discordant_b, m["exact/v1"].discordant_c) == (13, 4)
    assert m["exact/v1"].mcnemar_p == pytest.approx(0.049041748046875)
    assert (m["contains"].discordant_b, m["contains"].discordant_c) == (1, 4)
    assert m["brevity"].mcnemar_p is None


def test_changed_target_is_a_dataset_change(tmp_path: Path):
    data = _load()
    data["data"][0][1] = "a changed expected answer"
    with pytest.raises(osel.IncompatibleRunsError):
        osel.compare_runs(_ml(), _ml(_write(tmp_path, data)))


def test_pass_at_turns_a_graded_score_into_pass_fail():
    base, new = _ml(pass_at={"brevity": 4}), _ml(NEW, pass_at={"brevity": 4})
    assert "brevity>=4" in base.aggregates and "brevity" not in base.aggregates
    m = {r.metric: r for r in osel.compare_runs(base, new, paired_method="auto").metrics}["brevity>=4"]
    assert (m.discordant_b, m.discordant_c) == (12, 0)
    assert m.mcnemar_p == pytest.approx(2 / 2**12)


def test_pass_at_names_keep_the_full_threshold():
    a = _ml(pass_at={"brevity": 0.1234561})
    b = _ml(pass_at={"brevity": 0.1234564})
    assert "brevity>=0.1234561" in a.aggregates and "brevity>=0.1234564" in b.aggregates
    assert "brevity>=4.5" in _ml(pass_at={"brevity": 4.5}).aggregates


def test_pass_at_validation():
    with pytest.raises(InvalidInputError, match="not being imported"):
        _ml(metrics=["exact/v1"], pass_at={"brevity": 4})
    with pytest.raises(InvalidInputError, match="lower-is-better"):
        _ml(pass_at={"brevity": 4}, lower_is_better=["brevity"])
    with pytest.raises(InvalidInputError, match="finite"):
        _ml(pass_at={"brevity": float("nan")})


def test_direction_is_assumed_with_a_warning(tmp_path: Path):
    cols = ["inputs", "outputs", "token_count", "hallucination/v1/score", "cost/score",
            "relevance/v1/score"]
    path = _write(tmp_path, _table(cols, [["q", "a", 3, 1, 0.1, 5], ["r", "b", 4, 0, 0.2, 4]]))
    rec = osel.import_mlflow(path, metrics=["token_count", "hallucination/v1", "cost",
                                            "relevance/v1"])
    assert all(m["higher_is_better"] for m in rec.metrics.values())
    text = " ".join(rec.warnings)
    assert "direction assumed higher-is-better" in text and "relevance/v1" in text
    check = [w for w in rec.warnings if w.startswith("CHECK DIRECTION")][0]
    for m in ("token_count", "hallucination/v1", "cost"):
        assert m in check
    assert "relevance" not in check
    rec = osel.import_mlflow(path, metrics=["token_count", "cost"],
                             lower_is_better=["token_count", "cost"])
    assert not any(m["higher_is_better"] for m in rec.metrics.values())
    assert not any("direction" in w.lower() for w in rec.warnings)


def test_cli_gate_with_holm_flags_only_the_confirmed_regression(tmp_path: Path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    store = str(tmp_path / "runs")
    for src, out in ((BASE, "base.json"), (NEW, "new.json")):
        assert main(["--store", store, "import", "mlflow", str(src), "--key", "question",
                     "--key", "expected", "--pass-at", "brevity=4", "-o", out]) == 0
    capsys.readouterr()
    args = ["check", "--baseline", "base.json", "--current", "new.json",
            "--require-ci", "--paired-method", "auto"]
    assert main([*args, "--json"]) == 1
    plain = {r["metric"] for r in json.loads(capsys.readouterr().out)["regressions"]}
    assert plain == {"exact/v1", "brevity>=4"}
    assert main([*args, "--p-adjust", "holm", "--json"]) == 1
    holm = {r["metric"] for r in json.loads(capsys.readouterr().out)["regressions"]}
    assert holm == {"brevity>=4"}


def test_cli_invalid_input_exits_2(tmp_path: Path, capsys):
    assert main(["--store", str(tmp_path / "runs"), "import", "mlflow", str(BASE), "--key",
                 "question", "--pass-at", "brevity"]) == 2
    assert "METRIC=NUMBER" in capsys.readouterr().err
    assert main(["import", "mlflow", str(tmp_path / "missing.json")]) == 2


def _outputs_table() -> dict[str, Any]:
    return _table(["inputs", "ground_truth", "outputs", "m/score"],
                  [["q1", "a", "x", 1], ["q2", "b", "y", 0]])


def test_run_directory_and_meta_yaml(tmp_path: Path):
    run = tmp_path / "mlruns" / "1234" / "0355ae052b10481c803ff53c834a7318"
    _write(run / "artifacts", _outputs_table())
    rec = osel.import_mlflow(run)
    assert rec.name == rec.config["mlflow_run_id"] == "0355ae052b10481c803ff53c834a7318"
    (run / "meta.yaml").write_text("run_id: 0355ae052b10481c803ff53c834a7318\nrun_name: baseline\n",
                                   encoding="utf-8")
    assert osel.import_mlflow(run / "artifacts").name == "baseline"
    for bad in (": not yaml : [", "run_name: " + "[" * 5000 + "]" * 5000,
                'run_name: "\\ud800"\n', "- a list\n"):
        (run / "meta.yaml").write_text(bad, encoding="utf-8")
        rec = osel.import_mlflow(run)
        assert rec.name == "0355ae052b10481c803ff53c834a7318"
        assert any("meta.yaml" in w and "ignored" in w for w in rec.warnings), bad


def test_run_directory_without_or_with_several_tables(tmp_path: Path):
    run = tmp_path / "run"
    (run / "artifacts").mkdir(parents=True)
    with pytest.raises(InvalidInputError, match="no eval_results_table.json"):
        osel.import_mlflow(run)
    _write(run / "artifacts", _outputs_table(), "eval_results_table.json")
    _write(run / "artifacts", _outputs_table(), "v2_eval_results_table.json")
    with pytest.raises(InvalidInputError, match="several results tables"):
        osel.import_mlflow(run)


def test_metric_prefix_tables(tmp_path: Path):
    cols = ["inputs", "outputs", "v2_token_count", "v2_latency", "v2_exact/score"]
    path = _write(tmp_path, _table(cols, [["a", "x", 3, 0.5, 1], ["b", "y", 4, 0.7, 0]]),
                  "v2_eval_results_table.json")
    assert list(osel.import_mlflow(path).aggregates) == ["v2_exact"]
    rec = osel.import_mlflow(path, metrics=["v2_latency", "v2_exact"], lower_is_better=["v2_latency"])
    assert rec.metrics["v2_latency"]["higher_is_better"] is False


def test_token_count_only_tables_need_metric(tmp_path: Path):
    cols = ["inputs", "ground_truth", "outputs", "token_count"]
    path = _write(tmp_path, _table(cols, [["q1", "a", "x", 3], ["q2", "b", "y", 5]]))
    with pytest.raises(InvalidInputError, match="pass --metric"):
        osel.import_mlflow(path)
    assert osel.import_mlflow(path, metrics=["token_count"]).aggregates["token_count"]["mean"] == 4


def test_duplicate_rows_are_refused(tmp_path: Path):
    data = _load()
    data["data"] += data["data"]
    with pytest.raises(InvalidInputError, match="rows 0 and 40 .* the same question, expected"):
        _ml(_write(tmp_path, data))


def test_id_column_pairs_by_id_but_detects_changed_content(tmp_path: Path):
    cols = ["id", "q", "answer", "m/score"]
    rows = [[1, "same", "x", 1], [2, "same", "y", 0]]
    path = _write(tmp_path, _table(cols, rows))
    with pytest.raises(InvalidInputError, match="won't guess"):
        osel.import_mlflow(path, id_column="id")
    rec = osel.import_mlflow(path, id_column="id", key=["q"])
    assert [e["id"] for e in rec.examples] == ["1", "2"]
    assert rec.config["key"] == {"columns": ["q"], "id_column": "id", "left_out": ["id", "answer"]}
    changed = _write(tmp_path, _table(cols, [[1, "other", "x", 1], [2, "same", "y", 0]]), "c.json")
    other = osel.import_mlflow(changed, id_column="id", key=["q"])
    with pytest.raises(osel.IncompatibleRunsError):
        osel.compare_runs(rec, other)
    with pytest.raises(InvalidInputError, match="the same q"):
        osel.import_mlflow(path, key=["q"])
    with pytest.raises(InvalidInputError, match="id '1'"):
        osel.import_mlflow(_write(tmp_path, _table(cols, [[1, "a", "x", 1], [1, "b", "y", 0]]),
                                  "e.json"), id_column="id", key=["q"])
    with pytest.raises(InvalidInputError, match="ID column 'nope'"):
        osel.import_mlflow(path, id_column="nope", key=["q"])
    with pytest.raises(InvalidInputError, match="key column"):
        osel.import_mlflow(path, key=["nope"])
    with pytest.raises(InvalidInputError, match="is a metric column"):
        osel.import_mlflow(path, key=["m/score"])
    bad_id = _write(tmp_path, _table(cols, [[None, "a", "x", 1]]), "f.json")
    with pytest.raises(InvalidInputError, match="expected a string or a number"):
        osel.import_mlflow(bad_id, id_column="id", key=["q"])


def test_genai_result_table_scores_feedback_and_keys_on_request_and_expectations():
    base, new = osel.import_mlflow(GENAI_BASE), osel.import_mlflow(GENAI_NEW)
    assert set(base.aggregates) == {"exact", "concise", "chars"}
    assert base.config["key"]["columns"] == ["request", "answer/value"]
    assert base.dataset["identity"] == new.dataset["identity"]
    assert base.aggregates["exact"]["mean"] == pytest.approx(4 / 6)
    exact = {r.metric: r for r in osel.compare_runs(base, new, paired_method="auto").metrics}["exact"]
    assert (exact.discordant_b, exact.discordant_c) == (2, 1)


@pytest.mark.parametrize("assessments", [None, "[]", "[{'assessment_name': 'answer'}]"])
def test_trace_table_without_usable_assessments_is_refused(tmp_path: Path, assessments):
    # expectations look like scores ("yes"/"no") once assessments can't be read
    cols = ["trace_id", "request", "assessments", "response", "expected_ok/value", "judge/value"]
    rows = [["tr-1", "{'q': 'a'}", assessments, "x", "yes", "yes"],
            ["tr-2", "{'q': 'b'}", assessments, "y", "no", "no"]]
    with pytest.raises(InvalidInputError, match="can't tell scorer feedback"):
        osel.import_mlflow(_write(tmp_path, _table(cols, rows)))


def test_trace_table_with_unexplained_value_column_is_refused(tmp_path: Path):
    data = _load(GENAI_BASE)
    data["columns"].append("mystery/value")
    for row in data["data"]:
        row.append("yes")
    with pytest.raises(InvalidInputError, match="can't tell scorer feedback"):
        osel.import_mlflow(_write(tmp_path, data))


def test_trace_table_with_score_columns(tmp_path: Path):
    cols = ["trace_id", "request_time", "request", "assessments", "outputs", "judge/score",
            "judge/justification"]
    rows = [["tr-1", 1, "{'q': 'a'}", "[]", "x", 1.0, "good"],
            ["tr-2", 2, "{'q': 'b'}", "[]", "y", 0.0, "bad"]]
    rec = osel.import_mlflow(_write(tmp_path, _table(cols, rows)))
    assert rec.config["key"]["columns"] == ["request"]
    assert list(rec.aggregates) == ["judge"]


@pytest.mark.parametrize(
    ("value", "expected"),
    [(True, 1.0), (False, 0.0), ("Yes", 1.0), ("no", 0.0), ("PASS", 1.0), ("fail", 0.0),
     ("true", 1.0), (" 4 ", 4.0), (3, 3.0), (0.5, 0.5)],
)
def test_score_values(tmp_path: Path, value, expected):
    path = _write(tmp_path, _table(["q", "outputs", "m/score"], [["a", "x", value]]))
    assert osel.import_mlflow(path).examples[0]["scores"]["m"] == pytest.approx(expected)


def test_null_scores_are_per_example_errors(tmp_path: Path):
    path = _write(tmp_path, _table(["q", "outputs", "m/score"], [["a", "x", None], ["b", "y", 1]]))
    rec = osel.import_mlflow(path)
    assert (rec.aggregates["m"]["n"], rec.aggregates["m"]["n_errors"]) == (1, 1)


@pytest.mark.parametrize("bad", ["maybe", "inf", {"v": 1}, [1]])
def test_unusable_scores_are_invalid_input(tmp_path: Path, bad):
    path = _write(tmp_path, _table(["q", "outputs", "m/score"], [["a", "x", bad]]))
    with pytest.raises(InvalidInputError, match="metric 'm' for row 0"):
        osel.import_mlflow(path)


@pytest.mark.parametrize(
    "text",
    [
        '{"columns":["q","outputs","m/score"],"data":[["a","x",1e999]]}',
        '{"columns":["q","outputs","m/score"],"data":[["a","x",' + "[" * 20000 + "]" * 20000 + "]]}",
        '{"columns":["q","outputs","m/score"],"data":[["a","x",' + "7" * 5000 + "]]}",
        '{"columns":["q","outputs","m/score"],"data":[["\\ud800","x",1]]}',
        '{"columns":["q","outputs","m/score"],"data":[[' + "[" * 100 + "]" * 100 + ',"x",1]]}',
    ],
)
def test_hostile_json_exits_2(tmp_path: Path, capsys, text):
    path = _write(tmp_path, text)
    assert main(["--store", str(tmp_path / "r"), "import", "mlflow", str(path)]) == 2
    with pytest.raises(InvalidInputError):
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
        _ml(metrics=["faithfulness/v1"])
    with pytest.raises(InvalidInputError, match="can't tell scorer feedback"):
        osel.import_mlflow(_write(tmp_path, _table(["q", "outputs", "m/value"],
                                                   [["a", "b", 1]]), "h.json"), key=["q"])


def test_imported_run_matches_published_schema():
    jsonschema = pytest.importorskip("jsonschema")
    root = Path(__file__).resolve().parents[1]
    schema = json.loads((root / "schemas" / "run-record-v1.schema.json").read_text(encoding="utf-8"))
    for rec in (_ml(NEW), osel.import_mlflow(GENAI_NEW)):
        jsonschema.Draft202012Validator(schema).validate(json.loads(json.dumps(rec.to_dict())))


def _warns(rec: osel.RunRecord, *parts: str) -> bool:
    return any(all(x in w for x in parts) for w in rec.warnings)


def test_incomplete_key_warns_and_is_recorded():
    rec = _ml(key=["question"])
    assert rec.config["key"]["left_out"] == ["expected", "answer"]
    assert _warns(rec, "leaves out", "expected", "answer", "NOT be detected")
    full = _ml()
    assert _warns(full, "leaves out", "answer") and not _warns(full, "leaves out", "expected")


def test_id_column_as_only_key_and_answer_key_warn(tmp_path: Path):
    cols = ["id", "q", "outputs", "m/score"]
    path = _write(tmp_path, _table(cols, [[1, "a", "x", 1], [2, "b", "y", 0]]))
    rec = osel.import_mlflow(path, id_column="id", key=["id"])
    assert _warns(rec, "only key column", "can't be detected")
    assert _warns(osel.import_mlflow(path, key=["outputs"]), "outputs", "model's answer")
    assert not any("key" in w for w in osel.import_mlflow(path).warnings)  # automatic layout


def test_runs_imported_with_different_keys_do_not_pair():
    with pytest.raises(osel.IncompatibleRunsError):
        osel.compare_runs(_ml(key=["question"]), _ml(NEW))


def test_scorer_named_like_an_expectation_is_refused(tmp_path: Path):
    data = _load(GENAI_BASE)
    pos = data["columns"].index("assessments")
    for row in data["data"]:
        trace = row[data["columns"].index("trace_id")]
        row[pos].append({"assessment_name": "answer", "trace_id": trace, "feedback": {"value": 1}})
    with pytest.raises(InvalidInputError, match="answer are both a scorer's feedback"):
        osel.import_mlflow(_write(tmp_path, data))
