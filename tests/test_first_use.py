"""Messages that new users ran into: each one must say what to do next."""

from __future__ import annotations

import json
import shlex

import pytest

import osel
from osel.cli import main
from osel.compare import compare_runs
from osel.errors import IncompatibleRunsError
from osel.repeated import compare_repeated


def _write(path, ids, score="score"):
    path.write_text("".join(json.dumps({"id": i, score: n % 2}) + "\n" for n, i in enumerate(ids)), "utf-8")
    return str(path)


def _import(tmp_path, ids, name):
    out = str(tmp_path / f"{name}.run.json")
    source = _write(tmp_path / f"{name}.jsonl", ids)
    assert main(["--store", str(tmp_path / "s"), "import", "scores", source, "--name", name, "-o", out]) == 0
    return out


@pytest.mark.parametrize(
    ("args", "advice"),
    [
        (["--gap", "5", "--disagreement", "0.15"], "write 0.05 for 5%"),
        (["--gap", "0.05", "--disagreement", "15"], "write 0.15 for 15%"),
    ],
)
def test_power_explains_a_rate_in_percent(args, advice, capsys) -> None:
    assert main(["power", *args]) == 2
    assert advice in capsys.readouterr().err


def test_power_gives_no_percent_advice_for_a_fraction(capsys) -> None:
    assert main(["power", "--gap", "0.2", "--disagreement", "0.15"]) == 2
    assert "%" not in capsys.readouterr().err


def test_different_questions_are_counted_and_named(tmp_path, capsys) -> None:
    old = _import(tmp_path, ["a", "b", "c"], "old")
    new = _import(tmp_path, ["b", "c", "d\x1b[2J", "e", "f", "g"], "new")
    capsys.readouterr()
    assert main(["compare", old, new]) == 2
    err = capsys.readouterr().err
    assert "dataset changed: 2 ids are in both runs (the baseline has 3, the current run 6)" in err
    assert "only in the baseline: 'a';" in err
    assert "only in the current run: 'd\\x1b[2J', 'e', 'f' and 1 more" in err
    assert "sha256" not in err and "\x1b" not in err


def _evaluate(question):
    rows = [{"id": f"q{i}", "input": f"{question} {i}", "reference": "a"} for i in range(6)]
    return osel.evaluate(rows, predictions={r["id"]: "a" for r in rows}, metrics=["exact_match"], name="t")


def test_same_ids_with_other_content() -> None:
    with pytest.raises(IncompatibleRunsError) as info:
        compare_runs(_evaluate("old"), _evaluate("new"))
    assert info.value.details == [
        "dataset changed: both runs have the same 6 ids, but their dataset fingerprints differ"
    ]


def test_one_shared_id_and_long_ids(tmp_path, capsys) -> None:
    old = _import(tmp_path, ["a", "x" * 60], "old")
    new = _import(tmp_path, ["a", "y" * 61], "new")
    capsys.readouterr()
    assert main(["compare", old, new]) == 2
    err = capsys.readouterr().err
    assert "dataset changed: 1 id is in both runs" in err
    assert f"only in the baseline: '{'x' * 60}';" in err
    assert err.rstrip().endswith(f"only in the current run: '{'y' * 60}'...")


def test_html_report_names_ids_when_the_dataset_changed(tmp_path) -> None:
    """docs/html-report.md says so."""
    old, new = _import(tmp_path, ["a", "b"], "old"), _import(tmp_path, ["a", "secret-id"], "new")
    page = tmp_path / "r.html"
    args = ["--allow-incompatible", "--html", str(page), "--html-max-examples", "0"]
    assert main(["compare", old, new, *args]) == 0
    assert "secret-id" in page.read_text("utf-8")


def _scored(ids):
    rows = [{"id": i, "input": i, "reference": "a"} for i in ids]
    return osel.evaluate(rows, predictions=dict.fromkeys(ids, "a"), metrics=["exact_match"], name="t")


