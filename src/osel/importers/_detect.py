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
from osel.importers.scores import file_format, separator_advice, show_columns, wrong_separator

_LABELS = {
    "promptfoo": "a promptfoo results file",
    "lm-eval": "an lm-eval --log_samples file",
    "deepeval": "a DeepEval test run",
    "lighteval": "a lighteval details file",
    "scores": "a file of scores, one row per question",
}


def _quote(path: str, windows: bool = os.name == "nt") -> str:
    if not windows:
        return shlex.quote(path)
    # Double quotes work in cmd, PowerShell and Git Bash, which drops an unquoted backslash.
    return path if all(c.isalnum() or c in "/:._-+" for c in path) else f'"{path}"'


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


def _score_columns(path: Path, text: str) -> tuple[list[str], str] | None:
    """Column names and any separator advice, if the file looks like one row per question with a score."""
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
        return (list(row), "") if graded and len(row) > 1 else None
    delimiter = "\t" if fmt == "TSV" else ","
    advice = ""
    try:
        header = next(csv.reader([first], delimiter=delimiter), [])
        separator = wrong_separator(header, delimiter)
        if separator is not None:
            advice = separator_advice(separator)
            header = next(csv.reader([first], delimiter=separator), [])
    except csv.Error:
        return None
    columns = [c.strip() for c in header]
    by_name = path.suffix.lower() in (".csv", ".tsv", ".tab")
    if by_name or (len(columns) > 1 and {"id", "score"} & set(columns)):
        return (columns, advice) if columns else None
    return None


def _recognise(path: Path) -> tuple[str, list[str], str] | None:
    """The import source, the columns of a scores file, and what to fix in the file first."""
    with path.open("rb") as fh:
        magic = fh.read(4)
    if magic == b"PAR1":
        return "lighteval", [], ""
    utf16 = magic[:2] in (b"\xff\xfe", b"\xfe\xff")
    fixes = ["it is a UTF-16 file; save it as UTF-8"] if utf16 else []
    text = path.read_text(encoding="utf-16" if utf16 else "utf-8").removeprefix("\ufeff")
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
        return ("lighteval", [], "; ".join(fixes)) if _tool(data[0]) == "lighteval" else None
    if isinstance(data, dict):
        if "run_id" in data:
            return None
        tool = _tool(data)
        if tool is not None:
            return tool, [], "; ".join(fixes)
        if is_document and path.suffix.lower() == ".json" and not {"id", "score"} <= set(data):
            return None
    elif is_document:
        return None
    found = _score_columns(path, text)
    if found is None:
        return None
    columns, advice = found
    return "scores", columns, "; ".join([*fixes, *([advice] if advice else [])])


def import_hint(path: Path) -> str | None:
    """What the file looks like and the command that imports it, or ``None`` if not recognised."""
    try:
        found = _recognise(path)
    except (OSError, ValueError):
        return None
    if found is None:
        return None
    source, columns, fix = found
    options = note = ""
    if source == "scores":
        options += "" if "id" in columns else " --id COLUMN"
        options += "" if "score" in columns else " --score COLUMN"
        if options:
            note = f"\n  Replace COLUMN with one of: {show_columns(columns)}"
    problem = f"{path} is not an osel run; it looks like {_LABELS[source]}."
    if fix:
        problem += f"\n  First fix the file: {fix}."
    name = f"./{path}" if str(path).startswith("-") else str(path)
    if any(c in name for c in "$`%"):
        return (
            f"{problem}\n  Its path contains $, ` or %, which a shell may expand. Rename it, then import it "
            f"with `osel import {source}`"
        )
    # The output keeps the full input name, so two inputs never share an output and none is overwritten.
    return (
        f"{problem} Import it, then use the new file:\n"
        f"  osel import {source} {_quote(name)}{options} -o {_quote(f'{name}.run.json')}{note}"
    )
