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
    assert entry["date"] == rec.created_at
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
    assert "not informative" in out.entries[0]["notes"] and "100.00 to 100.00" not in out.card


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
