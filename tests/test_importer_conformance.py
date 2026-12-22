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
5. a missing file is InvalidInputError;
6. raw U+2028 / U+2029 / U+0085 inside a JSON string (legal JSON, written by tools that use
   ``ensure_ascii=False``) and CRLF line endings do not break a valid file;
7. integers over 4300 digits and very deep nesting are InvalidInputError (they raise plain
   ValueError / RecursionError from ``json.loads``, not JSONDecodeError);
8. an unpaired surrogate escape (``"\\ud800"``) in a hashed field is InvalidInputError.

Cases marked ``needs_fix_144`` are known failures of the existing importers that are fixed by
PR #144 (fix/jsonl-unicode-lines). They are strict xfails: once #144 is merged into this
branch they start passing and the marks must be removed.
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


def _lm_eval_set_text(src: Path, dst: Path, text: str) -> None:
    lines = [ln for ln in src.read_text(encoding="utf-8").split("\n") if ln.strip()]
    obj = json.loads(lines[0])
    obj["doc"]["question"] = text
    obj.pop("doc_hash", None)  # so the importer hashes the doc itself
    lines[0] = json.dumps(obj, ensure_ascii=False)
    dst.write_text("\r\n".join(lines) + "\r\n", encoding="utf-8", newline="")


def _promptfoo_set_text(src: Path, dst: Path, text: str) -> None:
    data = json.loads(src.read_text(encoding="utf-8"))
    data["results"]["results"][0]["vars"] = {"text": text}
    dst.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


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
    # writes a copy of the fixture with one hashed text field (part of the pairing key or dataset
    # identity) set to the given string
    set_text: Callable[[Path, Path, str], None]
    kwargs: dict[str, Any] = field(default_factory=dict)
    cli_args: list[str] = field(default_factory=list)
    # checks this importer is known to fail until PR #144 lands (strict xfail; remove after)
    needs_fix_144: set[str] = field(default_factory=set)


CASES: list[Case] = [
    Case("lm-eval", import_lm_eval, FIX / "lm_eval" / "samples_toy_baseline.jsonl",
         _dup_jsonl_line, _lm_eval_set_text, {"metrics": ["acc"]}, ["--metric", "acc"],
         needs_fix_144={"separators", "huge-int", "deep", "surrogate"}),
    Case("promptfoo", import_promptfoo, FIX / "promptfoo" / "results_baseline.json",
         _dup_promptfoo_result, _promptfoo_set_text,
         needs_fix_144={"huge-int", "deep", "surrogate"}),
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
    "huge-int": b'{"doc_id": 0, "results": ' + b"1" * 5000 + b"}\n",
    "deep": b"[" * 100_000 + b"]" * 100_000,
}

ids = [c.name for c in CASES]


def _known(request: pytest.FixtureRequest, case: Case, check: str) -> None:
    if check in case.needs_fix_144:
        request.applymarker(pytest.mark.xfail(
            strict=True, reason=f"{case.name}: {check} is fixed by PR #144 (fix/jsonl-unicode-lines)"
        ))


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
def test_garbage_is_refused(
    case: Case, kind: str, tmp_path: Path, request: pytest.FixtureRequest
) -> None:
    _known(request, case, kind)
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


@pytest.mark.parametrize("sep", ["\u2028", "\u2029", "\u0085"], ids=["u2028", "u2029", "u0085"])
@pytest.mark.parametrize("case", CASES, ids=ids)
def test_unicode_line_separators_inside_strings_are_valid(
    case: Case, sep: str, tmp_path: Path, request: pytest.FixtureRequest
) -> None:
    _known(request, case, "separators")
    src = tmp_path / ("sep" + case.fixture.suffix)
    case.set_text(case.fixture, src, f"one{sep}two")
    assert sep in src.read_text(encoding="utf-8")
    base = case.importer(case.fixture, **case.kwargs)
    rec = case.importer(src, **case.kwargs)
    assert len(rec.examples) == len(base.examples)


@pytest.mark.parametrize("case", CASES, ids=ids)
def test_unpaired_surrogate_is_refused(
    case: Case, tmp_path: Path, request: pytest.FixtureRequest
) -> None:
    _known(request, case, "surrogate")
    src = tmp_path / ("sur" + case.fixture.suffix)
    # write a placeholder, then put the escape in the file: the file itself is valid UTF-8 JSON
    case.set_text(case.fixture, src, "xSURROGATEy")
    text = src.read_text(encoding="utf-8")
    assert "xSURROGATEy" in text
    src.write_text(text.replace("SURROGATE", "\\ud800"), encoding="utf-8", newline="")
    with pytest.raises(InvalidInputError):
        case.importer(src, **case.kwargs)
    code = main(["--store", str(tmp_path / "runs"), "import", case.name, str(src), *case.cli_args])
    assert code == 2
