"""Import Langfuse experiment (dataset run) items with their scores as an osel run.

The file holds Langfuse ``ExperimentItem`` objects, as returned by the public API
``GET /api/public/experiment-items?fields=core,dataset,io,scores`` (``fern/apis/server/definition/
experiments.yml`` in langfuse/langfuse; ``client.api.experiments.list_items`` in the Python SDK).
osel reads the file; it never calls Langfuse. Accepted layouts: a JSON list of items, one API
response page (``{"data": [...], "meta": ...}``) or a list of pages, or JSON Lines with one item
(or one page) per line. Keys may be camelCase (the API) or snake_case (the SDK's pydantic
models). The fields osel reads::

    {"experimentItemId", "experimentId", "experimentName", "traceId", "level",
     "input", "expectedOutput",                      # optional, from fields=io
     "scores": [{"name", "dataType", "value", "stringValue"}, ...]}

``datasetItemId`` (as in the older dataset-run-item API) is accepted for ``experimentItemId``,
``datasetRunId``/``datasetRunName`` for ``experimentId``/``experimentName``.

Pairing key. For an experiment on a Langfuse dataset, ``experimentItemId`` is the dataset item's
ID (``dataset_item_id``), assigned when the item is created and kept by every run on that
dataset. For an experiment on local data the Python SDK sets it to the first 16 hex digits of a
SHA-256 of the item's input, which is also stable across runs. If the file includes ``input`` and
``expectedOutput``, a hash of them is part of the identity, so an edited item makes osel refuse
the comparison.

Scores. ``NUMERIC`` scores are imported as they are and ``BOOLEAN`` scores as 1/0.
``CATEGORICAL`` scores are imported only when their labels are mapped to pass/fail
(``pass_labels``); their numeric ``value`` comes from a score config and is not used. ``TEXT``
and ``CORRECTION`` scores are ignored. An item that appears more than once in one experiment
(re-running with the same run name adds to the same experiment) is refused unless averaged.
"""

from __future__ import annotations

import json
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

_METRIC_REF = "osel.importers.langfuse:LangfuseScore"
_IGNORED_TYPES = ("TEXT", "CORRECTION")


class LangfuseScore(ImportedScore):
    """A metric that returns a Langfuse score (or a mapped categorical label)."""

    version = "langfuse-1"


def _get(obj: Mapping[str, Any], *keys: str) -> Any:
    for k in keys:
        if k in obj and obj[k] is not None:
            return obj[k]
    return None


def _items(obj: Any, out: list[dict[str, Any]]) -> None:
    if isinstance(obj, list):
        for o in obj:
            _items(o, out)
    elif isinstance(obj, dict) and isinstance(obj.get("data"), list):
        _items(obj["data"], out)
    elif isinstance(obj, dict):
        out.append(obj)
    else:
        raise InvalidInputError(f"expected Langfuse experiment items (objects), got {obj!r:.60}")


def _read(path: Path, encoding: str) -> list[dict[str, Any]]:
    try:
        text = path.read_text(encoding=encoding)
    except FileNotFoundError:
        raise InvalidInputError(f"file not found: {path}") from None
    except (OSError, UnicodeDecodeError) as exc:
        raise InvalidInputError(f"cannot read {path}: {exc}") from exc
    items: list[dict[str, Any]] = []
    try:
        data = load_json(text, str(path))
    except json.JSONDecodeError as exc:
        if exc.msg != "Extra data":
            raise InvalidInputError(f"{path}: not valid JSON ({exc.msg})") from None
        # split on \n only: str.splitlines() also splits on U+2028/U+2029/U+0085, legal in JSON
        for lineno, line in enumerate(text.split("\n"), start=1):
            if not line.strip():
                continue
            try:
                _items(load_json(line, f"{path}: line {lineno}"), items)
            except json.JSONDecodeError as err:
                raise InvalidInputError(
                    f"{path}: line {lineno} is not valid JSON ({err.msg})"
                ) from None
        return items
    _items(data, items)
    return items


class _Experiment:
    def __init__(self, key: str, name: str | None) -> None:
        self.key = key
        self.name = name
        self.items: list[dict[str, Any]] = []

    def describe(self) -> str:
        return f"{self.name or '?'!r} (id {self.key}, {len(self.items)} items)"


def _experiments(items: list[dict[str, Any]], path: Path) -> list[_Experiment]:
    found: dict[str, _Experiment] = {}
    for pos, it in enumerate(items):
        item_id = _get(it, "experimentItemId", "experiment_item_id", "datasetItemId",
                       "dataset_item_id")
        if not isinstance(item_id, str) or not item_id:
            raise InvalidInputError(
                f"{path}: item {pos} has no experimentItemId (or datasetItemId); is this a "
                "Langfuse experiment-items export?"
            )
        exp_id = _get(it, "experimentId", "experiment_id", "datasetRunId", "dataset_run_id")
        exp_name = _get(it, "experimentName", "experiment_name", "datasetRunName",
                        "dataset_run_name")
        key = str(exp_id) if exp_id is not None else str(exp_name or "")
        exp = found.get(key)
        if exp is None:
            exp = found[key] = _Experiment(key, exp_name if isinstance(exp_name, str) else None)
        exp.items.append(it)
    return list(found.values())


def _choose(exps: list[_Experiment], experiment: str | None, src: Path) -> _Experiment:
    listing = "\n  ".join(e.describe() for e in exps)
    picked = exps
    if experiment is not None:
        picked = [e for e in exps if experiment in (e.key, e.name)]
    if len(picked) == 1:
        return picked[0]
    if not picked:
        raise InvalidInputError(
            f"no experiment in {src.name} matches {experiment!r}; experiments:\n  {listing}"
        )
    raise InvalidInputError(
        f"{src.name} holds {len(picked)} experiments; choose one with --experiment NAME_OR_ID:"
        f"\n  {listing}"
    )


