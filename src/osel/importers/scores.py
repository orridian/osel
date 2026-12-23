"""Import a file with one row per question and the score(s) your own script gave it.

Reads CSV, TSV and JSON Lines. The format comes from the file name (``.csv``, ``.tsv``/``.tab``,
``.jsonl``/``.ndjson``/``.json``), or from the content for any other name.

Pairing key. Each row becomes one example whose ID is the text of its id column. Rows are never paired by
position: a file without the id column is refused. The dataset identity is built from the set of IDs
only, because that is all such a file says about its questions: files with different IDs are
incompatible, but osel cannot see that the same ID stands for a different question. IDs that are only row
numbers (0, 1, 2, ... or 1, 2, 3, ... in file order) get a warning. Examples are stored
in ID order, so the row order of the file has no effect on any number.

osel does not grade anything. A number is taken as it is; ``true``/``false`` and ``pass``/``fail`` become
1/0 only if every non-empty value of the column is one of those words. An empty cell, a JSON ``null`` or
a missing JSON key is an unscored example (a per-example error), never 0.
"""

from __future__ import annotations

import csv
import io
import math
import re
import threading
from collections import Counter
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from osel import _jsonio
from osel.errors import InvalidInputError, MetricError
from osel.record import RunRecord
from osel.schema import Example

_METRIC_REF = "osel.importers.scores:FileScore"
_WORDS = {"true": 1.0, "false": 0.0, "pass": 1.0, "fail": 0.0}
# ASCII digits only: float() would also accept "1_000" and other scripts' digits.
_NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")
_NON_FINITE = re.compile(r"[+-]?(?:nan|inf|infinity)", re.IGNORECASE)
# The variance squares each score; beyond this size that overflows a float.
MAX_ABS_SCORE = 1e100
# csv.field_size_limit is one setting for the whole process, so only one thread may change it at a time.
_FIELD_LIMIT_LOCK = threading.Lock()
_JSON_SUFFIXES = (".jsonl", ".ndjson", ".json")
_TSV_SUFFIXES = (".tsv", ".tab")


class FileScore:
    """A metric that returns the score read from the file; an unscored row is a per-example error."""

    version = "scores-1"

    def __init__(self, name: str, higher_is_better: bool = True) -> None:
        self.name = name
        self.higher_is_better = bool(higher_is_better)

    def score(self, prediction: Any, example: Example) -> float:
        value = prediction[self.name]
        if value is None:
            raise MetricError(f"unscored: no value in column {self.name!r}")
        return float(value)


def _repeated(names: Iterable[str]) -> frozenset[str]:
    return frozenset(name for name, n in Counter(names).items() if n > 1)


class _JsonRow(dict[str, Any]):
    """A JSON object that remembers which keys were written more than once."""

    repeated: frozenset[str] = frozenset()


def _json_row(pairs: list[tuple[str, Any]]) -> _JsonRow:
    row = _JsonRow(pairs)
    if len(row) != len(pairs):
        row.repeated = _repeated(k for k, _ in pairs)
    return row


def show(value: Any) -> str:
    """``repr`` cut to a length that fits in an error message."""
    if isinstance(value, (list, dict)):  # repr of a deeply nested value can exhaust the stack
        return f"a JSON {'array' if isinstance(value, list) else 'object'}"
    text = repr(value)
    return text if len(text) <= 80 else text[:80] + "..."


def show_columns(columns: list[str]) -> str:
    shown = ", ".join(show(c) for c in columns[:20])
    return shown + (f" and {len(columns) - 20} more" if len(columns) > 20 else "")


def file_format(path: Path, text: str) -> str:
    """``"JSON Lines"``, ``"TSV"`` or ``"CSV"``, from the file name or else the content."""
    suffix = path.suffix.lower()
    if suffix in _JSON_SUFFIXES:
        return "JSON Lines"
    if suffix in _TSV_SUFFIXES:
        return "TSV"
    if suffix == ".csv":
        return "CSV"
    start = text.lstrip()
    if start.startswith(("{", "[")):
        return "JSON Lines"
    return "TSV" if "\t" in start.partition("\n")[0] else "CSV"


