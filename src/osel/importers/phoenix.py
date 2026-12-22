"""Import an Arize Phoenix experiment export (JSON or CSV) as an osel run.

Phoenix serves every experiment as a file at ``GET /v1/experiments/{experiment_id}/json`` and
``.../csv`` (``src/phoenix/server/api/routers/v1/experiments.py``: ``get_experiment_json``,
``get_experiment_csv`` in Arize-ai/phoenix). The experiment page's *Download JSON* / *Download
CSV* menu fetches the same URLs, and ``phoenix.client``'s ``experiments.get_experiment`` reads the
JSON one. osel reads the file; it never calls Phoenix.

The JSON file is a list with one record per run (one dataset example x one repetition)::

    {"example_id", "repetition_number", "input", "reference_output", "output", "error",
     "latency_ms", "start_time", "end_time", "trace_id", "prompt_token_count",
     "completion_token_count",
     "annotations": [{"name", "annotator_kind", "label", "score", "explanation", "trace_id",
                      "error", "metadata", "start_time", "end_time"}, ...]}

The CSV file has the same run columns (``input`` and ``reference_output`` as JSON text) and,
per evaluator ``NAME``, the columns ``annotation_NAME_score``, ``annotation_NAME_label``,
``annotation_NAME_error``, ``annotation_NAME_annotator_kind`` and others.

Pairing key. ``example_id`` is the dataset example's global ID (``DatasetExample:<row id>``,
base64). It is assigned when the example is added to the dataset and kept across dataset versions
and across every experiment on that dataset, so two experiments on the same dataset share it. The
example ID's content hash adds the example's ``input`` and ``reference_output`` (from the dataset
version the experiment ran on): if an example was edited between the two experiments' versions,
the runs get different identities and osel refuses to compare them.

Each evaluator with numeric scores becomes one metric. Labels are mapped to 0/1 only when asked
(``pass_labels``). Repetitions (``repetition_number`` > 1) are refused unless one repetition is
chosen or the repetitions of each example are averaged.
"""

from __future__ import annotations

import csv
import io
import json
import re
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from osel.errors import InvalidInputError
from osel.importers._scores import (
    ImportedScore,
    Obs,
    Row,
    build,
    content_hash,
    load_json,
    number,
    parse_pass_labels,
)
from osel.record import RunRecord

_METRIC_REF = "osel.importers.phoenix:PhoenixScore"
_ANNOTATION_COL = re.compile(r"^annotation_(.+)_annotator_kind$")


class PhoenixScore(ImportedScore):
    """A metric that returns a score (or a mapped label) from a Phoenix evaluator."""

    version = "phoenix-1"


def _read_text(path: Path, encoding: str) -> str:
    try:
        return path.read_text(encoding=encoding)
    except FileNotFoundError:
        raise InvalidInputError(f"file not found: {path}") from None
    except (OSError, UnicodeDecodeError) as exc:
        raise InvalidInputError(f"cannot read {path}: {exc}") from exc


def _json_or_text(value: str) -> Any:
    try:
        return load_json(value, "CSV cell")
    except json.JSONDecodeError:
        return value


def _text(value: Any) -> str | None:
    return value if isinstance(value, str) and value else None


def _rep(value: Any, where: str) -> int:
    if isinstance(value, str):
        try:
            value = int(value.strip())
        except ValueError:
            pass
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise InvalidInputError(f"{where} has repetition_number {value!r}; expected 1, 2, ...")
    return value


def _example_id(value: Any, where: str) -> str:
    if isinstance(value, str) and value:
        return value
    raise InvalidInputError(f"{where} has example_id {value!r}; expected a non-empty string")


def _rows_from_json(data: Any, path: Path) -> list[Row]:
    if not isinstance(data, list):
        raise InvalidInputError(
            f"{path}: expected a JSON list of experiment runs (Phoenix's experiment JSON "
            "download, GET /v1/experiments/<id>/json)"
        )
    rows: list[Row] = []
    for pos, rec in enumerate(data):
        where = f"run {pos}"
        if not isinstance(rec, dict) or "example_id" not in rec or "annotations" not in rec:
            raise InvalidInputError(
                f"{path}: {where} is not a Phoenix experiment run (needs 'example_id' and "
                "'annotations')"
            )
        ex = _example_id(rec["example_id"], where)
        rep = _rep(rec.get("repetition_number", 1), where)
        where = f"example {ex} repetition {rep}"
        row = Row(
            item_id=ex,
            content=content_hash(rec.get("input"), rec.get("reference_output")),
            where=where,
            repetition=rep,
            task_error=_text(rec.get("error")),
        )
        annotations = rec["annotations"]
        if not isinstance(annotations, list):
            raise InvalidInputError(f"{path}: 'annotations' of {where} is not a list")
        for a in annotations:
            name = a.get("name") if isinstance(a, dict) else None
            if not isinstance(name, str) or not name:
                raise InvalidInputError(f"{path}: an annotation of {where} has no name")
            if name in row.obs:
                raise InvalidInputError(
                    f"{path}: evaluator {name!r} appears twice on {where}; was the experiment "
                    "evaluated twice with the same evaluator?"
                )
            row.obs[name] = Obs(
                score=number(a.get("score"), f"score of evaluator {name!r}", where),
                label=_text(a.get("label")),
                error=_text(a.get("error")),
            )
        rows.append(row)
    return rows


