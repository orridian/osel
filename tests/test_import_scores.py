"""Importing one-row-per-question score files (CSV, TSV, JSON Lines), and the hints for raw files."""

from __future__ import annotations

import csv
import json
import math
import shlex
import threading
from pathlib import Path

import pytest

import osel
from osel.cli import main
from osel.errors import IncompatibleRunsError, InvalidInputError
from osel.importers import _detect
from osel.importers import scores as scores_module

FIX = Path(__file__).parent / "fixtures"


def _file(tmp_path: Path, text: str | bytes, name: str = "s.csv") -> Path:
    p = tmp_path / name
    p.write_bytes(text if isinstance(text, bytes) else text.encode("utf-8"))
    return p


def _scores(rec: osel.RunRecord, metric: str = "score") -> dict[str, float]:
    return rec.scores_by_id(metric)


def _refused(tmp_path: Path, capsys, text: str | bytes, *args: str, name: str = "s.csv") -> str:
    """The CLI exits 2 (never 3), saves nothing, and prints the returned message."""
    store = tmp_path / "store"
    path = _file(tmp_path, text, name)
    assert main(["--store", str(store), "import", "scores", str(path), *args]) == 2
    assert not store.exists()
    err = capsys.readouterr().err
    assert err.startswith("error: ")
    return err


# --- reading ---------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("name", "text"),
    [
        ("s.csv", "id,score\nq1,1\nq2,0.25\n"),
        ("s.CSV", "score,id\n1,q1\n0.25,q2\n"),
        ("s.csv", "id, score\r\nq1, 1\r\nq2, 0.25\r\n"),
        ("s.csv", "\ufeffid,score\r\nq1,1\r\n\r\nq2,0.25"),
        ("s.tsv", "id\tscore\nq1\t1\nq2\t0.25\n"),
        ("s.jsonl", '{"id": "q1", "score": 1}\n\n{"id": "q2", "score": 0.25}\n'),
        ("s.jsonl", '\ufeff{"id": "q1", "score": "1"}\r\n{"id": "q2", "score": 2.5e-1}'),
        ("s.txt", "id\tscore\nq1\t1\nq2\t0.25\n"),
        ("s.txt", "id,score\nq1,1\nq2,0.25\n"),
        ("s.out", '{"id": "q1", "score": 1}\n{"id": "q2", "score": 0.25}\n'),
    ],
)
def test_formats_give_the_same_run(tmp_path: Path, name: str, text: str):
    rec = osel.import_scores(_file(tmp_path, text, name))
    assert _scores(rec) == {"q1": 1.0, "q2": 0.25}
    assert rec.metrics["score"]["higher_is_better"] is True
    expected = osel.import_scores(_file(tmp_path, "id,score\nq1,1\nq2,0.25\n", "ref.csv"))
    assert rec.dataset["identity"] == expected.dataset["identity"]


def test_named_columns_several_metrics_and_direction(tmp_path: Path):
    p = _file(tmp_path, "qid,ok,latency,note\n1,1,3.5,x\n2,0,2.5,y\n")
    rec = osel.import_scores(
        p, id_column="qid", score_columns=["latency", "ok", "ok"], lower_is_better=["latency"], name="v2"
    )
    assert rec.name == "v2"
    assert {m: v["higher_is_better"] for m, v in rec.metrics.items()} == {"latency": False, "ok": True}
    assert _scores(rec, "latency") == {"1": 3.5, "2": 2.5}
    assert osel.import_scores(p, id_column="qid", score_columns="ok").aggregates["ok"]["mean"] == 0.5


def test_quoted_newlines_commas_and_very_large_fields(tmp_path: Path):
    limit = csv.field_size_limit()
    big = "x" * (limit + 10)
    text = f'id,answer,score\r\n"a\r\nb","{big}",1\r\n"c,d","say ""hi""",0\r\n'
    rec = osel.import_scores(_file(tmp_path, text))
    assert _scores(rec) == {"a\nb": 1.0, "c,d": 0.0}
    assert csv.field_size_limit() == limit