def _row(it: dict[str, Any], ignored: set[str]) -> Row:
    item_id = str(_get(it, "experimentItemId", "experiment_item_id", "datasetItemId",
                       "dataset_item_id"))
    where = f"item {item_id}"
    has_io = any(k in it for k in ("input", "expectedOutput", "expected_output"))
    content = content_hash(
        it.get("input"), _get(it, "expectedOutput", "expected_output")
    ) if has_io else content_hash(None)
    level = _get(it, "level")
    row = Row(
        item_id=item_id,
        content=content,
        where=where,
        task_error=f"trace level {level}" if level == "ERROR" else None,
    )
    scores = _get(it, "scores")
    if scores is None:
        scores = []
    if not isinstance(scores, list):
        raise InvalidInputError(f"'scores' of {where} is not a list")
    for s in scores:
        name = s.get("name") if isinstance(s, dict) else None
        if not isinstance(name, str) or not name:
            raise InvalidInputError(f"a score of {where} has no name")
        value = s.get("value")
        dtype = _get(s, "dataType", "data_type")
        if dtype is None:
            dtype = (
                "BOOLEAN" if isinstance(value, bool)
                else "CATEGORICAL" if isinstance(value, str) else "NUMERIC"
            )
        dtype = str(dtype).upper()
        if dtype in _IGNORED_TYPES:
            ignored.add(name)
            continue
        if name in row.obs:
            raise InvalidInputError(
                f"score {name!r} appears twice on {where}; Langfuse keeps every score sent, so "
                "an evaluator that ran twice (or a trace score and an observation score with "
                "the same name) is ambiguous. Keep one per item before importing"
            )
        string_value = _get(s, "stringValue", "string_value")
        what = f"score {name!r}"
        if dtype == "NUMERIC":
            obs = Obs(score=number(value, what, where))
        elif dtype == "BOOLEAN":
            if isinstance(value, str):
                value = {"true": 1.0, "false": 0.0}.get(value.strip().lower(), value)
            score = number(value, what, where)
            if score not in (None, 0.0, 1.0):
                raise InvalidInputError(f"BOOLEAN {what} for {where} is {value!r}, not 0/1")
            label = string_value if isinstance(string_value, str) else None
            obs = Obs(score=score, label=label)
        elif dtype == "CATEGORICAL":
            label = string_value if isinstance(string_value, str) else (
                value if isinstance(value, str) else None
            )
            obs = Obs(label=label or None)
        else:
            raise InvalidInputError(f"{what} for {where} has unknown dataType {dtype!r}")
        row.obs[name] = obs
    return row


def import_langfuse(
    path: str | Path,
    *,
    experiment: str | None = None,
    metrics: Iterable[str] | None = None,
    pass_labels: Mapping[str, str | Iterable[str]] | Iterable[str] | None = None,
    aggregate: str | None = None,
    name: str | None = None,
    lower_is_better: Iterable[str] = (),
    encoding: str = "utf-8",
) -> RunRecord:
    """Build a run record from one experiment in a Langfuse experiment-items export (not saved).

    ``experiment``: experiment (dataset run) name or ID; needed when the file holds several.
    ``metrics``: score names to import (default: every NUMERIC or BOOLEAN score, plus those named
    in ``pass_labels``).
    ``pass_labels``: ``{"score": "label"}`` (or ``["score=label", ...]``): import a categorical
    (or boolean) score as 1 when its label is one of the given labels and 0 otherwise.
    ``aggregate``: ``"mean"`` averages items that appear more than once (with a warning).
    ``lower_is_better``: imported metrics where a lower value is better.
    """
    from osel.runner import evaluate

    src = Path(path)
    items = _read(src, encoding)
    if not items:
        raise InvalidInputError(f"{src}: no experiment items found")
    exp = _choose(_experiments(items, src), experiment, src)
    ignored: set[str] = set()
    rows = [_row(it, ignored) for it in exp.items]
    if not any(r.obs for r in rows):
        raise InvalidInputError(
            f"{src.name}: no scores on any item; export with fields=core,dataset,io,scores"
        )
    labels = parse_pass_labels(pass_labels)
    built = build(
        rows,
        source=src.name,
        id_field="experiment_item_id",
        metric_ref=_METRIC_REF,
        metrics=metrics,
        pass_labels=labels,
        aggregate=aggregate,
        lower_is_better=lower_is_better,
        repeat_hint=(
            "In Langfuse, re-running an experiment with the same run name adds to the same "
            "experiment. Use a new run name per run, or average each item's runs with "
            "--aggregate mean"
        ),
        kind="score",
    )
    record = evaluate(
        built.examples, metrics=built.specs, predictions=built.predictions, name=name or src.stem
    )
    record.config["importer"] = "langfuse"
    record.config["source"] = src.name
    record.config["langfuse_experiment_id"] = exp.key or None
    record.config["langfuse_experiment_name"] = exp.name
    record.config["aggregate"] = aggregate
    record.config["pass_labels"] = {k: sorted(v) for k, v in labels.items()}
    record.dataset["path"] = src.name
    if ignored:
        record.warnings.append(
            f"TEXT/CORRECTION score(s) {', '.join(sorted(ignored))} have no numeric value and "
            "were ignored"
        )
    if not any(r.content != content_hash(None) for r in rows):
        record.warnings.append(
            "the file has no item input/expectedOutput (export with fields=io), so osel pairs "
            "items by ID only and cannot detect an edited dataset item"
        )
    record.warnings.extend(built.warnings)
    return record
