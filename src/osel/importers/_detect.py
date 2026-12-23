"""Recognise another tool's results file that was given where a run was expected (internal).

Used only after a file failed to load as a run. It looks at the file's structure, imports nothing and
never raises: an unrecognised file gives ``None`` and the caller keeps its original error.
"""

from __future__ import annotations

import csv
import json
import os
import shlex
from pathlib import Path
from typing import Any

from osel import _jsonio
from osel.importers.scores import file_format, show_columns

_LABELS = {
    "promptfoo": "a promptfoo results file",
    "lm-eval": "an lm-eval --log_samples file",
    "deepeval": "a DeepEval test run",
    "lighteval": "a lighteval details file",
    "scores": "a file of scores, one row per question",
}


def _quote(path: str) -> str:
    if os.name != "nt":
        return shlex.quote(path)
    return path if all(c.isalnum() or c in "\\/:._-+" for c in path) else f'"{path}"'


def _tool(obj: dict[str, Any]) -> str | None:
    """The tool that writes JSON objects like this one."""
    results = obj.get("results")
    if isinstance(results, dict) and isinstance(results.get("results"), list):
        return "promptfoo"
    if any(k in obj for k in ("testCases", "conversationalTestCases", "testRunData", "testRunLink")):
        return "deepeval"
    if "doc_id" in obj and any(k in obj for k in ("metrics", "resps", "filtered_resps")):
        return "lm-eval"
    if (isinstance(obj.get("doc"), dict) and "metric" in obj) or ("example" in obj and "metrics" in obj):
        return "lighteval"
    return None


def _score_columns(path: Path, text: str) -> list[str] | None:
    """The column names if the file looks like one row per question with a score."""
    first = next((line for line in text.split("\n") if line.strip()), "")
    fmt = file_format(path, text)
    if fmt == "JSON Lines":
        try:
            row = _jsonio.loads(first)
        except ValueError:
            return None
        if not isinstance(row, dict):
            return None
        graded = "score" in row or (
            not {"input", "output"} & set(row) and any(isinstance(v, (int, float)) for v in row.values())
        )
        return list(row) if graded and len(row) > 1 else None
    try:
        header = next(csv.reader([first], delimiter="\t" if fmt == "TSV" else ","), [])
    except csv.Error:
        return None
    columns = [c.strip() for c in header]
    by_name = path.suffix.lower() in (".csv", ".tsv", ".tab")
    if by_name or (len(columns) > 1 and {"id", "score"} & set(columns)):
        return columns or None
    return None


def _recognise(path: Path) -> tuple[str, list[str]] | None:
    with path.open("rb") as fh:
        if fh.read(4) == b"PAR1":
            return "lighteval", []
    text = path.read_text(encoding="utf-8").removeprefix("\ufeff")
    is_document = True
    try:
        data = _jsonio.loads(text)
    except json.JSONDecodeError:
        is_document = False
        try:
            data = _jsonio.loads(next((line for line in text.split("\n") if line.strip()), ""))
        except ValueError:
            data = None
    if isinstance(data, list) and data and isinstance(data[0], dict):
        # Only the lighteval importer reads a JSON array.
        return ("lighteval", []) if _tool(data[0]) == "lighteval" else None
    if isinstance(data, dict):
        if "run_id" in data:
            return None
        tool = _tool(data)
        if tool is not None:
            return tool, []
        if is_document and path.suffix.lower() == ".json" and not {"id", "score"} <= set(data):
            return None
    elif is_document:
        return None
    columns = _score_columns(path, text)
    return None if columns is None else ("scores", columns)


def import_hint(path: Path) -> str | None:
    """What the file looks like and the command that imports it, or ``None`` if not recognised."""
    try:
        found = _recognise(path)
    except (OSError, ValueError):
        return None
    if found is None:
        return None
    source, columns = found
    options = note = ""
    if source == "scores":
        options += "" if "id" in columns else " --id COLUMN"
        options += "" if "score" in columns else " --score COLUMN"
        if options:
            note = f"\n  Replace COLUMN with one of: {show_columns(columns)}"
    # The output keeps the full input name, so two inputs never share an output and none is overwritten.
    return (
        f"{path} is not an osel run; it looks like {_LABELS[source]}. Import it, then use the new file:\n"
        f"  osel import {source} {_quote(str(path))}{options} -o {_quote(f'{path}.run.json')}{note}"
    )
