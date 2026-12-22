"""Import an MLflow evaluation results table (``eval_results_table.json``) as an osel run.

``mlflow.evaluate()`` (``mlflow/models/evaluation/default_evaluator.py``, ``log_eval_table``)
logs one row per evaluated example with ``mlflow.log_table``, which writes
``DataFrame.to_json(orient="split", index=False)``: ``{"columns": [...], "data": [[...], ...]}``.
Locally (MLflow 3's default ``sqlite:///mlflow.db`` backend or the older file store) the file is
``mlruns/<experiment_id>/<run_id>/artifacts/eval_results_table.json`` (``<metric_prefix>`` is
prepended to the file name when ``evaluator_config={"metric_prefix": ...}`` is set). Columns are,
in order: the dataset's feature columns, the target column (if any), the predictions column
(``outputs`` by default, or the ``predictions=`` name), any extra model outputs used by metrics,
then one column per per-row metric: ``<name>/score`` or ``<name>/<version>/score`` (with
``<name>[/<version>]/justification`` for LLM judges), and ``token_count`` / ``latency``
without a suffix. The same shape is produced by logging ``mlflow.genai.evaluate()``'s
``result_df`` with ``mlflow.log_table`` (judge values in ``<scorer>/value`` columns).

Pairing key. The table has no row ID. Each row's example ID is the first 16 hex digits of the
SHA-256 of its *key columns* as canonical JSON. By default these are the columns before the model's
answers (``outputs``/``predictions``/``response``, or else the last non-metric column): the inputs
and the expected answer. For a trace table (``mlflow.genai.evaluate``'s ``result_df``) they are
``request`` and the expectation columns, since trace IDs change on every run. What the model said is
never part of the key, and row order does not matter. Two rows with the same key are refused (a run
that logged the table twice, or a dataset with duplicate questions), because they could not be
paired unambiguously. ``id_column`` uses a column's value as the ID instead, and ``key`` names the
key columns explicitly.

osel does not re-score anything: the per-row scores are MLflow's. ``true``/``false``,
``yes``/``no`` and ``pass``/``fail`` judge outputs become 1/0.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from osel.errors import InvalidInputError, MetricError
from osel.record import RunRecord
from osel.schema import Example

_METRIC_REF = "osel.importers.mlflow:MlflowScore"
TABLE_NAME = "eval_results_table.json"
_SCORE_SUFFIXES = ("/score", "/value")
_UNSUFFIXED = ("token_count", "latency")
# Builtin per-row metrics where a lower value is better (MLflow's greater_is_better=False).
_LOWER_IS_BETTER = ("latency", "toxicity", "flesch_kincaid_grade_level", "ari_grade_level")
# Model outputs, never part of the key.
_OUTPUT_COLUMNS = frozenset({"outputs", "predictions", "response"})
# Columns of a trace table (mlflow.search_traces / genai result_df) that change on every run.
_TRACE_COLUMNS = frozenset({
    "trace_id", "trace", "client_request_id", "state", "request_time", "execution_duration",
    "trace_metadata", "tags", "spans", "assessments", "response", "outputs", "trace_location",
    "request_preview", "response_preview", "run_id", "request_id", "timestamp_ms",
    "execution_time_ms", "status", "request_metadata",
})
_TRUE = frozenset({"yes", "true", "pass", "passed", "correct", "y"})
_FALSE = frozenset({"no", "false", "fail", "failed", "incorrect", "n"})


class MlflowScore:
    """A metric that returns a per-row score computed by MLflow.

    The prediction for each example is a mapping that contains the score under the metric's name;
    a missing score (``null`` in the table, e.g. a judge call that failed) is a per-example error.
    """

    version = "mlflow-1"

    def __init__(self, name: str, higher_is_better: bool = True) -> None:
        self.name = name
        self.higher_is_better = bool(higher_is_better)

    def score(self, prediction: Any, example: Example) -> float:
        try:
            value = prediction["scores"][self.name]
        except (KeyError, TypeError) as exc:
            raise MetricError(f"no MLflow score for {self.name!r}: {exc}") from exc
        if value is None:
            raise MetricError(f"MLflow recorded no score for {self.name!r} (null)")
        return float(value)


def key_hash(values: dict[str, Any]) -> str:
    """SHA-256 of a row's key columns as canonical JSON (sorted keys, no whitespace)."""
    text = json.dumps(values, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _names(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    return [v for v in value if isinstance(v, str)]


def find_table(path: Path) -> Path:
    """The results table for ``path``: the file itself, or the one in a run or artifacts dir."""
    if path.is_file():
        return path
    if not path.exists():
        raise InvalidInputError(f"file not found: {path}")
    found = sorted(
        {p for d in (path, path / "artifacts") if d.is_dir() for p in d.glob(f"*{TABLE_NAME}")}
    )
    if len(found) == 1:
        return found[0]
    if not found:
        raise InvalidInputError(
            f"no {TABLE_NAME} in {path} or {path / 'artifacts'}; MLflow writes it only when "
            "mlflow.evaluate() computed at least one per-row metric. Pass the file's path"
        )
    listing = "\n  ".join(str(p) for p in found)
    raise InvalidInputError(f"{path} has several results tables; pass one of:\n  {listing}")


def _read(path: Path, encoding: str) -> tuple[list[str], list[list[Any]]]:
    try:
        text = path.read_text(encoding=encoding)
    except FileNotFoundError:
        raise InvalidInputError(f"file not found: {path}") from None
    except (OSError, UnicodeDecodeError) as exc:
        raise InvalidInputError(f"cannot read {path}: {exc}") from exc
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise InvalidInputError(f"{path}: not valid JSON ({exc.msg})") from None
    if not isinstance(data, dict) or not isinstance(data.get("columns"), list) or not isinstance(
        data.get("data"), list
    ):
        raise InvalidInputError(
            f"{path}: not an MLflow table (expected {{\"columns\": [...], \"data\": [...]}} as "
            "written by mlflow.log_table / mlflow.evaluate)"
        )
    columns = data["columns"]
    if not all(isinstance(c, str) for c in columns):
        raise InvalidInputError(f"{path}: column names must be strings")
    if len(set(columns)) != len(columns):
        dup = next(c for c in columns if columns.count(c) > 1)
        raise InvalidInputError(f"{path}: column {dup!r} appears more than once")
    rows = data["data"]
    for pos, row in enumerate(rows):
        if not isinstance(row, list) or len(row) != len(columns):
            raise InvalidInputError(
                f"{path}: row {pos} is not a list of {len(columns)} values (one per column)"
            )
    if not rows:
        raise InvalidInputError(f"{path}: the table has no rows")
    return columns, rows


def _metric_name(column: str, prefix: str, expectations: frozenset[str]) -> str | None:
    if column in expectations:
        return None
    for suffix in _SCORE_SUFFIXES:
        if column.endswith(suffix) and len(column) > len(suffix):
            return column[: -len(suffix)]
    if column in _UNSUFFIXED or (prefix and column in {prefix + u for u in _UNSUFFIXED}):
        return column
    return None


def _is_metric_column(column: str, prefix: str, expectations: frozenset[str]) -> bool:
    return _metric_name(column, prefix, expectations) is not None or column.endswith(
        ("/justification", "/rationale", "/error_message", "/error_code")
    )


def _expectation_columns(columns: list[str], rows: list[list[Any]]) -> frozenset[str]:
    """``<name>/value`` columns that hold a genai expectation (expected answer), not a score.

    ``mlflow.genai.evaluate``'s ``result_df`` puts feedback (scores) and expectations in
    ``<name>/value`` columns alike; the ``assessments`` column says which is which.
    """
    if "assessments" not in columns:
        return frozenset()
    pos = columns.index("assessments")
    feedback: set[str] = set()
    expected: set[str] = set()
    for row in rows:
        items = row[pos]
        if not isinstance(items, list):
            continue
        for a in items:
            if isinstance(a, dict) and isinstance(a.get("assessment_name"), str):
                if a.get("feedback") is not None:
                    feedback.add(a["assessment_name"])
                elif a.get("expectation") is not None:
                    expected.add(a["assessment_name"])
    return frozenset(f"{n}/value" for n in expected - feedback if f"{n}/value" in columns)


def _default_key(columns: list[str], prefix: str, expectations: frozenset[str]) -> list[str]:
    data_cols = [c for c in columns if not _is_metric_column(c, prefix, expectations)]
    if "trace_id" in data_cols and "request" in data_cols:
        # A trace table (mlflow.genai.evaluate's result_df, or mlflow.search_traces): the
        # request and the expectations identify the example; trace IDs change on every run.
        return [c for c in data_cols if c not in _TRACE_COLUMNS]
    # mlflow.evaluate writes features, then the target, then the predictions column (``outputs``,
    # or the ``predictions=`` name), then any extra model outputs a metric used.
    first_output = next((i for i, c in enumerate(data_cols) if c in _OUTPUT_COLUMNS), None)
    if first_output is not None:
        return data_cols[:first_output]
    return data_cols[:-1] if len(data_cols) > 1 else data_cols


def _builtin_lower(metric: str, prefix: str) -> bool:
    return metric.removeprefix(prefix).split("/")[0] in _LOWER_IS_BETTER


def _score(value: Any, metric: str, where: str) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return float(value)
    if isinstance(value, (int, float)):
        try:
            number = float(value)
        except OverflowError:
            number = math.inf
        if math.isfinite(number):
            return number
        raise InvalidInputError(f"metric {metric!r} for {where} is {value!r}, not a finite number")
    if isinstance(value, str):
        text = value.strip().lower()
        if text in _TRUE:
            return 1.0
        if text in _FALSE:
            return 0.0
        try:
            number = float(text)
        except ValueError:
            number = math.nan
        if math.isfinite(number):
            return number
    raise InvalidInputError(
        f"metric {metric!r} for {where} is {value!r}; expected a number, true/false, yes/no or "
        "pass/fail"
    )


def _run_info(table: Path) -> tuple[str | None, str | None]:
    """(run_id, run_name) when the table sits in an MLflow file store run's artifacts dir."""
    if table.parent.name != "artifacts":
        return None, None
    run_dir = table.parent.parent
    meta = run_dir / "meta.yaml"
    run_id: str | None = run_dir.name
    run_name: str | None = None
    if meta.is_file():
        try:
            import yaml

            info = yaml.safe_load(meta.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, ValueError, yaml.YAMLError):
            info = None
        if isinstance(info, dict):
            if isinstance(info.get("run_id"), str):
                run_id = info["run_id"]
            if isinstance(info.get("run_name"), str) and info["run_name"]:
                run_name = info["run_name"]
    return run_id, run_name


def import_mlflow(
    path: str | Path,
    *,
    metrics: Iterable[str] | None = None,
    key: Iterable[str] | None = None,
    id_column: str | None = None,
    name: str | None = None,
    lower_is_better: Iterable[str] = (),
    pass_at: Mapping[str, float] | None = None,
    encoding: str = "utf-8",
) -> RunRecord:
    """Build a run record from an MLflow ``eval_results_table.json`` (not saved).

    ``path``: the table file, an MLflow run directory (``mlruns/<exp>/<run>``) or its
    ``artifacts`` directory.
    ``metrics``: metric names to import, as the column name without ``/score`` or ``/value``
    (e.g. ``answer_correctness/v1``), or ``latency`` / ``token_count``. Default: every
    ``/score`` and ``/value`` column.
    ``key``: columns that identify a row (default: every input and expected-answer column).
    ``id_column``: use this column's value as the example ID instead of a hash of the key.
    ``lower_is_better``: imported metrics where lower is better (in addition to MLflow's builtin
    ``latency``, ``toxicity``, ``flesch_kincaid_grade_level`` and ``ari_grade_level``).
    ``pass_at``: metric -> threshold; the metric is imported as 0/1 (1 if the score is at least
    the threshold) under the name ``<metric>>=<threshold>``, e.g. a 1-5 judge score as "scored 4
    or more". 0/1 metrics get osel's exact McNemar test, which ``osel check --p-adjust holm`` needs.
    """
    from osel.runner import evaluate

    src = find_table(Path(path))
    columns, rows = _read(src, encoding)
    prefix = src.name[: -len(TABLE_NAME)] if src.name.endswith(TABLE_NAME) else ""
    expectations = _expectation_columns(columns, rows)

    score_cols: dict[str, str] = {}
    for c in columns:
        m = _metric_name(c, prefix, expectations)
        if m is not None:
            if m in score_cols:
                raise InvalidInputError(
                    f"{src.name}: metric {m!r} has both a /score and a /value column"
                )
            score_cols[m] = c
    available = list(score_cols)
    wanted = list(dict.fromkeys(_names(metrics)))
    if not wanted:
        wanted = [m for m in available if m.removeprefix(prefix) not in _UNSUFFIXED]
        if not wanted:
            hint = (
                f"; to compare {' or '.join(available)}, pass --metric" if available else ""
            )
            raise InvalidInputError(
                f"{src.name} has no per-row score columns (<metric>/score); "
                f"columns: {', '.join(columns)}{hint}"
            )
    missing = [m for m in wanted if m not in score_cols]
    if missing:
        raise InvalidInputError(
            f"metric(s) {', '.join(missing)} not in this table; available: {', '.join(available)}"
        )
    lower = _names(lower_is_better)
    stray = [m for m in lower if m not in wanted]
    if stray:
        raise InvalidInputError(
            f"--lower-is-better names metric(s) not being imported: {', '.join(stray)}"
        )

    thresholds = dict(pass_at or {})
    for m, t in thresholds.items():
        if m not in wanted:
            raise InvalidInputError(f"--pass-at names metric {m!r}, which is not being imported")
        if m in lower or _builtin_lower(m, prefix):
            raise InvalidInputError(
                f"--pass-at needs a metric where higher is better; {m!r} is lower-is-better"
            )
        if isinstance(t, bool) or not isinstance(t, (int, float)) or not math.isfinite(t):
            raise InvalidInputError(f"--pass-at threshold for {m!r} must be a finite number")
    out_name = {m: (f"{m}>={thresholds[m]:g}" if m in thresholds else m) for m in wanted}

    if id_column is not None and _names(key):
        raise InvalidInputError("give either an ID column or key columns, not both")
    if id_column is not None:
        if id_column not in columns:
            raise InvalidInputError(
                f"ID column {id_column!r} not in this table; columns: {', '.join(columns)}"
            )
        key_cols = [id_column]
    else:
        key_cols = list(dict.fromkeys(_names(key))) or _default_key(columns, prefix, expectations)
        bad = [c for c in key_cols if c not in columns]
        if bad:
            raise InvalidInputError(
                f"key column(s) {', '.join(bad)} not in this table; columns: {', '.join(columns)}"
            )
        if not key_cols:
            raise InvalidInputError(
                f"{src.name}: no input columns to identify rows by; name them with --key"
            )
    clash = [c for c in key_cols if c in score_cols.values()]
    if clash:
        raise InvalidInputError(f"key column {clash[0]!r} is a metric column")

    pos_of = {c: i for i, c in enumerate(columns)}
    examples: list[dict[str, Any]] = []
    predictions: dict[str, Any] = {}
    seen: dict[str, int] = {}
    output_col = next((c for c in ("outputs", "predictions", "response") if c in pos_of), None)
    for n, row in enumerate(rows):
        if id_column is not None:
            raw_id = row[pos_of[id_column]]
            if raw_id is None or isinstance(raw_id, (dict, list, bool)):
                raise InvalidInputError(
                    f"row {n} has {id_column} {raw_id!r}; expected a string or a number"
                )
            ex_id = str(raw_id)
            ex_input: dict[str, Any] = {"id_column": id_column}
        else:
            values = {c: row[pos_of[c]] for c in key_cols}
            h = key_hash(values)
            ex_id = h[:16]
            ex_input = {"key_columns": key_cols, "key_sha256": h}
        if ex_id in seen:
            what = f"{id_column} {ex_id!r}" if id_column else f"the same {', '.join(key_cols)}"
            raise InvalidInputError(
                f"rows {seen[ex_id]} and {n} of {src.name} have {what}, so they cannot be paired "
                "with another run. Was the table logged twice in one run (mlflow.log_table "
                "appends), or does the dataset repeat an input? Add an ID column to the "
                "evaluation data and pass --id-column, or name more --key columns"
            )
        seen[ex_id] = n
        where = f"row {n}"
        scores: dict[str, float | None] = {}
        for m in wanted:
            value = _score(row[pos_of[score_cols[m]]], m, where)
            if value is not None and m in thresholds:
                value = 1.0 if value >= thresholds[m] else 0.0
            scores[out_name[m]] = value
        examples.append({"id": ex_id, "input": ex_input})
        predictions[ex_id] = {
            "scores": scores,
            "response": row[pos_of[output_col]] if output_col else None,
        }

    specs: list[str | dict[str, Any]] = [
        {
            "use": _METRIC_REF,
            "params": {
                "name": out_name[m],
                "higher_is_better": m not in lower and not _builtin_lower(m, prefix),
            },
        }
        for m in wanted
    ]
    run_id, run_name = _run_info(src)
    default_name = run_name or run_id or src.stem
    record = evaluate(examples, metrics=specs, predictions=predictions, name=name or default_name)
    record.config["importer"] = "mlflow"
    record.config["source"] = src.name
    record.config["mlflow_run_id"] = run_id
    record.config["key"] = {"id_column": id_column} if id_column else {"columns": key_cols}
    if thresholds:
        record.config["pass_at"] = thresholds
    record.dataset["path"] = src.name
    return record