def test_jsonl_strings_may_hold_unicode_line_separators(tmp_path: Path):
    rec = osel.import_scores(_file(tmp_path, '{"id": "a\u2028b", "score": 1}\n', "s.jsonl"))
    assert _scores(rec) == {"a\u2028b": 1.0}


def test_integer_and_text_ids_match_across_formats(tmp_path: Path):
    a = osel.import_scores(_file(tmp_path, '{"id": 7, "score": 1}\n', "s.jsonl"))
    b = osel.import_scores(_file(tmp_path, "id,score\n7,1\n"))
    assert a.dataset["identity"] == b.dataset["identity"]


# --- true/false and pass/fail ------------------------------------------------------------------


@pytest.mark.parametrize("words", ["True,False,TRUE", "pass,FAIL,Pass", "true,fail,"])
def test_verdict_words_become_1_and_0(tmp_path: Path, words: str):
    a, b, c = words.split(",")
    rec = osel.import_scores(_file(tmp_path, f"id,score\na,{a}\nb,{b}\nc,{c}\n"))
    want = {"a": 1.0, "b": 0.0, "c": 1.0}
    if not c:
        del want["c"]
    assert _scores(rec) == want


def test_json_booleans_become_1_and_0(tmp_path: Path):
    text = '{"id": "a", "score": true}\n{"id": "b", "score": false}\n{"id": "c", "score": null}\n'
    assert _scores(osel.import_scores(_file(tmp_path, text, "s.jsonl"))) == {"a": 1.0, "b": 0.0}


@pytest.mark.parametrize(
    ("name", "text"),
    [
        ("s.csv", "id,score\na,true\nb,0\n"),
        ("s.csv", "id,score\na,1\nb,pass\n"),
        ("s.jsonl", '{"id": "a", "score": true}\n{"id": "b", "score": 0.5}\n'),
    ],
)
def test_words_mixed_with_numbers_are_refused(tmp_path: Path, capsys, name: str, text: str):
    assert "mixes" in _refused(tmp_path, capsys, text, name=name)


# --- unscored rows -----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("name", "text"),
    [
        ("s.csv", "id,score,b\na,1,1\nb,,1\nc,  ,0\nd,0,0\n"),
        ("s.jsonl", '{"id":"a","score":1,"b":1}\n{"id":"b","b":1}\n{"id":"c","score":null,"b":0}\n'
                    '{"id":"d","score":0,"b":0}\n'),
    ],
)
def test_empty_cells_are_unscored_not_zero(tmp_path: Path, capsys, name: str, text: str):
    p = _file(tmp_path, text, name)
    rec = osel.import_scores(p, score_columns=["score", "b"])
    assert _scores(rec) == {"a": 1.0, "d": 0.0}
    agg = rec.aggregates["score"]
    assert (agg["n"], agg["n_errors"], agg["mean"]) == (2, 2, 0.5)
    assert rec.aggregates["b"]["n"] == 4 and rec.dataset["n_examples"] == 4
    store = ["--store", str(tmp_path / "store")]
    assert main([*store, "import", "scores", str(p)]) == 0
    out = capsys.readouterr().out
    assert "4 rows" in out and "2 unscored" in out


def test_new_unscored_rows_fail_a_check(tmp_path: Path, capsys):
    for name, text in (("a", "id,score\nx,1\ny,1\n"), ("b", "id,score\nx,1\ny,\n")):
        osel.save_run(osel.import_scores(_file(tmp_path, text)), tmp_path / f"{name}.json")
    assert main(["check", "--baseline", str(tmp_path / "a.json"), "--current", str(tmp_path / "b.json")]) == 1
    assert "more example(s) failed" in capsys.readouterr().out


# --- refusals ----------------------------------------------------------------------------------


def test_no_id_column_says_how_to_pass_one(tmp_path: Path, capsys):
    for name, text in (("s.csv", "question,score\nq1,1\n"), ("s.jsonl", '{"question": "q1", "score": 1}\n')):
        err = _refused(tmp_path, capsys, text, name=name)
        assert "no 'id' column" in err and "--id" in err and "'question'" in err and "row order" in err