def _read_text(path: Path, encoding: str) -> str:
    try:
        text = path.read_text(encoding=encoding)
    except FileNotFoundError:
        raise InvalidInputError(f"file not found: {path}") from None
    except UnicodeDecodeError as exc:
        raise InvalidInputError(
            f"cannot read {path} as {encoding}: {exc.reason} at byte {exc.start}; save the file as UTF-8"
        ) from None
    except LookupError:
        raise InvalidInputError(f"unknown encoding: {encoding}") from None
    except (OSError, ValueError) as exc:
        raise InvalidInputError(f"cannot read {path}: {exc}") from exc
    return text.removeprefix("\ufeff")


def wrong_separator(header: list[str], delimiter: str) -> str | None:
    """The separator a one-column header seems to use instead of ``delimiter``."""
    if len(header) != 1:
        return None
    return next((c for c in (";", "\t", ",") if c != delimiter and c in header[0]), None)


def separator_advice(separator: str) -> str:
    label = "a tab" if separator == "\t" else repr(separator)
    return (
        f"the columns seem to be separated by {label}; save the file with commas as .csv (and decimals "
        "with a point, such as 0.85), or with tabs as .tsv"
    )


_Rows = list[tuple[int, dict[str, Any]]]


def _read_table(path: Path, text: str, delimiter: str) -> tuple[list[str], _Rows, frozenset[str]]:
    """Header, ``(line number, row)`` pairs and the header names that occur more than once."""
    header: list[str] = []
    rows: _Rows = []
    # The default limit (131,072 characters) is smaller than a long model answer.
    with _FIELD_LIMIT_LOCK:
        old_limit = csv.field_size_limit(min(max(len(text), 131_072), 2**31 - 1))
        try:
            # strict: an unclosed quote is an error instead of silently swallowing the rows after it.
            reader = csv.reader(io.StringIO(text, newline=""), delimiter=delimiter, strict=True)
            line = 1
            for fields in reader:
                start, line = line, reader.line_num + 1
                if not fields or (len(fields) == 1 and not fields[0].strip()):
                    continue
                if not header:
                    header = [name.strip() for name in fields]
                    separator = wrong_separator(header, delimiter)
                    if separator is not None:
                        raise InvalidInputError(f"{path}: {separator_advice(separator)}")
                    continue
                if len(fields) != len(header):
                    raise InvalidInputError(
                        f"{path}: line {start} has {len(fields)} field{'s' * (len(fields) != 1)} "
                        f"but the header has {len(header)}; put quotes around a value that contains the separator"
                    )
                rows.append((start, dict(zip(header, fields, strict=True))))
        except csv.Error as exc:
            raise InvalidInputError(f"{path}: line {line} is not valid CSV ({exc})") from None
        finally:
            csv.field_size_limit(old_limit)
    return header, rows, _repeated(header)


def _read_json_lines(path: Path, text: str) -> tuple[list[str], _Rows, frozenset[str]]:
    columns: dict[str, None] = {}
    rows: _Rows = []
    repeated: frozenset[str] = frozenset()
    for lineno, line in _jsonio.json_lines(text):
        if not line.strip():
            continue
        if not rows and line.lstrip().startswith("["):
            raise InvalidInputError(
                f"{path}: line {lineno} starts a JSON array; write one object per line (JSON Lines)"
            )
        try:
            row = _jsonio.loads(line, object_pairs_hook=_json_row)
        except ValueError as exc:
            raise InvalidInputError(
                f"{path}: line {lineno} is not valid JSON ({_jsonio.error_text(exc)}); "
                "expected one JSON object per line"
            ) from None
        if not isinstance(row, _JsonRow):
            raise InvalidInputError(f"{path}: line {lineno} is not a JSON object")
        columns.update(dict.fromkeys(row))
        repeated |= row.repeated
        rows.append((lineno, row))
    return list(columns), rows, repeated


