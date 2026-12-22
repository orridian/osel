"""Importing Langfuse experiment items (with their scores) as osel runs.

No real Langfuse export was found in public repositories, so the fixtures in
``tests/fixtures/langfuse/`` are built by ``tests/fixtures/make_phoenix_langfuse.py`` from
Langfuse's own API definition (``ExperimentItem`` and ``ScoreV3`` in
``fern/apis/server/definition/experiments.yml`` / ``scores.yml``), serialized as the Python SDK's
``item.json()`` does. ``items_baseline.jsonl`` (one item per line) and ``items_current.json`` (one
raw API page) are two experiments on the same 20 dataset items: ``exact_match`` (BOOLEAN) goes
from 12/20 to 18/20 and item 20's trace errored in the current run (no scores), leaving 19 pairs
with 2 worse and 7 better (exact McNemar p = 92/512). Each item also has a NUMERIC
``helpfulness``, a CATEGORICAL ``verdict`` (pass/fail) and a TEXT ``judge_notes`` score.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

import osel
from osel.cli import main
from osel.errors import InvalidInputError

FIX = Path(__file__).parent / "fixtures" / "langfuse"
BASE = FIX / "items_baseline.jsonl"
CUR = FIX / "items_current.json"


def _base_items() -> list[dict[str, Any]]:
    return [json.loads(line) for line in BASE.read_text(encoding="utf-8").splitlines()]


def _cur_items() -> list[dict[str, Any]]:
    data: list[dict[str, Any]] = json.loads(CUR.read_text(encoding="utf-8"))["data"]
    return data


def _write(tmp_path: Path, data: Any, name: str = "items_case.json") -> Path:
    p = tmp_path / name
    p.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")
    return p


def test_import_numeric_and_boolean_scores():
    rec = osel.import_langfuse(BASE)
    assert set(rec.aggregates) == {"exact_match", "helpfulness"}
    assert rec.aggregates["exact_match"]["mean"] == pytest.approx(12 / 20)
    first = rec.examples[0]
    assert first["id"] == "cm4item0000"
    assert first["scores"] == {"exact_match": 1.0, "helpfulness": 0.5}
    assert rec.config["importer"] == "langfuse"
    assert rec.config["langfuse_experiment_name"] == "qa-baseline"
    assert rec.config["langfuse_experiment_id"] == "exp-base-0001"
    assert any("judge_notes" in w and "ignored" in w for w in rec.warnings)
    assert any("verdict have labels but no numeric scores" in w for w in rec.warnings)


def test_two_experiments_pair_by_dataset_item_and_give_exact_mcnemar():
    base, cur = osel.import_langfuse(BASE), osel.import_langfuse(CUR)
    assert base.dataset["identity"] == cur.dataset["identity"]
    comp = osel.compare_runs(base, cur, paired_method="auto")
    m = {r.metric: r for r in comp.metrics}["exact_match"]
    assert (m.discordant_b, m.discordant_c) == (2, 7)
    assert m.mcnemar_p == pytest.approx(92 / 512)
    assert cur.aggregates["exact_match"]["n_errors"] == 1
    by_id = {e["id"]: e for e in cur.examples}
    assert "trace level ERROR" in str(by_id["cm4item0019"]["errors"])


def test_categorical_scores_need_an_explicit_label_mapping():
    rec = osel.import_langfuse(CUR, pass_labels={"verdict": "pass"})
    assert rec.aggregates["verdict"]["mean"] == pytest.approx(17 / 19)
    assert rec.config["pass_labels"] == {"verdict": ["pass"]}
    with pytest.raises(InvalidInputError, match="--pass-label verdict=LABEL"):
        osel.import_langfuse(CUR, metrics=["verdict"])
    with pytest.raises(InvalidInputError, match="not in items_current.json"):
        osel.import_langfuse(CUR, metrics=["judge_notes"])


def test_boolean_scores_can_use_their_string_labels():
    rec = osel.import_langfuse(BASE, pass_labels=["exact_match=False"])
    assert rec.aggregates["exact_match"]["mean"] == pytest.approx(8 / 20)


def test_several_experiments_in_one_file_need_a_choice(tmp_path: Path):
    both = _write(tmp_path, _base_items() + _cur_items(), "both.json")
    with pytest.raises(InvalidInputError, match="holds 2 experiments") as info:
        osel.import_langfuse(both)
    assert "'qa-candidate' (id exp-cand-0002, 20 items)" in str(info.value)
    by_name = osel.import_langfuse(both, experiment="qa-candidate")
    by_id = osel.import_langfuse(both, experiment="exp-cand-0002")
    assert by_name.aggregates == by_id.aggregates == osel.import_langfuse(CUR).aggregates
    with pytest.raises(InvalidInputError, match="no experiment in both.json matches"):
        osel.import_langfuse(both, experiment="nope")


def test_pages_and_snake_case_keys_are_accepted(tmp_path: Path):
    items = _cur_items()
    pages = [{"data": items[:10], "meta": {"cursor": "abc"}}, {"data": items[10:], "meta": {}}]
    jsonl = "".join(json.dumps(p) + "\n" for p in pages)
    assert osel.import_langfuse(_write(tmp_path, jsonl, "pages.jsonl")).aggregates == (
        osel.import_langfuse(CUR).aggregates
    )
    snake = []
    for it in items:
        snake.append({
            "experiment_item_id": it["experimentItemId"], "experiment_id": it["experimentId"],
            "experiment_name": it["experimentName"], "level": it["level"],
            "input": it["input"], "expected_output": it["expectedOutput"],
            "scores": [
                {"name": s["name"], "data_type": s["dataType"], "value": s["value"],
                 "string_value": s.get("stringValue")}
                for s in it["scores"]
            ],
        })
    rec = osel.import_langfuse(_write(tmp_path, snake, "snake.json"))
    assert rec.aggregates == osel.import_langfuse(CUR).aggregates
    assert rec.dataset["identity"] == osel.import_langfuse(CUR).dataset["identity"]


def test_sdk_run_experiment_shape_infers_types(tmp_path: Path):
    """The documented snippet for run_experiment results writes name/value without dataType."""
    rows = []
    for it in _base_items():
        rows.append({
            "datasetItemId": it["experimentItemId"], "datasetRunName": "qa-baseline",
            "input": it["input"], "expectedOutput": it["expectedOutput"],
            "scores": [
                {"name": "exact_match", "value": it["scores"][0]["value"]},
                {"name": "helpfulness", "value": it["scores"][1]["value"]},
                {"name": "verdict", "value": it["scores"][2]["stringValue"]},
            ],
        })
    rec = osel.import_langfuse(_write(tmp_path, rows), pass_labels={"verdict": "pass"})
    base = osel.import_langfuse(BASE, pass_labels={"verdict": "pass"})
    assert rec.aggregates == base.aggregates
    assert rec.dataset["identity"] == base.dataset["identity"]


def test_items_without_io_pair_by_id_only_with_a_warning(tmp_path: Path):
    items = _base_items()
    for it in items:
        del it["input"], it["expectedOutput"]
    rec = osel.import_langfuse(_write(tmp_path, items))
    assert any("cannot detect an edited dataset item" in w for w in rec.warnings)


def test_edited_item_changes_identity(tmp_path: Path):
    items = _base_items()
    items[3]["expectedOutput"] = "212"
    with pytest.raises(osel.IncompatibleRunsError, match="dataset changed"):
        osel.compare_runs(osel.import_langfuse(BASE), osel.import_langfuse(_write(tmp_path, items)))


def test_repeated_items_are_refused_or_averaged(tmp_path: Path):
    items = _base_items()
    again = json.loads(json.dumps(items[:5]))
    for it in again:
        it["scores"][0]["value"] = not it["scores"][0]["value"]
        it["scores"][0]["stringValue"] = str(it["scores"][0]["value"])
    path = _write(tmp_path, items + again)
    with pytest.raises(InvalidInputError, match="same run name adds to the same experiment"):
        osel.import_langfuse(path)
    rec = osel.import_langfuse(path, aggregate="mean")
    assert rec.examples[0]["scores"]["exact_match"] == 0.5
    assert rec.aggregates["exact_match"]["n"] == 20
    assert any("averaged 1 to 2 runs per experiment_item_id" in w for w in rec.warnings)


def test_aggregate_mean_records_items_with_failed_runs_as_errors(tmp_path: Path):
    items = _base_items()
    again = json.loads(json.dumps(items[:3]))
    again[0]["scores"][1]["value"] = None  # item 0: helpfulness has no value
    again[1]["scores"] = again[1]["scores"][1:]  # item 1: exact_match missing
    again[2]["scores"] = []  # item 2: trace failed
    again[2]["level"] = "ERROR"
    rec = osel.import_langfuse(_write(tmp_path, items + again), aggregate="mean")
    by_id = {e["id"]: e for e in rec.examples}
    assert "1 of 2 runs have no score" in str(by_id["cm4item0000"]["errors"])
    assert "no 'exact_match' evaluation" in str(by_id["cm4item0001"]["errors"])
    assert "trace level ERROR" in str(by_id["cm4item0002"]["errors"])
    assert rec.aggregates["exact_match"]["n_errors"] == 2
    assert rec.aggregates["helpfulness"]["n_errors"] == 2
    assert any("metric 'exact_match': 2 experiment_item_id(s)" in w for w in rec.warnings)
    assert not any("evaluator" in w for w in rec.warnings)


def test_jsonl_keeps_unicode_line_separators_inside_strings(tmp_path: Path):
    items = _base_items()
    items[0]["input"] = {"question": "a\u2028b\u2029c\u0085d"}
    text = "".join(json.dumps(it, ensure_ascii=False) + "\n" for it in items)
    assert "\u2028" in text
    rec = osel.import_langfuse(_write(tmp_path, text, "u.jsonl"))
    assert rec.aggregates["exact_match"]["n"] == 20


@pytest.mark.parametrize(
    "text",
    [
        "[" * 100000 + "]" * 100000,
        '[{"experimentItemId": "a", "scores": [], "input": ' + "1" * 5000 + "}]",
        '[{"experimentItemId": "a", "input": "\\ud800", '
        '"scores": [{"name": "s", "value": 1}]}]',
        '{"experimentItemId": "a"}\n' + "[" * 100000 + "]" * 100000 + "\n",
    ],
    ids=["deep", "huge-int", "lone-surrogate", "deep-jsonl"],
)
def test_hostile_json_exits_2(tmp_path: Path, text):
    path = _write(tmp_path, text)
    assert main(["--store", str(tmp_path / "runs"), "import", "langfuse", str(path)]) == 2


def test_messages_say_score_not_evaluator():
    with pytest.raises(InvalidInputError) as info:
        osel.import_langfuse(CUR, metrics=["nope"])
    assert "score(s) nope" in str(info.value) and "evaluator" not in str(info.value)


def test_duplicate_score_name_on_one_item_is_invalid(tmp_path: Path):
    items = _base_items()
    items[0]["scores"].append(dict(items[0]["scores"][1]))
    with pytest.raises(InvalidInputError, match="appears twice"):
        osel.import_langfuse(_write(tmp_path, items))


@pytest.mark.parametrize(
    ("data", "match"),
    [
        ([{"scores": []}], "no experimentItemId"),
        ([], "no experiment items found"),
        ([1], "expected Langfuse experiment items"),
        ([{"experimentItemId": "a", "scores": []}], "no scores on any item"),
        ([{"experimentItemId": "a", "scores": {}}], "not a list"),
        ([{"experimentItemId": "a", "scores": [{"value": 1}]}], "has no name"),
        ([{"experimentItemId": "a", "scores": [{"name": "s", "dataType": "NUMERIC",
                                                "value": "x"}]}], "not a finite"),
        ([{"experimentItemId": "a", "scores": [{"name": "s", "dataType": "BOOLEAN",
                                                "value": 0.5}]}], "not 0/1"),
        ([{"experimentItemId": "a", "scores": [{"name": "s", "dataType": "WEIRD",
                                                "value": 1}]}], "unknown dataType"),
    ],
)
def test_malformed_items_are_invalid(tmp_path: Path, data, match):
    with pytest.raises(InvalidInputError, match=match):
        osel.import_langfuse(_write(tmp_path, data))


def test_boolean_string_values_and_missing_files(tmp_path: Path):
    data = [{"experimentItemId": "a", "scores": [{"name": "s", "dataType": "BOOLEAN",
                                                  "value": "true"}]}]
    assert osel.import_langfuse(_write(tmp_path, data)).examples[0]["scores"]["s"] == 1.0
    with pytest.raises(InvalidInputError, match="file not found"):
        osel.import_langfuse(tmp_path / "missing.json")
    with pytest.raises(InvalidInputError, match="not valid JSON"):
        osel.import_langfuse(_write(tmp_path, "{"))
    with pytest.raises(InvalidInputError, match="line 2 is not valid JSON"):
        osel.import_langfuse(_write(tmp_path, '{"a": 1}\n{oops\n', "bad.jsonl"))


def test_cli_import_then_check(tmp_path: Path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    store = str(tmp_path / "runs")
    for src, out in ((BASE, "base.json"), (CUR, "cur.json")):
        assert main(["--store", store, "import", "langfuse", str(src), "-o", out,
                     "--pass-label", "verdict=pass"]) == 0
    assert "Saved run" in capsys.readouterr().out
    assert main(["compare", "base.json", "cur.json", "--paired-method", "auto"]) == 0
    assert "flips 2 worse, 7 better" in capsys.readouterr().out


def test_cli_options_and_errors(tmp_path: Path, capsys):
    store = str(tmp_path / "runs")
    both = _write(tmp_path, _base_items() + _cur_items(), "both.json")
    assert main(["--store", store, "import", "langfuse", str(both), "--experiment",
                 "qa-baseline", "--metric", "helpfulness", "--lower-is-better", "helpfulness",
                 "--name", "b", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["name"] == "b"
    assert main(["--store", store, "import", "langfuse", str(both)]) == 2
    assert "--experiment" in capsys.readouterr().err


def test_imported_run_matches_published_schema():
    jsonschema = pytest.importorskip("jsonschema")
    root = Path(__file__).resolve().parents[1]
    schema = json.loads((root / "schemas" / "run-record-v1.schema.json").read_text(encoding="utf-8"))
    rec = osel.import_langfuse(CUR, pass_labels={"verdict": "pass"})
    jsonschema.Draft202012Validator(schema).validate(json.loads(json.dumps(rec.to_dict())))
