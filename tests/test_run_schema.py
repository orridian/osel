"""The published JSON Schema matches what osel actually writes."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import osel
from osel.config import config_from_mapping

jsonschema = pytest.importorskip("jsonschema")

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = json.loads((ROOT / "schemas" / "run-record-v1.schema.json").read_text(encoding="utf-8"))


def _validate(record: dict) -> None:
    jsonschema.Draft202012Validator.check_schema(SCHEMA)
    jsonschema.Draft202012Validator(SCHEMA).validate(record)


def test_file_based_run_matches_schema():
    qs = ROOT / "examples" / "quickstart"
    cfg = config_from_mapping(
        {"dataset": "data.jsonl", "predictions": "predictions_v1.jsonl",
         "metrics": ["exact_match", "token_f1"]},
        qs,
    )
    _validate(json.loads(json.dumps(osel.run_evaluation(cfg).to_dict())))


def test_in_memory_run_with_errors_matches_schema():
    def predict(inp):
        if inp == "bad":
            raise ValueError("nope")
        return inp

    rec = osel.evaluate(
        [{"id": "a", "input": "x", "reference": "x"}, {"id": "b", "input": "bad", "reference": "y"}],
        predict=predict, metrics=["exact_match"],
    )
    _validate(json.loads(json.dumps(rec.to_dict())))


def test_schema_version_matches_code():
    from osel.record import RUN_SCHEMA_VERSION

    assert SCHEMA["properties"]["schema_version"]["const"] == RUN_SCHEMA_VERSION