@pytest.mark.parametrize("side", ["baseline", "current"])
def test_repeated_runs_name_the_run_that_differs(side) -> None:
    same, other = [_scored("ab") for _ in range(3)], _scored("ac")
    baselines, currents = [same[0], same[1]], [same[2]]
    (baselines if side == "baseline" else currents).append(other)
    with pytest.raises(IncompatibleRunsError) as info:
        compare_repeated(baselines, currents)
    first, last = f"baseline run {same[0].run_id}", f"{side} run {other.run_id}"
    assert info.value.details == [
        f"dataset changed: 1 id is in both runs ({first} has 2, {last} 2); "
        f"only in {first}: 'b'; only in {last}: 'c'"
    ]


@pytest.mark.parametrize("count", [2, 5, 7])
def test_a_shared_run_name_lists_the_newest_ids(tmp_path, count) -> None:
    from osel.errors import InvalidInputError
    from osel.record import RunStore, save_run

    store = RunStore(tmp_path / "s")
    for n in range(count):
        run = _scored("ab")
        run.run_id, run.created_at = f"r{n}", f"2026-01-0{n + 1}T00:00:00Z"
        save_run(run, tmp_path / "s" / f"r{n}.json")
    with pytest.raises(InvalidInputError) as info:
        store.resolve("t")
    assert info.value.details == [f"r{n}" for n in range(count)][-5:]
    assert ("the newest 5 of 7 runs" in str(info.value)) is (count == 7)


def test_a_run_name_is_explained(tmp_path, capsys) -> None:
    store = ["--store", str(tmp_path / "s")]
    source = _write(tmp_path / "x.jsonl", ["a", "b"])
    assert main([*store, "import", "scores", source, "--name", "mine"]) == 0
    capsys.readouterr()
    assert main([*store, "compare", "mine", "mine"]) == 2
    err = capsys.readouterr().err
    (stored,) = (tmp_path / "s").glob("*.json")
    assert "'mine' is a run name" in err and stored.stem in err
    assert main([*store, "compare", "other", "mine"]) == 2
    assert "no run file or stored run matches 'other'" in capsys.readouterr().err


def test_import_hint_works_with_a_store_that_starts_with_a_dash(tmp_path, monkeypatch, capsys) -> None:
    monkeypatch.chdir(tmp_path)
    source = _write(tmp_path / "x.jsonl", ["a", "b"])
    assert main(["--store=-st", "import", "scores", source]) == 0
    out = capsys.readouterr().out
    assert "in place of OLD.json or NEW.json" in out
    command = next(line for line in out.splitlines() if "if this is the new run" in line).split(":", 1)[1]
    args = shlex.split(command)[1:]
    assert "--store=-st" in args
    stored = next((tmp_path / "-st").glob("*.json"))
    assert main([str(stored) if a == "OLD.json" else a for a in args]) == 0


ONE_ROW = {"id": "q1", "score": 1}
SCORED = [{"id": "d1", "score": 0.9}, {"id": "d2", "score": 0.4}]


@pytest.mark.parametrize(
    ("extra", "where"),
    [
        ({"contexts": SCORED}, "'contexts'"),
        ({"messages": [{"id": "m1", "role": "user", "content": "hi"}]}, "'messages'"),
        ({"output": {"tool_calls": [{"id": "c1", "name": "search"}]}}, "'output.tool_calls'"),
        ({"votes": SCORED}, "'votes'"),
        ({"metrics": [{"name": "f1", "score": 0.5}]}, "'metrics'"),
        ({"steps": [{"id": 1, "text": "add"}]}, "'steps'"),
        ({"input": [{"id": "i1", "text": "hi"}]}, "'input'"),
        ({"rows": SCORED}, "'rows'"),  # a real summary of its own rows
        ({"messages": [{"role": "user", "content": "hi"}]}, None),
        ({"tags": ["a"], "rows": []}, None),
    ],
)
def test_a_single_row_with_a_list_is_imported_with_a_note(tmp_path, capsys, extra, where) -> None:
    path, out = tmp_path / "one.jsonl", tmp_path / "one.run.json"
    path.write_text(json.dumps({**ONE_ROW, **extra}), "utf-8")
    assert main(["--store", str(tmp_path / "s"), "import", "scores", str(path), "-o", str(out)]) == 0
    text = capsys.readouterr().out
    run = json.loads(out.read_text("utf-8"))
    assert [(e["id"], e["scores"]) for e in run["examples"]] == [("q1", {"score": 1.0})]
    if where is None:
        assert "also holds a list" not in text
    else:
        assert f"that row also holds a list at {where}. Only if your questions are in such a list" in text


