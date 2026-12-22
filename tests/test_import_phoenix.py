"""Importing Arize Phoenix experiment downloads (JSON and CSV) as osel runs.

No real Phoenix export was found in public repositories, so the fixtures in
``tests/fixtures/phoenix/`` are built by ``tests/fixtures/make_phoenix_langfuse.py`` from Phoenix's
own source: ``get_experiment_json`` / ``get_experiment_csv`` in
``src/phoenix/server/api/routers/v1/experiments.py`` (the CSV written with pandas exactly as the
server does). ``experiment_baseline`` and ``experiment_current`` hold the same 20 examples;
``correctness`` goes from 12/20 to 18/20, example 4's correctness evaluation errored and example
20's task failed in the current run, leaving 18 pairs with 2 worse and 7 better (exact McNemar
p = 92/512). ``experiment_repetitions.json`` has 5 examples x 3 repetitions.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

import osel
from osel.cli import main
from osel.errors import InvalidInputError

FIX = Path(__file__).parent / "fixtures" / "phoenix"
BASE = FIX / "experiment_baseline.json"
CUR = FIX / "experiment_current.json"
CSV = FIX / "experiment_baseline.csv"
REPS = FIX / "experiment_repetitions.json"


def _load(path: Path = BASE) -> list[dict[str, Any]]:
    data: list[dict[str, Any]] = json.loads(path.read_text(encoding="utf-8"))
    return data


def _write(tmp_path: Path, data: Any, name: str = "experiment_case.json") -> Path:
    p = tmp_path / name
    p.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")
    return p


def test_import_builds_one_metric_per_scored_evaluator():
    rec = osel.import_phoenix(BASE)
    assert set(rec.aggregates) == {"correctness", "relevance"}
    assert rec.aggregates["correctness"]["mean"] == pytest.approx(12 / 20)
    first = rec.examples[0]
    assert first["id"] == "RGF0YXNldEV4YW1wbGU6MQ=="  # DatasetExample:1
    assert first["scores"] == {"correctness": 1.0, "relevance": 0.5}
    assert rec.name == "experiment_baseline"
    assert rec.config["importer"] == "phoenix"
    assert rec.config["phoenix_format"] == "json"
    assert rec.config["repetitions_in_file"] == 1
    assert any("tone have labels but no numeric scores" in w for w in rec.warnings)


def test_two_experiments_pair_by_example_id_and_give_exact_mcnemar():
    base, cur = osel.import_phoenix(BASE), osel.import_phoenix(CUR)
    assert base.dataset["identity"] == cur.dataset["identity"]
    comp = osel.compare_runs(base, cur, paired_method="auto")
    m = {r.metric: r for r in comp.metrics}["correctness"]
    assert (m.discordant_b, m.discordant_c) == (2, 7)
    assert m.mcnemar_p == pytest.approx(92 / 512)


def test_task_and_evaluator_errors_are_per_example_errors():
    rec = osel.import_phoenix(CUR)
    assert rec.aggregates["correctness"]["n_errors"] == 2
    assert rec.aggregates["relevance"]["n_errors"] == 1
    assert any("1 runs have a task error" in w for w in rec.warnings)
    by_id = {e["id"]: e for e in rec.examples}
    assert "unparseable" in str(by_id["RGF0YXNldEV4YW1wbGU6NA=="]["errors"])


def test_csv_download_gives_the_same_run_as_json():
    a, b = osel.import_phoenix(BASE), osel.import_phoenix(CSV)
    assert b.config["phoenix_format"] == "csv"
    assert a.dataset["identity"] == b.dataset["identity"]
    assert a.aggregates == b.aggregates


def test_label_mapping_only_when_explicit():
    rec = osel.import_phoenix(BASE, pass_labels={"tone": "friendly"})
    assert "tone" in rec.aggregates
    assert rec.aggregates["tone"]["mean"] == pytest.approx(13 / 20)
    # an explicit mapping replaces the score of an evaluator that has both
    mapped = osel.import_phoenix(BASE, pass_labels=["correctness=incorrect"])
    assert mapped.aggregates["correctness"]["mean"] == pytest.approx(8 / 20)
    assert mapped.config["pass_labels"] == {"correctness": ["incorrect"]}
    two = osel.import_phoenix(BASE, pass_labels=["tone=friendly", "tone=neutral"])
    assert two.aggregates["tone"]["mean"] == 1.0


def test_metric_selection_and_errors():
    rec = osel.import_phoenix(BASE, metrics=["relevance"])
    assert set(rec.aggregates) == {"relevance"}
    with pytest.raises(InvalidInputError, match="not in experiment_baseline.json"):
        osel.import_phoenix(BASE, metrics=["nope"])
    with pytest.raises(InvalidInputError, match="--pass-label tone=LABEL"):
        osel.import_phoenix(BASE, metrics=["tone"])
    with pytest.raises(InvalidInputError, match="--pass-label names evaluator"):
        osel.import_phoenix(BASE, pass_labels={"nope": "x"})
    with pytest.raises(InvalidInputError, match="NAME=LABEL"):
        osel.import_phoenix(BASE, pass_labels=["tone"])
    with pytest.raises(InvalidInputError, match="not being imported"):
        osel.import_phoenix(BASE, metrics=["relevance"], lower_is_better=["correctness"])


def test_lower_is_better_is_recorded():
    rec = osel.import_phoenix(BASE, lower_is_better=["relevance"])
    assert rec.aggregates["relevance"]["higher_is_better"] is False


def test_repetitions_are_refused_without_a_choice():
    with pytest.raises(InvalidInputError, match="--repetition N") as info:
        osel.import_phoenix(REPS)
    assert "not independent" in str(info.value)


def test_one_repetition_can_be_imported():
    rec = osel.import_phoenix(REPS, repetition=2)
    assert rec.aggregates["correctness"]["n"] == 5
    assert rec.aggregates["correctness"]["mean"] == pytest.approx(2 / 5)
    assert rec.config["repetition"] == 2
    others = [osel.import_phoenix(REPS, repetition=k) for k in (1, 3)]
    assert all(o.dataset["identity"] == rec.dataset["identity"] for o in others)
    with pytest.raises(InvalidInputError, match="no runs with repetition_number 4"):
        osel.import_phoenix(REPS, repetition=4)
    with pytest.raises(InvalidInputError, match="either repetition or aggregate"):
        osel.import_phoenix(REPS, repetition=1, aggregate="mean")


def test_repetitions_averaged_with_a_warning():
    rec = osel.import_phoenix(REPS, aggregate="mean")
    scores = [e["scores"]["correctness"] for e in rec.examples]
    assert scores == pytest.approx([1.0, 2 / 3, 1 / 3, 2 / 3, 0.0])
    assert any("averaged 3 runs per example_id" in w for w in rec.warnings)
    assert rec.config["aggregate"] == "mean"
    with pytest.raises(InvalidInputError, match="aggregate must be one of"):
        osel.import_phoenix(REPS, aggregate="median")


def test_aggregate_mean_records_items_with_failed_runs_as_errors(tmp_path: Path):
    data = _load(REPS)
    data[0]["annotations"][0].update(score=None, error="judge timeout")  # ex 1 rep 1: eval error
    data[4]["annotations"] = data[4]["annotations"][1:]  # ex 2 rep 2: correctness missing
    data[8]["annotations"] = []  # ex 3 rep 3: task error
    data[8]["error"] = "boom"
    rec = osel.import_phoenix(_write(tmp_path, data), aggregate="mean")
    by_id = {e["id"]: e for e in rec.examples}
    errs = [str(by_id[gid]["errors"]) for gid in
            ("RGF0YXNldEV4YW1wbGU6MQ==", "RGF0YXNldEV4YW1wbGU6Mg==", "RGF0YXNldEV4YW1wbGU6Mw==")]
    assert "1 of 3 runs have no score" in errs[0] and "judge timeout" in errs[0]
    assert "no 'correctness' evaluation" in errs[1]
    assert "task error" in errs[2]
    assert rec.aggregates["correctness"]["n_errors"] == 3
    assert rec.aggregates["relevance"]["n_errors"] == 1
    assert any("metric 'correctness': 3 example_id(s) have some runs without a score" in w
               for w in rec.warnings)


@pytest.mark.parametrize(
    "text",
    [
        "[" * 100000 + "]" * 100000,
        '[{"example_id": "a", "annotations": [], "input": ' + "1" * 5000 + "}]",
        '[{"example_id": "a", "annotations": [{"name": "s", "score": 1}], "input": "\\ud800"}]',
    ],
    ids=["deep", "huge-int", "lone-surrogate"],
)
def test_hostile_json_exits_2(tmp_path: Path, text, capsys):
    path = _write(tmp_path, text)
    assert main(["--store", str(tmp_path / "runs"), "import", "phoenix", str(path)]) == 2


def test_edited_example_changes_identity(tmp_path: Path):
    data = _load()
    data[5]["reference_output"] = {"answer": "AU"}
    edited = osel.import_phoenix(_write(tmp_path, data))
    with pytest.raises(osel.IncompatibleRunsError, match="dataset changed"):
        osel.compare_runs(osel.import_phoenix(BASE), edited)


def test_different_example_ids_change_identity(tmp_path: Path):
    """A re-uploaded dataset gives new example IDs, so its experiments are not paired."""
    data = _load()
    for r in data:
        r["example_id"] = "new-" + r["example_id"]
    assert osel.import_phoenix(_write(tmp_path, data)).dataset["identity"] != (
        osel.import_phoenix(BASE).dataset["identity"]
    )


def test_identity_ignores_outputs_and_timing(tmp_path: Path):
    data = _load()
    for r in data:
        r["output"] = "something else"
        r["latency_ms"] = 1.0
        r["trace_id"] = "x"
    assert osel.import_phoenix(_write(tmp_path, data)).dataset["identity"] == (
        osel.import_phoenix(BASE).dataset["identity"]
    )


def test_inconsistent_content_within_one_file_is_invalid(tmp_path: Path):
    data = _load(REPS)
    data[1]["input"] = {"question": "changed"}
    with pytest.raises(InvalidInputError, match="different input or reference output"):
        osel.import_phoenix(_write(tmp_path, data), aggregate="mean")


def test_duplicate_runs_are_invalid(tmp_path: Path):
    data = _load()
    with pytest.raises(InvalidInputError, match="several experiments concatenated"):
        osel.import_phoenix(_write(tmp_path, data + data[:1]))


def test_duplicate_evaluator_on_one_run_is_invalid(tmp_path: Path):
    data = _load()
    data[0]["annotations"].append(dict(data[0]["annotations"][0]))
    with pytest.raises(InvalidInputError, match="appears twice"):
        osel.import_phoenix(_write(tmp_path, data))


@pytest.mark.parametrize(
    ("data", "match"),
    [
        ({"data": []}, "JSON list of experiment runs"),
        ([{"foo": 1}], "not a Phoenix experiment run"),
        ([], "no runs found"),
        ([{"example_id": 3, "annotations": []}], "example_id 3"),
        ([{"example_id": "a", "repetition_number": 0, "annotations": []}], "repetition_number 0"),
        ([{"example_id": "a", "annotations": {}}], "not a list"),
        ([{"example_id": "a", "annotations": [{"score": 1}]}], "has no name"),
        ([{"example_id": "a", "annotations": [{"name": "s", "score": "x"}]}], "not a finite"),
        ([{"example_id": "a", "annotations": [{"name": "s", "score": None}]}], "no evaluator"),
    ],
)
def test_malformed_json_is_invalid(tmp_path: Path, data, match):
    with pytest.raises(InvalidInputError, match=match):
        osel.import_phoenix(_write(tmp_path, data))


def test_missing_bad_and_wrong_files(tmp_path: Path):
    with pytest.raises(InvalidInputError, match="file not found"):
        osel.import_phoenix(tmp_path / "missing.json")
    with pytest.raises(InvalidInputError, match="not valid JSON"):
        osel.import_phoenix(_write(tmp_path, "[{"))
    with pytest.raises(InvalidInputError, match="no 'example_id' column"):
        osel.import_phoenix(_write(tmp_path, "a,b\n1,2\n", "x.csv"))
    text = CSV.read_text(encoding="utf-8").replace(",1.0,correctness judged", ",abc,correctness judged", 1)
    with pytest.raises(InvalidInputError, match="not a number"):
        osel.import_phoenix(_write(tmp_path, text, "bad.csv"))


def test_csv_runs_without_an_evaluator_leave_it_unscored(tmp_path: Path):
    """pandas leaves an evaluator's columns empty for runs it did not evaluate."""
    lines = CSV.read_text(encoding="utf-8").splitlines()
    header = lines[0].split(",")
    col = header.index("annotation_relevance_annotator_kind")
    import csv
    import io

    rows = list(csv.reader(io.StringIO("\n".join(lines))))
    rows[1][col] = ""
    buf = io.StringIO()
    csv.writer(buf, lineterminator="\n").writerows(rows)
    rec = osel.import_phoenix(_write(tmp_path, buf.getvalue(), "gap.csv"))
    assert rec.aggregates["relevance"]["n_errors"] == 1


