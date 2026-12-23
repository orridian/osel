"""Hugging Face ``.eval_results`` export.

``_check_format`` encodes the documented spec (huggingface/hub-docs ``eval_results.yaml``) plus the
rules visible in the Hub's own rejection messages: a top-level list, a string ``task_id``, a numeric
``value`` and at most 10 kB per file.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import pytest
import yaml

import osel
from osel.cli import main
from osel.errors import InvalidInputError
from osel.hf_export import export_hf_eval_results

IDS: dict[str, Any] = {
    "model_id": "my-org/my-model",
    "dataset_id": "openai/gsm8k",
    "task_id": "gsm8k",
    "scale": "percent",
}
SHA = "5503434ddd753f426f4b38109466949a1217c2bb"


def _run(correct: int = 25, n: int = 40, **kw: Any) -> osel.RunRecord:
    rows = [{"id": f"q{i}", "input": i, "reference": "y"} for i in range(n)]
    return osel.evaluate(
        rows, metrics=["exact_match"], predict=lambda i: "y" if i < correct else "n", **kw
    )


def _check_format(text: str) -> list[dict[str, Any]]:
    assert len(text.encode("utf-8")) <= 10_000
    data = yaml.safe_load(text)
    assert isinstance(data, list) and data
    for e in data:
        assert set(e) <= {"dataset", "value", "date", "source", "notes"}  # never verifyToken
        assert set(e["dataset"]) <= {"id", "task_id", "revision"}
        assert isinstance(e["dataset"]["id"], str) and isinstance(e["dataset"]["task_id"], str)
        assert isinstance(e["value"], (int, float)) and not isinstance(e["value"], bool)
        assert isinstance(e.get("date", ""), str) and isinstance(e.get("notes", ""), str)
        if "source" in e:
            assert set(e["source"]) <= {"url", "name", "user", "org"} and e["source"]["url"]
    return data


def test_percent_export_has_value_interval_and_n():
    rec = _run()
    agg = rec.aggregates["exact_match"]
    out = export_hf_eval_results(rec, **IDS, notes="8-shot")
    (entry,) = _check_format(out.yaml_text)
    assert out.entries == [entry]
    assert entry["dataset"] == {"id": "openai/gsm8k", "task_id": "gsm8k"}
    assert entry["value"] == 62.5
    assert entry["date"] == rec.created_at[:23] + "Z"  # milliseconds, not microseconds
    ci = f"95% CI {100 * agg['ci_low']:.2f} to {100 * agg['ci_high']:.2f}"
    assert entry["notes"].startswith(f"8-shot; {ci} (percentile bootstrap of the mean); n=40 ")
    assert "self-reported" in entry["notes"]
    assert ci in out.card and "| Score | 62.50 |" in out.card
    assert "not verified by Hugging Face" in out.card
    assert "my-org/my-model" in out.card


def test_all_optional_fields():
    out = export_hf_eval_results(
        _run(), **IDS, dataset_revision=SHA, date="2026-01-15",
        source_url="https://example.org/logs", source_name="Eval logs",
    )
    (entry,) = _check_format(out.yaml_text)
    assert entry["dataset"]["revision"] == SHA
    assert entry["date"] == "2026-01-15"
    assert entry["source"] == {"url": "https://example.org/logs", "name": "Eval logs"}


def test_as_is_keeps_the_value_and_percent_has_no_float_noise():
    assert export_hf_eval_results(_run(), **{**IDS, "scale": "as-is"}).entries[0]["value"] == 0.625
    assert export_hf_eval_results(_run(57, 100), **IDS).entries[0]["value"] == 57.0


def test_percent_refused_for_scores_outside_0_1():
    rec = _run()
    rec.aggregates["exact_match"].update(mean=0.9, max=3.0)
    with pytest.raises(InvalidInputError, match="outside 0-1"):
        export_hf_eval_results(rec, **IDS)


def test_zero_width_interval_is_not_reported_as_certainty():
    out = export_hf_eval_results(_run(40, 40), **IDS)
    assert out.entries[0]["value"] == 100.0
    assert "not informative (zero-width interval)" in out.entries[0]["notes"]
    assert "100.00 to 100.00" not in out.card


def test_small_sample_missing_interval_and_direction_are_stated():
    rec = _run(5, 10)
    assert "unreliable at this small n" in export_hf_eval_results(rec, **IDS).entries[0]["notes"]
    rec.aggregates["exact_match"].update(ci_low=None, ci_high=None, higher_is_better=False)
    notes = export_hf_eval_results(rec, **IDS).entries[0]["notes"]
    assert "95% CI not available" in notes and "lower is better" in notes


def test_failed_examples_are_refused_unless_allowed_and_then_stated():
    rows = [{"id": f"q{i}", "input": i, "reference": "y"} for i in range(40)]
    preds = {f"q{i}": "y" for i in range(30)}
    rec = osel.evaluate(rows, metrics=["exact_match"], predictions=preds)
    with pytest.raises(InvalidInputError, match="10 of 40"):
        export_hf_eval_results(rec, **IDS)
    out = export_hf_eval_results(rec, **IDS, allow_errors=True)
    assert "10 of 40 failed and excluded" in out.entries[0]["notes"]
    assert "10 of 40 failed and excluded" in out.card


def test_no_scored_examples_is_an_error():
    rows = [{"id": "a", "input": 1, "reference": "y"}]
    rec = osel.evaluate(rows, metrics=["exact_match"], predictions={})
    with pytest.raises(InvalidInputError, match="no scored examples"):
        export_hf_eval_results(rec, **IDS, allow_errors=True)


def test_date_is_omitted_when_osel_did_not_call_the_model(fixtures: Path):
    imported = osel.import_promptfoo(fixtures / "promptfoo" / "results_baseline.json")
    out = export_hf_eval_results(imported, **IDS, metric="score", allow_errors=True)
    assert "date" not in _check_format(out.yaml_text)[0]
    rec = osel.evaluate(
        [{"id": "a", "input": 1, "reference": "y"}], metrics=["exact_match"], predictions={"a": "y"}
    )
    assert "date" not in export_hf_eval_results(rec, **IDS).entries[0]


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"model_id": "my-model"}, "model id"),
        ({"model_id": "my-org/my-model\n- x: 1"}, "model id"),
        ({"dataset_id": "gsm8k"}, "dataset id"),
        ({"dataset_id": "https://huggingface.co/datasets/openai/gsm8k"}, "dataset id"),
        ({"task_id": " "}, "task id"),
        ({"scale": "auto"}, "scale"),
        ({"dataset_revision": "main"}, "40-character"),
        ({"date": "yesterday"}, "ISO-8601"),
        ({"source_url": "example.org"}, "source URL"),
        ({"source_name": "logs"}, "needs a source URL"),
        ({"metric": "nope"}, "not in the run"),
        ({"notes": "x" * 10_000}, "10 kB"),
    ],
)
def test_bad_input_is_rejected(change: dict[str, Any], message: str):
    with pytest.raises(InvalidInputError, match=message):
        export_hf_eval_results(_run(), **{**IDS, **change})


def test_metric_must_be_chosen_when_there_are_several():
    rec = copy.deepcopy(_run())
    rec.aggregates["other"] = dict(rec.aggregates["exact_match"])
    with pytest.raises(InvalidInputError, match="choose one with --metric"):
        export_hf_eval_results(rec, **IDS)


def test_awkward_text_stays_inside_its_field():
    notes = 'a: b # c | "q"\n- dataset: {id: x/y}\nverifyToken: z — é'
    out = export_hf_eval_results(_run(), **{**IDS, "task_id": "12"}, notes=notes)
    (entry,) = _check_format(out.yaml_text)
    assert entry["notes"].startswith(notes)
    assert entry["dataset"]["task_id"] == "12"
    assert "a: b # c \\| " in out.card


def _cli(tmp_path: Path, *extra: str) -> tuple[list[str], Path]:
    run = osel.save_run(_run(), tmp_path / "run.json")
    out = tmp_path / ".eval_results" / "gsm8k.yaml"
    args = ["export", "hf-eval-results", str(run), "--model", "my-org/my-model", "--dataset",
            "openai/gsm8k", "--task", "gsm8k", "--scale", "percent", "-o", str(out), *extra]
    return args, out


def test_cli_writes_files_and_does_not_replace_them(tmp_path: Path, capsys):
    card = tmp_path / "card.md"
    args, out = _cli(tmp_path, "--card", str(card))
    assert main(args) == 0
    assert "Nothing was uploaded" in capsys.readouterr().out
    assert _check_format(out.read_text(encoding="utf-8"))[0]["value"] == 62.5
    assert "| Uncertainty | 95% CI" in card.read_text(encoding="utf-8")
    out.write_text("mine", encoding="utf-8")
    assert main(args) == 2
    assert "already exists" in capsys.readouterr().err
    assert out.read_text(encoding="utf-8") == "mine"
    assert main([*args, "--force"]) == 0


def test_cli_prints_the_card_and_rejects_bad_paths(tmp_path: Path, capsys):
    args, out = _cli(tmp_path)
    assert main(args) == 0
    assert "| Uncertainty | 95% CI" in capsys.readouterr().out
    assert main([*args, "--force", "--card", str(out)]) == 2
    assert main([*args, "-o", str(tmp_path / "x.json")]) == 2


def test_cli_requires_what_osel_cannot_know(tmp_path: Path, capsys):
    args, _ = _cli(tmp_path)
    for flag in ("--model", "--dataset", "--task", "--scale"):
        i = args.index(flag)
        with pytest.raises(SystemExit) as exc:
            main(args[:i] + args[i + 2 :])
        assert exc.value.code == 2
        assert flag in capsys.readouterr().err


def test_docs_example_matches_the_output(tmp_path: Path):
    doc = (Path(__file__).parent.parent / "docs" / "howto-huggingface.md").read_text(encoding="utf-8")
    shown = doc.split("```yaml\n")[1].split("```")[0]
    rec = _run()
    rec.created_at, rec.osel_version = "2026-12-22T10:00:00Z", "0.1.0a6"
    out = export_hf_eval_results(rec, **IDS, notes="8-shot CoT, greedy decoding")
    assert shown == out.yaml_text
    assert json.loads(json.dumps(out.entries)) == out.entries


@pytest.mark.parametrize("flag", ["-o", "--card"])
@pytest.mark.parametrize("how", ["same", "case", "hardlink", "store-id"])
def test_force_never_overwrites_the_input_run(tmp_path: Path, capsys, flag: str, how: str):
    rec = _run()
    store = tmp_path / "store"
    run = osel.save_run(rec, store / f"{rec.run_id}.json")
    if flag == "-o":  # --output must end in .yaml, so the run has to have that name too
        run = run.rename(store / "run.yaml")
        if how == "store-id":
            osel.save_run(rec, store / f"{rec.run_id}.json")
            run.unlink()
            run.hardlink_to(store / f"{rec.run_id}.json")
    target = run
    if how == "case":
        target = run.with_name(run.stem.swapcase() + run.suffix)
        if not target.exists():
            pytest.skip("case-sensitive file system")
    elif how == "hardlink":
        target = tmp_path / "link.yaml"
        target.hardlink_to(run)
    before = run.read_bytes()
    ref = rec.run_id if how == "store-id" else str(run)
    args = ["--store", str(store), "export", "hf-eval-results", ref, "--model", "a/b", "--dataset",
            "c/d", "--task", "t", "--scale", "percent", "--force"]
    other = tmp_path / "other.yaml"
    args += ["-o", str(target)] if flag == "-o" else ["-o", str(other), "--card", str(target)]
    assert main(args) == 2
    assert "refusing to write" in capsys.readouterr().err
    assert run.read_bytes() == before
    assert not other.exists()


def test_size_on_disk_is_the_checked_size(tmp_path: Path):
    base = len(export_hf_eval_results(_run(), **IDS, notes="x").yaml_text.encode()) - 1
    fits = 10_000 - base
    args, out = _cli(tmp_path, "--notes", "x" * fits)
    assert main(args) == 0
    assert out.stat().st_size == 10_000
    assert b"\r" not in out.read_bytes()
    assert main([*args, "--force", "--notes", "x" * (fits + 1)]) == 2


def test_size_limit_counts_bytes_not_characters():
    with pytest.raises(InvalidInputError, match="10 kB"):
        export_hf_eval_results(_run(), **IDS, notes="é" * 6_000)


def test_possible_repetitions_are_stated_everywhere(tmp_path: Path, fixtures: Path, capsys):
    data = json.loads((fixtures / "promptfoo" / "results_baseline.json").read_text(encoding="utf-8"))
    rows = data["results"]["results"]
    data["results"]["results"] = [
        {**row, "testIdx": row["testIdx"] + 20 * k} for k in range(10) for row in rows
    ]
    src = tmp_path / "repeated.json"
    src.write_text(json.dumps(data), encoding="utf-8")
    rec = osel.import_promptfoo(src)
    assert rec.aggregates["pass"]["n"] == 200
    run = osel.save_run(rec, tmp_path / "run.json")
    out = tmp_path / "out.yaml"
    assert main(["export", "hf-eval-results", str(run), "--model", "a/b", "--dataset", "c/d",
                 "--task", "t", "--scale", "percent", "--metric", "pass", "-o", str(out)]) == 0
    printed = capsys.readouterr()
    assert "not independent examples" in " ".join(printed.err.split())
    assert "not independent examples" in _check_format(out.read_text(encoding="utf-8"))[0]["notes"]
    assert "| Run warning | " in printed.out


def test_only_warnings_that_matter_go_in_the_notes():
    rec = _run()
    rec.aggregates["other"] = dict(rec.aggregates["exact_match"])
    rec.warnings = [
        "metric 'other': only 5 scored examples; bootstrap intervals are unreliable below 30",
        "2 prediction(s) have ids not in the dataset and were ignored",
        "something osel does not know",
    ]
    out = export_hf_eval_results(rec, **IDS, metric="exact_match")
    assert "run warning: something osel does not know; metric" in out.entries[0]["notes"]
    assert "other" not in out.entries[0]["notes"] and "ignored" not in out.entries[0]["notes"]


def test_long_warnings_are_cut_with_a_count():
    rec = _run()
    rec.warnings = [f"{c}: " + c * 900 for c in "abcde"]
    out = export_hf_eval_results(rec, **IDS)
    notes = _check_format(out.yaml_text)[0]["notes"]
    assert "a: a" in notes and "b: b" in notes and "c: c" not in notes
    assert "... (3 more run warning(s) dropped; see the run); metric" in notes
    assert all(w in out.card for w in rec.warnings)  # the card has room for all of them
    rec.warnings = ["w" * 20_000, "x"]
    notes = _check_format(export_hf_eval_results(rec, **IDS).yaml_text)[0]["notes"]
    assert "... (warning cut short, 1 more run warning(s) dropped; see the run); metric" in notes
    rec.warnings = ["short", "also short"]
    assert "dropped" not in export_hf_eval_results(rec, **IDS).entries[0]["notes"]


def test_deepeval_direction_warnings_come_last_and_only_for_their_metric(fixtures: Path):
    path = fixtures / "deepeval" / "latest_test_run_mixed.json"
    with pytest.raises(InvalidInputError, match="contradict") as exc:
        osel.import_deepeval(path)
    assert "'Toxicity' (" in str(exc.value)
    rec = osel.import_deepeval(path, higher_is_better=["Toxicity"])
    direction = [w for w in rec.warnings if "verdicts do not follow" in w]
    assert len(direction) == 1
    rec.warnings = [*direction, "matters more"]

    def notes(metric: str) -> str:
        out = export_hf_eval_results(
            rec, **{**IDS, "scale": "as-is"}, metric=metric, allow_errors=True
        )
        assert ("verdicts do not follow" in out.card) == (metric == "Toxicity")
        return out.entries[0]["notes"]

    own = notes("Toxicity")
    assert own.index("matters more") < own.index("verdicts do not follow")
    for other in ("pass", "Toxicity [pass]"):
        assert "matters more" in notes(other)
        assert "verdicts do not follow" not in notes(other)


def test_pooled_lighteval_splits_are_stated(tmp_path: Path, fixtures: Path):
    source = fixtures / "lighteval" / "details_toy_mc_2026-12-21T10-00-00.000000.jsonl"
    rows = [json.loads(line) for line in source.read_text(encoding="utf-8").splitlines()]
    second = copy.deepcopy(rows)  # another split: same doc.ids, different questions
    for row in second:
        row["doc"]["query"] = "Second split. " + row["doc"]["query"]
        row["metric"] = {name: 1 for name in row["metric"]}
    for name, data, n, value in (("one", rows, 3, 66.67), ("two", rows + second, 6, 83.33)):
        path = tmp_path / f"{name}.jsonl"
        path.write_text("".join(json.dumps(row) + "\n" for row in data), encoding="utf-8")
        rec = osel.import_lighteval(path, metrics=["acc"])
        out = export_hf_eval_results(rec, **IDS)
        assert rec.aggregates["acc"]["n"] == n
        assert out.entries[0]["value"] == pytest.approx(value, abs=0.01)
        assert ("several splits" in out.entries[0]["notes"]) == (name == "two")
        assert ("several splits" in out.card) == (name == "two")


@pytest.mark.parametrize(
    "good", ["2026-01-15", "2026-01-15T10:30:00Z", "2026-01-15T10:30:00.1Z", "2026-01-15T10:30:00.123Z"]
)
def test_documented_dates_are_accepted(good: str):
    assert export_hf_eval_results(_run(), **IDS, date=good).entries[0]["date"] == good


@pytest.mark.parametrize(
    "bad",
    ["20260115", "2026-W03-4", "2026-01-15 10:30:00Z", "2026-01-15T10:30Z", "2026-01-15T10:30:00",
     "2026-01-15T10:30:00.123456Z", "2026-01-15T10:30:00+02:00", "2026-02-30", "2026-01-15T24:00:00Z",
     "2026-01-15\n", "٢٠٢٦-01-15", ""],
)
def test_other_dates_are_rejected_on_every_python(bad: str):
    with pytest.raises(InvalidInputError, match="ISO-8601"):
        export_hf_eval_results(_run(), **IDS, date=bad)


@pytest.mark.parametrize("mean", [12345678902.5, 0.123456789])
def test_value_is_not_rounded_visibly(mean: float):
    rec = _run()
    rec.aggregates["exact_match"].update(
        mean=mean, min=mean - 1, max=mean + 1, ci_low=mean - 0.1, ci_high=mean + 0.1
    )
    assert export_hf_eval_results(rec, **{**IDS, "scale": "as-is"}).entries[0]["value"] == mean


@pytest.mark.parametrize("field", ["mean", "ci_low", "ci_high", "min", "max"])
@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf")])
def test_non_finite_numbers_are_refused(field: str, value: float):
    rec = _run()
    rec.aggregates["exact_match"][field] = value
    with pytest.raises(InvalidInputError, match="non-finite"):
        export_hf_eval_results(rec, **{**IDS, "scale": "as-is"})


def test_negative_scores_cannot_be_percent():
    rec = _run()
    rec.aggregates["exact_match"].update(mean=0.5, min=-0.5)
    with pytest.raises(InvalidInputError, match="outside 0-1"):
        export_hf_eval_results(rec, **IDS)


def test_confidence_level_comes_from_the_run():
    notes = export_hf_eval_results(_run(confidence=0.9), **IDS).entries[0]["notes"]
    assert notes.startswith("90% CI ")


def test_card_escapes_html_and_carriage_returns():
    out = export_hf_eval_results(_run(), **IDS, notes="<img src=x>\rnext\r\nlast")
    assert "| Setup | &lt;img src=x&gt; next last |" in out.card
    assert "\r" not in out.card
    assert out.entries[0]["notes"].startswith("<img src=x>")


def test_as_is_hint(tmp_path: Path, capsys):
    args, _ = _cli(tmp_path)
    assert main(args) == 0
    assert "hint:" not in capsys.readouterr().err
    assert main([*args, "--force", "--scale", "as-is"]) == 0
    assert capsys.readouterr().err.count("hint:") == 1


def test_path_errors_exit_2_and_leave_nothing(tmp_path: Path, capsys):
    folder = tmp_path / "dir.yaml"
    folder.mkdir()
    blocker = tmp_path / "file"
    blocker.write_text("x", encoding="utf-8")
    args, out = _cli(tmp_path)
    for bad in (["-o", str(folder)], ["-o", str(blocker / "x.yaml")], ["--card", str(folder)],
                ["--card", str(blocker / "card.md")]):
        assert main([*args, *bad, "--force"]) == 2
        assert "internal error" not in capsys.readouterr().err
        assert not out.exists()


def test_failed_card_write_restores_the_yaml(tmp_path: Path, monkeypatch, capsys):
    card = tmp_path / "card.md"
    args, out = _cli(tmp_path, "--card", str(card), "--force")
    real = Path.write_bytes

    def fail(self: Path, data: bytes) -> int:
        if self == card:
            raise OSError("disk full")
        return real(self, data)

    monkeypatch.setattr(Path, "write_bytes", fail)
    assert main(args) == 2
    assert not out.exists() and not card.exists()
    real(out, b"old")
    assert main(args) == 2
    assert out.read_bytes() == b"old"


def test_invalid_unicode_exits_2_and_leaves_nothing(tmp_path: Path, capsys):
    args, out = _cli(tmp_path, "--card", str(tmp_path / "card.md"), "--notes", "x\ud800")
    assert main(args) == 2
    assert "not valid Unicode" in capsys.readouterr().err
    assert not out.exists() and not (tmp_path / "card.md").exists()


@pytest.mark.parametrize("mean", [10**400, "0.5"])
def test_malformed_mean_is_invalid_input(mean: Any):
    rec = _run()
    rec.aggregates["exact_match"]["mean"] = mean
    with pytest.raises(InvalidInputError, match="non-numeric"):
        export_hf_eval_results(rec, **IDS)