def test_two_rows_with_lists_get_no_note(tmp_path, capsys) -> None:
    path = tmp_path / "two.jsonl"
    rows = [{**ONE_ROW, "contexts": SCORED}, {"id": "q2", "score": 0, "contexts": SCORED}]
    path.write_text("\n".join(map(json.dumps, rows)), "utf-8")
    assert main(["--store", str(tmp_path / "s"), "import", "scores", str(path)]) == 0
    assert "also holds a list" not in capsys.readouterr().out


@pytest.mark.parametrize(
    ("column", "noted"),
    [
        ("token_f1", False), ("token_f1_macro", False), ("on_time", False), ("on_time_rate", False),
        ("error_free", False), ("runtime_pass", False), ("within_runtime", False),
        ("duration_correct", False), ("duration_match", False), ("accuracy", False),
        ("runtime", True), ("durationMs", True), ("time_on_task", True), ("tokens", True),
        ("accuracy_loss", True), ("f1_loss", True), ("f1_error", True), ("accuracy_cost", True),
        ("precision_errors", True), ("recall_latency", True), ("time_to_accuracy", True),
    ],
)
def test_lower_is_better_note_reads_the_whole_name(tmp_path, capsys, column, noted) -> None:
    source = _write(tmp_path / "x.jsonl", ["a", "b"], column)
    assert main(["--store", str(tmp_path / "s"), "import", "scores", source, "--score", column]) == 0
    assert ("suggests that lower is better" in capsys.readouterr().out) is noted


def test_compare_repeats_the_row_number_note(tmp_path, capsys) -> None:
    numbered = [_import(tmp_path, ["1", "2", "3"], n) for n in ("old", "new")]
    named = [_import(tmp_path, ["a", "b", "c"], n) for n in ("old2", "new2")]
    capsys.readouterr()
    assert main(["compare", *numbered]) == 0
    assert capsys.readouterr().out.count("the ids are just row numbers") == 1
    assert main(["compare", *named]) == 0
    assert "row numbers" not in capsys.readouterr().out


def test_compare_repeats_the_row_number_note_from_either_run() -> None:
    from osel.record import ROW_NUMBER_IDS

    for noted in (0, 1):
        runs = [_scored("ab"), _scored("ab")]
        runs[noted].warnings.append(ROW_NUMBER_IDS)
        assert compare_runs(*runs).warnings.count(ROW_NUMBER_IDS) == 1


def test_the_rows_command_works_with_a_store_that_starts_with_a_dash(tmp_path, monkeypatch, capsys) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / "s.json").write_text(json.dumps({"rows": SCORED}), "utf-8")
    assert main(["--store=-st", "import", "scores", "s.json"]) == 2
    command = next(line for line in capsys.readouterr().err.splitlines() if line.startswith("  osel "))
    args = shlex.split(command)[1:]
    assert "--store=-st" in args
    assert main(args) == 0
    assert list((tmp_path / "-st").glob("*.json"))


def test_a_failure_only_in_a_later_baseline_run_is_reported() -> None:
    runs = [_evaluate("same") for _ in range(3)]
    del runs[1].examples[0]["scores"]["exact_match"]
    res = compare_repeated(runs[:2], runs[2:])
    assert res.metrics[0].n == 5
    assert any("1 example(s) were not scored in every run" in w for w in res.warnings)