def test_cli_import_then_compare(tmp_path: Path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    store = str(tmp_path / "runs")
    for src, out in ((BASE, "base.json"), (CUR, "cur.json")):
        assert main(["--store", store, "import", "phoenix", str(src), "-o", out]) == 0
    assert "Saved run" in capsys.readouterr().out
    assert main(["compare", "base.json", "cur.json", "--paired-method", "auto"]) == 0
    assert "flips 2 worse, 7 better" in capsys.readouterr().out


def test_cli_options_and_errors(tmp_path: Path, capsys):
    store = str(tmp_path / "runs")
    assert main(["--store", store, "import", "phoenix", str(REPS), "--aggregate", "mean",
                 "--metric", "correctness", "--name", "avg", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["name"] == "avg"
    assert main(["--store", store, "import", "phoenix", str(BASE), "--pass-label",
                 "tone=friendly", "--lower-is-better", "relevance", "--json"]) == 0
    capsys.readouterr()
    assert main(["--store", store, "import", "phoenix", str(REPS), "--repetition", "1"]) == 0
    capsys.readouterr()
    assert main(["--store", store, "import", "phoenix", str(REPS)]) == 2
    assert "--aggregate mean" in capsys.readouterr().err


def test_imported_run_matches_published_schema():
    jsonschema = pytest.importorskip("jsonschema")
    root = Path(__file__).resolve().parents[1]
    schema = json.loads((root / "schemas" / "run-record-v1.schema.json").read_text(encoding="utf-8"))
    rec = osel.import_phoenix(CUR)
    jsonschema.Draft202012Validator(schema).validate(json.loads(json.dumps(rec.to_dict())))