def test_missing_score_column_lists_the_columns(tmp_path: Path, capsys):
    err = _refused(tmp_path, capsys, "id,correct\nq1,1\n")
    assert "no 'score' column" in err and "--score" in err and "'correct'" in err


def test_duplicate_ids(tmp_path: Path, capsys):
    err = _refused(tmp_path, capsys, "id,score\nq1,1\nq2,1\nq1,0\n")
    assert "'q1'" in err and "lines 2 and 4" in err and "average" in err and "keep one" in err
    err = _refused(tmp_path, capsys, '{"id": 1, "score": 1}\n{"id": "1", "score": 0}\n', name="s.jsonl")
    assert "'1'" in err


@pytest.mark.parametrize("value", ["nan", "NaN", "inf", "-Infinity", "1e999"])
def test_non_finite_numbers(tmp_path: Path, capsys, value: str):
    assert "finite" in _refused(tmp_path, capsys, f"id,score\nq1,{value}\n")


@pytest.mark.parametrize("value", ["NaN", "Infinity", "1e999", "1" + "0" * 400, "1" + "0" * 5000])
def test_non_finite_json_numbers(tmp_path: Path, capsys, value: str):
    _refused(tmp_path, capsys, f'{{"id": "q1", "score": {value}}}\n', name="s.jsonl")


@pytest.mark.parametrize("value", ["yes", "0,5", "1_000", "85%", "N/A", "\u0661", "1e200"])
def test_cells_that_are_not_plain_scores(tmp_path: Path, capsys, value: str):
    err = _refused(tmp_path, capsys, f'id,score\nq1,"{value}"\n')
    assert "line 2" in err


@pytest.mark.parametrize("text", ["", "\n\n", "\ufeff", "id,score\n", "id,score\n\n"])
def test_empty_files(tmp_path: Path, capsys, text: str):
    assert "no rows" in _refused(tmp_path, capsys, text)
    if "id" not in text:
        assert "no rows" in _refused(tmp_path, capsys, text, name="s.jsonl")


def test_a_column_without_any_score(tmp_path: Path, capsys):
    assert "no scores" in _refused(tmp_path, capsys, "id,score\nq1,\nq2,\n")


@pytest.mark.parametrize(
    ("name", "text", "message"),
    [
        ("s.csv", "id,score\n,1\n", "empty id"),
        ("s.csv", "id,score\nq1,1,0\n", "3 fields"),
        ("s.csv", "id,score\nq1\n", "1 field"),
        ("s.csv", "id,score,score\nq1,1,0\n", "more than one"),
        ("s.csv", 'id,score\nq1,"1\nq2,0\n', "CSV"),
        ("s.csv", "id;score\nq1;1\n", "';'"),
        ("s.csv", "id\tscore\nq1\t1\n", "tab"),
        ("s.csv", "id;score\nq1;0,85\n", "';'"),
        ("s.csv", "id,score\nq1,0,85\n", "3 fields"),
        ("s.csv", b"id,score\nq\xff,1\n", "utf-8"),
        ("s.csv", "id,score\nq1,1\n".encode("utf-16"), "utf-8"),
        ("s.csv", b"\x00\x01PAR1\x00", ""),
        ("s.jsonl", '{"id": "q1", "score": 1}\n{oops\n', "line 2"),
        ("s.jsonl", "[1]\n", "line 1"),
        ("s.json", '[\n{"id": "q1", "score": 1}\n]\n', "one object per line"),
        ("s.jsonl", '{"id": "q1", "score": 1, "score": 0}\n', "more than one"),
        ("s.jsonl", '{"id": null, "score": 1}\n', "id"),
        ("s.jsonl", '{"id": 1.5, "score": 1}\n', "id"),
        ("s.jsonl", '{"id": " ", "score": 1}\n', "empty id"),
        ("s.jsonl", '{"id": "\\ud800", "score": 1}\n', "surrogate"),
        ("s.jsonl", '{"id": "q1", "score": [1]}\n', "line 1"),
        ("s.jsonl", '{"id": "q1", "score": ' + "[" * 900 + "]" * 900 + "}\n", ""),
        ("s.jsonl", '{"id": "q1", "score": ' + "[" * 100_000 + "\n", "nested"),
    ],
)
def test_malformed_input_exits_2(tmp_path: Path, capsys, name: str, text: str | bytes, message: str):
    assert message in _refused(tmp_path, capsys, text, name=name)