def _row_id(value: Any, where: str, column: str) -> str:
    if isinstance(value, int) and not isinstance(value, bool):
        value = str(value)
    if isinstance(value, str):
        if value.strip():
            return value
    elif value is not None:
        raise InvalidInputError(
            f"{where}: id column {column!r} holds {show(value)}; expected text or a whole number"
        )
    raise InvalidInputError(f"{where}: empty id in column {column!r}; every row needs one")


def _is_empty(value: Any) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def _word(value: Any) -> float | None:
    if isinstance(value, bool):
        return float(value)
    return _WORDS.get(value.strip().lower()) if isinstance(value, str) else None


def _number(value: Any, where: str) -> float:
    number: float | None = None
    if isinstance(value, (int, float)):
        try:
            number = float(value)
        except OverflowError:
            number = math.inf
    elif isinstance(value, str):
        cell = value.strip()
        if _NUMBER.fullmatch(cell) or _NON_FINITE.fullmatch(cell):
            number = float(cell)
    if number is None:
        raise InvalidInputError(
            f"{where} is {show(value)}, not a number; use numbers such as 1, 0 or 0.75, or only "
            "true/false or pass/fail in the whole column, and leave a cell empty if it was not scored"
        )
    if not math.isfinite(number):
        raise InvalidInputError(
            f"{where} is {show(value)}, not a finite number; leave the cell empty if it was not scored"
        )
    if abs(number) > MAX_ABS_SCORE:
        raise InvalidInputError(f"{where} is {show(value)}, too large to average (limit {MAX_ABS_SCORE:g})")
    return number


def _column(path: Path, rows: _Rows, column: str) -> tuple[list[float | None], bool]:
    """The column's scores (None = unscored) and whether they were true/false or pass/fail."""
    filled = [(line, row[column]) for line, row in rows if not _is_empty(row.get(column))]
    if not filled:
        raise InvalidInputError(f"{path}: column {column!r} has no scores; every cell is empty")
    words = [(line, value) for line, value in filled if _word(value) is not None]
    if words and len(words) != len(filled):
        other_line, other = next((n, v) for n, v in filled if _word(v) is None)
        raise InvalidInputError(
            f"{path}: column {column!r} mixes {show(words[0][1])} (line {words[0][0]}) with "
            f"{show(other)} (line {other_line}); use only true/false or pass/fail, or only numbers"
        )
    scores: list[float | None] = []
    for line, row in rows:
        value = row.get(column)
        if _is_empty(value):
            scores.append(None)
        elif words:
            scores.append(_word(value))
        else:
            scores.append(_number(value, f"{path}: line {line} column {column!r}"))
    return scores, bool(words)


def _names(value: Iterable[str]) -> list[str]:
    """Distinct names in order; a single string means one name, not its letters."""
    return [value] if isinstance(value, str) else list(dict.fromkeys(value))