def _rows_from_csv(text: str, path: Path) -> list[Row]:
    csv.field_size_limit(2**31 - 1)
    reader = csv.DictReader(io.StringIO(text, newline=""))
    fields = reader.fieldnames or []
    if "example_id" not in fields:
        raise InvalidInputError(
            f"{path}: not a Phoenix experiment CSV (no 'example_id' column); use the experiment "
            "page's Download CSV (GET /v1/experiments/<id>/csv)"
        )
    evaluators = [m.group(1) for f in fields if (m := _ANNOTATION_COL.match(f))]
    rows: list[Row] = []
    for pos, rec in enumerate(reader, start=2):
        where = f"line {pos}"
        ex = _example_id(rec.get("example_id"), where)
        rep = _rep(rec.get("repetition_number") or "1", where)
        where = f"example {ex} repetition {rep}"
        row = Row(
            item_id=ex,
            content=content_hash(
                _json_or_text(rec.get("input") or "null"),
                _json_or_text(rec.get("reference_output") or "null"),
            ),
            where=where,
            repetition=rep,
            task_error=_text(rec.get("error")),
        )
        for name in evaluators:
            prefix = f"annotation_{name}_"
            if not _text(rec.get(prefix + "annotator_kind")):
                continue  # pandas leaves the columns empty for runs without this evaluator
            raw = (rec.get(prefix + "score") or "").strip()
            try:
                score = number(float(raw), f"score of evaluator {name!r}", where) if raw else None
            except ValueError:
                raise InvalidInputError(
                    f"score of evaluator {name!r} for {where} is {raw!r}, not a number"
                ) from None
            row.obs[name] = Obs(
                score=score,
                label=_text(rec.get(prefix + "label")),
                error=_text(rec.get(prefix + "error")),
            )
        rows.append(row)
    return rows


def _read(path: Path, encoding: str) -> tuple[list[Row], str]:
    text = _read_text(path, encoding)
    if path.suffix.lower() == ".csv" or not text.lstrip().startswith(("[", "{")):
        return _rows_from_csv(text, path), "csv"
    try:
        data = load_json(text, str(path))
    except json.JSONDecodeError as exc:
        raise InvalidInputError(f"{path}: not valid JSON ({exc.msg})") from None
    return _rows_from_json(data, path), "json"


def import_phoenix(
    path: str | Path,
    *,
    metrics: Iterable[str] | None = None,
    pass_labels: Mapping[str, str | Iterable[str]] | Iterable[str] | None = None,
    repetition: int | None = None,
    aggregate: str | None = None,
    name: str | None = None,
    lower_is_better: Iterable[str] = (),
    encoding: str = "utf-8",
) -> RunRecord:
    """Build a run record from a Phoenix experiment JSON or CSV download (not saved).

    ``metrics``: evaluator names to import (default: every evaluator with numeric scores, plus
    those named in ``pass_labels``).
    ``pass_labels``: ``{"evaluator": "label"}`` (or ``["evaluator=label", ...]``): import that
    evaluator as 1 when its label is one of the given labels and 0 for any other label, instead
    of its score. Labels are never mapped otherwise.
    ``repetition``: import only this ``repetition_number`` of an experiment with repetitions.
    ``aggregate``: ``"mean"`` averages each example's repetitions (with a warning).
    ``lower_is_better``: imported metrics where a lower value is better.
    """
    from osel.runner import evaluate

    if repetition is not None and aggregate is not None:
        raise InvalidInputError("give either repetition or aggregate, not both")
    src = Path(path)
    rows, fmt = _read(src, encoding)
    if not rows:
        raise InvalidInputError(f"{src}: no runs found")
    seen: set[tuple[str, int | None]] = set()
    for r in rows:
        if (r.item_id, r.repetition) in seen:
            raise InvalidInputError(
                f"{r.where} appears more than once in {src.name}; "
                "is this several experiments concatenated?"
            )
        seen.add((r.item_id, r.repetition))
    reps = sorted({r.repetition or 1 for r in rows})
    if repetition is not None:
        if isinstance(repetition, bool) or not isinstance(repetition, int):
            raise InvalidInputError(f"repetition must be an integer, got {repetition!r}")
        rows = [r for r in rows if r.repetition == repetition]
        if not rows:
            raise InvalidInputError(
                f"{src.name} has no runs with repetition_number {repetition} "
                f"(it has {', '.join(map(str, reps))})"
            )
    built = build(
        rows,
        source=src.name,
        id_field="example_id",
        metric_ref=_METRIC_REF,
        metrics=metrics,
        pass_labels=parse_pass_labels(pass_labels),
        aggregate=aggregate,
        lower_is_better=lower_is_better,
        repeat_hint=(
            "Import one repetition with --repetition N (and compare several runs per side with "
            "osel compare-repeated), or average each example's repetitions with --aggregate mean"
        ),
    )
    record = evaluate(
        built.examples, metrics=built.specs, predictions=built.predictions, name=name or src.stem
    )
    record.config["importer"] = "phoenix"
    record.config["source"] = src.name
    record.config["phoenix_format"] = fmt
    record.config["repetitions_in_file"] = len(reps)
    record.config["repetition"] = repetition
    record.config["aggregate"] = aggregate
    labels = parse_pass_labels(pass_labels)
    record.config["pass_labels"] = {k: sorted(v) for k, v in labels.items()}
    record.dataset["path"] = src.name
    n_task_errors = sum(1 for r in rows if r.task_error)
    if n_task_errors:
        record.warnings.append(
            f"{n_task_errors} runs have a task error; evaluators that did not score them are "
            "counted as per-example errors"
        )
    record.warnings.extend(built.warnings)
    return record