def test_bad_arguments(tmp_path: Path, capsys):
    text = "id,score,\nq1,1,5\n"
    assert "--lower-is-better" in _refused(tmp_path, capsys, text, "--lower-is-better", "other")
    assert "both" in _refused(tmp_path, capsys, text, "--id", "score")
    assert "no name" in _refused(tmp_path, capsys, text, "--id", "")
    assert main(["import", "scores", str(tmp_path / "missing.csv")]) == 2
    assert main(["import", "scores", str(tmp_path)]) == 2
    with pytest.raises(InvalidInputError, match="encoding"):
        osel.import_scores(_file(tmp_path, text), encoding="no-such-codec")


def test_output_may_not_overwrite_the_scores(tmp_path: Path, capsys):
    text = "id,score\nq1,1\n"
    path = tmp_path / "s.csv"
    assert "--output" in _refused(tmp_path, capsys, text, "-o", str(path))
    assert path.read_text(encoding="utf-8") == text


# --- what was assumed ----------------------------------------------------------------------------


def test_cli_states_what_it_assumed(tmp_path: Path, capsys):
    p = _file(tmp_path, "id,score,ms\na,pass,3\nb,fail,\n", "old.csv")
    store = ["--store", str(tmp_path / "store")]
    args = [*store, "import", "scores", str(p), "--score", "score", "--score", "ms",
            "--lower-is-better", "ms"]
    assert main([*args, "-o", str(tmp_path / "old.json")]) == 0
    out = capsys.readouterr().out
    assert "Read old.csv as CSV: 2 rows, one per question, ids from column 'id'" in out
    assert "'score': 2 scored, 0 unscored; higher is better; true/false or pass/fail read as 1/0" in out
    assert "'ms': 1 scored, 1 unscored; lower is better" in out
    assert osel.load_run(tmp_path / "old.json").config["importer"] == "scores"
    assert main([*args, "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["import"]["rows"] == 2 and data["import"]["id_column"] == "id"
    assert [c["unscored"] for c in data["import"]["score_columns"]] == [0, 1]


def test_imported_run_matches_published_schema(tmp_path: Path):
    jsonschema = pytest.importorskip("jsonschema")
    root = Path(__file__).resolve().parents[1]
    schema = json.loads((root / "schemas" / "run-record-v1.schema.json").read_text(encoding="utf-8"))
    rec = osel.import_scores(_file(tmp_path, "id,score\na,1\nb,\n"))
    jsonschema.Draft202012Validator(schema).validate(json.loads(json.dumps(rec.to_dict())))


# --- comparing -----------------------------------------------------------------------------------


def _run(tmp_path: Path, scores: dict[str, object]) -> osel.RunRecord:
    return osel.import_scores(
        _file(tmp_path, "id,score\n" + "".join(f"{k},{v}\n" for k, v in scores.items()))
    )


def test_row_order_changes_nothing(tmp_path: Path):
    old = {f"q{i}": round(math.sin(i) ** 2, 3) for i in range(40)}
    new = {k: round(math.cos(i) ** 2, 3) for i, k in enumerate(old)}
    a, b = _run(tmp_path, old), _run(tmp_path, new)
    b2 = _run(tmp_path, dict(reversed(new.items())))
    assert b.aggregates == b2.aggregates and b.examples == b2.examples
    one, two = osel.compare_runs(a, b).to_dict(), osel.compare_runs(a, b2).to_dict()
    assert one["metrics"] == two["metrics"]


def test_different_questions_are_incompatible(tmp_path: Path):
    a = _run(tmp_path, {"q1": 1, "q2": 0})
    for other in ({"q1": 1, "q3": 0}, {"q1": 1}):
        with pytest.raises(IncompatibleRunsError, match="dataset changed"):
            osel.compare_runs(a, _run(tmp_path, other))


def test_pass_fail_result_matches_a_hand_calculation(tmp_path: Path):
    # 10 questions: 5 right both times, 1 right -> wrong, 4 wrong -> right, 0 wrong both times.
    old = dict(zip("abcdefghij", [1, 1, 1, 1, 1, 1, 0, 0, 0, 0], strict=True))
    new = dict(zip("jihgfedcba", [1, 1, 1, 1, 0, 1, 1, 1, 1, 1], strict=True))
    (mc,) = osel.compare_runs(_run(tmp_path, old), _run(tmp_path, new), paired_method="auto").metrics
    assert (mc.baseline_mean, mc.current_mean, mc.paired_n) == (0.6, 0.9, 10)
    assert mc.delta == pytest.approx(0.3)
    assert (mc.discordant_b, mc.discordant_c) == (1, 4)
    # Exact McNemar: 2 * P(Binomial(5, 1/2) <= 1) = 2 * (1 + 5) / 32.
    assert mc.mcnemar_p == pytest.approx(0.375)


def test_graded_result_matches_a_hand_calculation(tmp_path: Path):
    a = _run(tmp_path, {"a": 0.2, "b": 0.5, "c": 0.9, "d": 0.4})  # mean 2.0 / 4
    b = _run(tmp_path, {"d": 0.8, "c": 0.6, "b": 0.5, "a": 0.4})  # mean 2.3 / 4
    (mc,) = osel.compare_runs(a, b, paired_method="auto").metrics
    assert mc.baseline_mean == pytest.approx(0.5) and mc.current_mean == pytest.approx(0.575)
    # Per-question differences +0.2, 0, -0.3, +0.4.
    assert mc.paired_mean_diff == pytest.approx(0.075) and mc.direction == "improved"
    assert mc.paired_method == "bootstrap"


# --- ids that are only row numbers ----------------------------------------------------------------


@pytest.mark.parametrize("ids", [["0", "1", "2"], ["1", "2", "3"], [str(i) for i in range(1, 101)]])
def test_row_number_ids_get_one_note(tmp_path: Path, capsys, ids: list[str]):
    p = _file(tmp_path, "id,score\n" + "".join(f"{i},1\n" for i in ids))
    assert main(["--store", str(tmp_path / "store"), "import", "scores", str(p)]) == 0
    assert capsys.readouterr().out.count("just row numbers") == 1
    (note,) = [w for w in osel.import_scores(p).warnings if "just row numbers" in w]
    assert "same questions in the same order" in note
    jsonl = _file(tmp_path, "".join(f'{{"id": {i}, "score": 1}}\n' for i in ids), "s.jsonl")
    assert note in osel.import_scores(jsonl).warnings


@pytest.mark.parametrize(
    "ids", [["2", "1", "3"], ["1", "2", "4"], ["2", "3", "4"], ["q1", "q2"], ["01", "02"], ["1"], ["0"]]
)
def test_other_ids_get_no_row_number_note(tmp_path: Path, ids: list[str]):
    rec = osel.import_scores(_file(tmp_path, "id,score\n" + "".join(f"{i},1\n" for i in ids)))
    assert not any("row numbers" in w for w in rec.warnings)


# --- threads ---------------------------------------------------------------------------------------


def test_only_one_thread_at_a_time_changes_the_field_limit(tmp_path: Path, monkeypatch):
    paths = [_file(tmp_path, f'id,note,score\na,"{"x" * 200_000}",1\n', f"{i}.csv") for i in range(2)]
    limit = csv.field_size_limit()
    first_in, second_in, release = threading.Event(), threading.Event(), threading.Event()
    real_reader = csv.reader

    def reader(*args, **kwargs):
        if first_in.is_set():
            second_in.set()
        else:
            first_in.set()
            assert release.wait(30)
        return real_reader(*args, **kwargs)

    monkeypatch.setattr(scores_module.csv, "reader", reader)
    results: list[object] = []

    def work(path: Path) -> None:
        try:
            results.append(_scores(osel.import_scores(path)))
        except Exception as exc:  # noqa: BLE001 - shown by the assertion below
            results.append(exc)

    threads = [threading.Thread(target=work, args=(p,)) for p in paths]
    threads[0].start()
    assert first_in.wait(30)
    threads[1].start()
    overlapped = second_in.wait(0.5)
    release.set()
    for t in threads:
        t.join(30)
    assert not overlapped
    assert results == [{"a": 1.0}, {"a": 1.0}]
    assert csv.field_size_limit() == limit


# --- hints when a raw file is given to compare or check -------------------------------------------

LIGHTEVAL = "lighteval/details_toy_mc_2026-12-21T10-00-00.000000.jsonl"
RAW = [
    ("promptfoo/results_baseline.json", "promptfoo"),
    ("lm_eval/samples_toy_baseline.jsonl", "lm-eval"),
    ("deepeval/test_run_baseline.json", "deepeval"),
    ("deepeval/latest_test_run_mixed.json", "deepeval"),
    (LIGHTEVAL, "lighteval"),
    ("lighteval/details_toy_mc_legacy_2026-12-21T10-00-00.000000.jsonl", "lighteval"),
]


@pytest.mark.parametrize("command", ["compare", "check"])
@pytest.mark.parametrize(("fixture", "source"), RAW)
def test_raw_tool_files_get_the_import_command(tmp_path, capsys, command, fixture, source):
    raw = str(FIX / fixture)
    args = [raw, raw] if command == "compare" else ["--baseline", raw, "--current", raw]
    assert main(["--store", str(tmp_path / "store"), command, *args]) == 2
    err = capsys.readouterr().err
    assert "not an osel run" in err and f"osel import {source} " in err
    assert "schema_version" not in err and "Extra data" not in err
    assert not (tmp_path / "store").exists()


def _commands(err: str) -> list[list[str]]:
    # POSIX rules on every platform: on Windows the command may be pasted into Git Bash.
    lines = [line.partition("osel import ")[2] for line in err.splitlines() if "osel import " in line]
    return [["import", *shlex.split(line)] for line in lines]


@pytest.mark.parametrize("command", ["compare", "check"])
@pytest.mark.parametrize("name", ["old scores.csv", "old.tsv", "old.jsonl"])
def test_the_printed_scores_commands_work_as_printed(tmp_path, monkeypatch, capsys, command, name):
    monkeypatch.chdir(tmp_path)
    paths = []
    for folder in ("a", "b"):
        (tmp_path / folder).mkdir()
        text = {"csv": "id,score\nq1,1\n", "tsv": "id\tscore\nq1\t1\n", "jsonl": '{"id": "q1", "score": 1}\n'}
        paths.append(str(_file(tmp_path / folder, text[name.rsplit(".")[-1]], name)))
    args = paths if command == "compare" else ["--baseline", paths[0], "--current", paths[1]]
    assert main([command, *args]) == 2
    commands = _commands(capsys.readouterr().err)
    assert len(commands) == 2  # both files are reported at once
    outputs = [c[c.index("-o") + 1] for c in commands]
    assert len(set(outputs)) == 2  # same file name in two folders: neither run overwrites the other
    for c in commands:
        assert main(c) == 0
    args = outputs if command == "compare" else ["--baseline", outputs[0], "--current", outputs[1]]
    assert main([command, *args]) == 0


def test_scores_hint_names_the_columns_when_they_are_not_the_defaults(tmp_path, capsys):
    p = str(_file(tmp_path, "question,correct\nq1,1\n"))
    assert main(["compare", p, p]) == 2
    err = capsys.readouterr().err
    assert "--id COLUMN --score COLUMN" in err and "'question', 'correct'" in err


@pytest.mark.parametrize(
    ("name", "separator", "label"), [("s.csv", ";", "';'"), ("s.txt", ";", "';'"), ("s.csv", "\t", "a tab")]
)
def test_hint_names_a_wrong_separator(tmp_path, capsys, name, separator, label):
    p = str(_file(tmp_path, f"id{separator}score\nq1{separator}0,85\n", name))
    assert main(["compare", p, p]) == 2
    err = capsys.readouterr().err
    assert f"separated by {label}" in err and "osel import scores" in err
    assert "COLUMN" not in err and "id;score" not in err


@pytest.mark.parametrize(
    ("name", "text", "source"),
    [("s.csv", "id,score\nq1,1\n", "scores"), ("r.json", '{"results": {"results": []}}', "promptfoo")],
)
def test_hint_for_utf16_says_to_save_as_utf8(tmp_path, capsys, name, text, source):
    p = str(_file(tmp_path, text.encode("utf-16"), name))
    assert main(["compare", p, p]) == 2
    err = capsys.readouterr().err
    assert "UTF-16" in err and "save it as UTF-8" in err and f"osel import {source}" in err
    assert "COLUMN" not in err


@pytest.mark.parametrize("path", [r"C:\runs\old.csv", r"runs\new scores.csv", "runs/old.csv", "a&b;(c).csv"])
@pytest.mark.parametrize("windows", [True, False])
def test_quoted_paths_survive_a_posix_shell(path, windows):
    assert shlex.split(_detect._quote(path, windows=windows)) == [path]


def test_plain_paths_are_not_quoted():
    assert _detect._quote("runs/old.csv", windows=True) == "runs/old.csv"


@pytest.mark.parametrize("name", ["$(calc).csv", "a`b`.csv", "%PATH%.csv"])
def test_names_a_shell_could_expand_get_advice_not_a_command(tmp_path, capsys, name):
    p = str(_file(tmp_path, "id,score\nq1,1\n", name))
    assert main(["compare", p, p]) == 2
    err = capsys.readouterr().err
    assert "Rename" in err and "osel import scores" in err and " -o " not in err


def test_names_starting_with_a_dash_work_as_printed(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    _file(tmp_path, "id,score\nq1,1\n", "-old.csv")
    assert main(["compare", "--", "-old.csv", "-old.csv"]) == 2
    (command,) = _commands(capsys.readouterr().err)
    assert command[2] == "./-old.csv"
    assert main(command) == 0


def test_parquet_is_recognised_by_its_magic_bytes(tmp_path, capsys):
    p = str(_file(tmp_path, b"PAR1\xff\xfe\x00PAR1", "details.parquet"))
    assert main(["compare", p, p]) == 2
    assert "osel import lighteval" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("name", "text"),
    [
        ("run.json", '{"schema_version": "9", "run_id": "x", "results": {"results": []}}'),
        ("run.json", '{"schema_version": "1", "run_id": "x"'),
        ("x.json", "{}"),
        ("x.json", "[1, 2]"),
        ("x.json", "[" * 100_000),
        ("x.json", ""),
        ("notes.txt", "hello, world\n"),
        ("data.jsonl", '{"id": "a", "input": "x"}\n{"id": "b", "input": "y"}\n'),
        ("bin.csv", b"\x80\x81\x00\x01"),
    ],
)
def test_unrecognised_files_keep_the_original_error(tmp_path, capsys, name, text):
    p = str(_file(tmp_path, text, name))
    assert main(["compare", p, p]) == 2
    err = capsys.readouterr().err
    assert err.startswith("error: ") and "osel import" not in err


def test_a_good_run_is_not_inspected(tmp_path, monkeypatch, capsys):
    def fail(*_: object) -> None:
        raise AssertionError("a valid run must not be sniffed")

    monkeypatch.setattr(_detect, "import_hint", fail)
    path = str(osel.save_run(_run(tmp_path, {"a": 1, "b": 0}), tmp_path / "r.json"))
    assert main(["compare", path, path]) == 0