def import_scores(
    path: str | Path,
    *,
    id_column: str = "id",
    score_columns: Iterable[str] = ("score",),
    lower_is_better: Iterable[str] = (),
    name: str | None = None,
    encoding: str = "utf-8",
) -> RunRecord:
    """Build a run record from a CSV, TSV or JSON Lines file with one row per question (not saved).

    ``id_column``: the column that names the question; two files are paired by it, never by row order.
    ``score_columns``: the column(s) to import; each becomes one metric with the column's name.
    ``lower_is_better``: imported columns where a lower value is better (default: higher is better).

    What was read and assumed is recorded in the run's ``config`` (``source``, ``format``, ``rows``,
    ``id_column``, ``score_columns``).
    """
    from osel.runner import evaluate

    src = Path(path)
    wanted = _names(score_columns)
    lower = _names(lower_is_better)
    if not wanted:
        raise InvalidInputError("give at least one score column")
    if "" in (id_column, *wanted):
        raise InvalidInputError(
            "a column with no name cannot be used (it often holds row numbers); name it in the file's header"
        )
    if id_column in wanted:
        raise InvalidInputError(f"column {id_column!r} cannot be both the id and a score")
    stray = [c for c in lower if c not in wanted]
    if stray:
        raise InvalidInputError(
            f"--lower-is-better names column(s) not being imported: {show_columns(stray)}"
        )

    text = _read_text(src, encoding)
    fmt = file_format(src, text)
    if fmt == "JSON Lines":
        columns, rows, repeated = _read_json_lines(src, text)
    else:
        columns, rows, repeated = _read_table(src, text, "\t" if fmt == "TSV" else ",")
    if not rows:
        raise InvalidInputError(f"{src}: no rows found; expected one row per question")
    if id_column not in columns:
        raise InvalidInputError(
            f"{src}: no {id_column!r} column; the columns are {show_columns(columns)}. Name the column "
            "that identifies each question with --id COLUMN. osel does not pair rows by row order"
        )
    missing = [c for c in wanted if c not in columns]
    if missing:
        raise InvalidInputError(
            f"{src}: no {show(missing[0])} column; the columns are {show_columns(columns)}. "
            "Name the score column with --score COLUMN"
        )
    clash = [c for c in (id_column, *wanted) if c in repeated]
    if clash:
        raise InvalidInputError(f"{src}: more than one {show(clash[0])} column; rename or remove one")

    lines: dict[str, int] = {}
    for line, row in rows:
        ex_id = _row_id(row.get(id_column), f"{src}: line {line}", id_column)
        if ex_id in lines:
            raise InvalidInputError(
                f"{src}: id {show(ex_id)} appears more than once (lines {lines[ex_id]} and {line}); each "
                "question needs one row. If these are repeated runs, average them or keep one run"
            )
        lines[ex_id] = line

    read = {c: _column(src, rows, c) for c in wanted}
    predictions = {ex_id: {c: read[c][0][i] for c in wanted} for i, ex_id in enumerate(lines)}
    specs: list[str | dict[str, Any]] = [
        {"use": _METRIC_REF, "params": {"name": c, "higher_is_better": c not in lower}} for c in wanted
    ]
    record = evaluate(
        [{"id": ex_id, "input": ex_id} for ex_id in sorted(lines)],
        metrics=specs, predictions=predictions, name=name or src.stem, record_predictions=False,
    )
    source = src.name.encode("utf-8", "replace").decode("utf-8")
    record.config["importer"] = "scores"
    record.config["source"] = source
    record.config["format"] = fmt
    record.config["rows"] = len(rows)
    record.config["id_column"] = id_column
    record.config["score_columns"] = [
        {
            "name": c,
            "higher_is_better": c not in lower,
            "scored": sum(v is not None for v in read[c][0]),
            "unscored": sum(v is None for v in read[c][0]),
            "words_read_as_1_0": read[c][1],
        }
        for c in wanted
    ]
    record.dataset["path"] = source
    ids = list(lines)
    if len(ids) > 1 and any(ids == [str(i) for i in range(k, k + len(ids))] for k in (0, 1)):
        record.warnings.insert(
            0,
            "the ids are just row numbers, so a comparison is only valid if both files list the same "
            "questions in the same order",
        )
    return record


def summary(record: RunRecord) -> dict[str, Any]:
    """What :func:`import_scores` read and assumed, for display."""
    keys = ("source", "format", "rows", "id_column", "score_columns")
    return {k: record.config[k] for k in keys}


def render_summary(record: RunRecord) -> str:
    s = summary(record)
    out = [
        f"Read {s['source']} as {s['format']}: {s['rows']} row{'s' * (s['rows'] != 1)}, one per question, "
        f"ids from column {s['id_column']!r}"
    ]
    for c in s["score_columns"]:
        out.append(
            f"  {c['name']!r}: {c['scored']} scored, {c['unscored']} unscored; "
            f"{'higher' if c['higher_is_better'] else 'lower'} is better"
            + ("; true/false or pass/fail read as 1/0" if c["words_read_as_1_0"] else "")
        )
    return "\n".join(out)
