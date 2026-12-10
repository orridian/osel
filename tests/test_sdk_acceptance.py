"""Acceptance tests for the Python SDK (Task 1.3, acceleration program).

Passing tests pin the behavior the public API already has. Tests marked
``xfail(strict=True)`` describe the proposed in-memory API for 0.1.0a2
(operations/acceleration/sdk-acceptance.md); when it lands, remove the marker.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import osel
from osel import compare_runs, load_dataset, load_run, run_evaluation, save_run
from osel.config import config_from_mapping
from osel.errors import IncompatibleRunsError, InvalidInputError

QS = Path(__file__).resolve().parents[1] / "examples" / "quickstart"


def _run(predictions: str):
    cfg = config_from_mapping(
        {"dataset": "data.jsonl", "predictions": predictions, "metrics": ["exact_match"]}, QS
    )
    return run_evaluation(cfg)


def test_dataset_loading_and_identity_is_content_based():
    ds = load_dataset(QS / "data.jsonl")
    assert len(ds) == 10 and ds.identity.startswith("sha256:")


def test_config_from_mapping_runs_without_a_config_file():
    rec = _run("predictions_v1.jsonl")
    assert rec.aggregates["exact_match"]["mean"] == pytest.approx(0.8)


def test_results_are_accessible_per_example_and_round_trip(tmp_path):
    rec = _run("predictions_v1.jsonl")
    assert rec.scores_by_id("exact_match")["q01"] in (0.0, 1.0)
    path = save_run(rec, tmp_path / "r.json")
    assert load_run(path).to_dict() == json.loads(path.read_text(encoding="utf-8"))


def test_compare_matches_cli_semantics():
    cmp = compare_runs(_run("predictions_v1.jsonl"), _run("predictions_v2.jsonl"))
    m = cmp.metrics[0]
    assert m.delta == pytest.approx(-0.2)
    assert m.ci_excludes_zero is False


def test_incompatible_runs_are_refused(tmp_path):
    other = tmp_path / "d.jsonl"
    other.write_text('{"id": "x", "input": "a", "reference": "a"}\n', encoding="utf-8")
    (tmp_path / "p.jsonl").write_text('{"id": "x", "output": "a"}\n', encoding="utf-8")
    cfg = config_from_mapping(
        {"dataset": "d.jsonl", "predictions": "p.jsonl", "metrics": ["exact_match"]}, tmp_path
    )
    with pytest.raises(IncompatibleRunsError):
        compare_runs(_run("predictions_v1.jsonl"), run_evaluation(cfg))


def test_invalid_config_raises_with_details():
    with pytest.raises(InvalidInputError) as exc:
        config_from_mapping({"metrics": []}, QS)
    assert exc.value.details


@pytest.mark.xfail(strict=True, reason="proposed: in-memory evaluate() for 0.1.0a2")
def test_proposed_in_memory_evaluate():
    examples = [{"id": "a", "input": "2+2", "reference": "4"}, {"id": "b", "input": "3+3", "reference": "6"}]
    rec = osel.evaluate(  # type: ignore[attr-defined]
        examples, predict=lambda ex: "4", metrics=["exact_match"], name="toy", seed=0
    )
    assert rec.aggregates["exact_match"]["mean"] == pytest.approx(0.5)
    assert rec.dataset["identity"] == load_dataset_identity(examples)


def load_dataset_identity(examples):  # helper for the proposed test
    from osel.dataset import compute_identity
    from osel.schema import example_from_dict

    return compute_identity([example_from_dict(e) for e in examples])


@pytest.mark.xfail(strict=True, reason="proposed: top-level export (issue #27)")
def test_proposed_top_level_exports():
    assert hasattr(osel, "find_regressions") and hasattr(osel, "config_from_mapping")
