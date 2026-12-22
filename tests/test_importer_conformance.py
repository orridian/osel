"""Conformance suite every importer must pass (see docs/contributing-an-importer.md).

To register an importer, add one ``Case`` to ``CASES`` (``scripts/new_importer.py`` does this for
you). Each case names the importer function, the ``osel import`` sub-command, a valid fixture
written by the real tool, keyword arguments needed to import it, and a function that writes a
copy of the fixture with one test case duplicated.

Checks, for every registered importer:

1. the valid fixture imports, with unique, non-empty string example IDs and finite scores;
2. importing twice gives identical examples, scores and dataset identity (deterministic);
3. a file with a duplicated test case is refused with InvalidInputError;
4. garbage input (empty, binary, wrong JSON shape, truncated) is refused with InvalidInputError,
   and ``osel import <name> FILE`` exits with code 2 instead of a traceback;
5. a missing file is InvalidInputError.
"""

from __future__ import annotations

import json
import math
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest

from osel.cli import main
from osel.errors import InvalidInputError
from osel.importers import import_lm_eval, import_promptfoo

FIX = Path(__file__).parent / "fixtures"


def _dup_jsonl_line(src: Path, dst: Path) -> None:
    lines = [ln for ln in src.read_text(encoding="utf-8").splitlines() if ln.strip()]
    dst.write_text("\n".join([*lines, lines[0]]) + "\n", encoding="utf-8")


def _dup_promptfoo_result(src: Path, dst: Path) -> None:
    data = json.loads(src.read_text(encoding="utf-8"))
    data["results"]["results"].append(data["results"]["results"][0])
    dst.write_text(json.dumps(data), encoding="utf-8")


@dataclass
class Case:
    name: str  # `osel import <name>` sub-command
    importer: Callable[..., Any]
    fixture: Path
    duplicate: Callable[[Path, Path], None]
    kwargs: dict[str, Any] = field(default_factory=dict)
    cli_args: list[str] = field(default_factory=list)


CASES: list[Case] = [
    Case("lm-eval", import_lm_eval, FIX / "lm_eval" / "samples_toy_baseline.jsonl",
         _dup_jsonl_line, {"metrics": ["acc"]}, ["--metric", "acc"]),
    Case("promptfoo", import_promptfoo, FIX / "promptfoo" / "results_baseline.json",
         _dup_promptfoo_result),
    # new-importer-cases (scripts/new_importer.py inserts new cases above this line)
]

GARBAGE: dict[str, bytes] = {
    "empty": b"",
    "whitespace": b"\n\n  \n",
    "binary": bytes(range(256)) * 4,
    "not-json": b"this is not an evaluation results file\n",
    "json-null": b"null",
    "json-list": b"[]",
    "json-object": b"{}",
    "json-number": b"42",
    "truncated": b'{"results": [{"id": 1, ',
    "wrong-shape": b'{"results": "nope", "doc_id": []}\n',
}

ids = [c.name for c in CASES]


def _snapshot(record: Any) -> Any:
    return (
        [(e["id"], e.get("scores")) for e in record.examples],
        record.dataset,
        sorted(record.metrics),
    )


@pytest.mark.parametrize("case", CASES, ids=ids)
def test_valid_fixture_imports_with_unique_ids_and_finite_scores(case: Case) -> None:
    rec = case.importer(case.fixture, **case.kwargs)
    got = [e["id"] for e in rec.examples]
    assert got, "no examples imported"
    assert all(isinstance(i, str) and i for i in got)
    assert len(got) == len(set(got)), "example IDs are not unique"
    for e in rec.examples:
        for metric, value in (e.get("scores") or {}).items():
            assert isinstance(value, float) and math.isfinite(value), (metric, value)
    assert rec.config.get("importer"), "record.config['importer'] must name the source tool"


@pytest.mark.parametrize("case", CASES, ids=ids)
def test_import_is_deterministic(case: Case) -> None:
    a = case.importer(case.fixture, **case.kwargs)
    b = case.importer(case.fixture, **case.kwargs)
    assert _snapshot(a) == _snapshot(b)


@pytest.mark.parametrize("case", CASES, ids=ids)
def test_duplicate_test_case_is_refused(case: Case, tmp_path: Path) -> None:
    dup = tmp_path / ("dup" + case.fixture.suffix)
    case.duplicate(case.fixture, dup)
    with pytest.raises(InvalidInputError):
        case.importer(dup, **case.kwargs)


@pytest.mark.parametrize("kind", sorted(GARBAGE))
@pytest.mark.parametrize("case", CASES, ids=ids)
def test_garbage_is_refused(case: Case, kind: str, tmp_path: Path) -> None:
    bad = tmp_path / ("bad" + case.fixture.suffix)
    bad.write_bytes(GARBAGE[kind])
    with pytest.raises(InvalidInputError):
        case.importer(bad, **case.kwargs)


@pytest.mark.parametrize("case", CASES, ids=ids)
def test_cli_exits_2_on_garbage(case: Case, tmp_path: Path) -> None:
    bad = tmp_path / ("bad" + case.fixture.suffix)
    bad.write_bytes(GARBAGE["binary"])
    code = main(["--store", str(tmp_path / "runs"), "import", case.name, str(bad), *case.cli_args])
    assert code == 2


@pytest.mark.parametrize("case", CASES, ids=ids)
def test_missing_file_is_refused(case: Case, tmp_path: Path) -> None:
    with pytest.raises(InvalidInputError):
        case.importer(tmp_path / ("missing" + case.fixture.suffix), **case.kwargs)
