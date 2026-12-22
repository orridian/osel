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
SHA-256 of its *key columns* as canonical JSON. osel picks them only for layouts MLflow is known to
write: for an ``mlflow.evaluate()`` table whose last non-metric column is MLflow's default
``outputs``, every column before it (inputs and target); for a genai trace table, ``request`` plus
the expectation columns. Any other layout needs ``key``: osel never guesses which column is the
question and which is the answer. Two rows with the same key are refused. ``id_column`` pairs rows
by a column's value instead, but the key's hash stays in each example, so a changed question or
expected answer still shows up as a changed dataset.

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
# Names that usually mean lower is better; osel never infers direction, but warns loudly.
_USUALLY_LOWER = (
    "token_count", "latency", "cost", "toxicity", "hallucination", "error", "perplexity",
    "ari_grade_level", "flesch_kincaid_grade_level",
)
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
    except (RecursionError, ValueError) as exc:  # deep nesting, integers past the digit limit
        raise InvalidInputError(f"{path}: not usable JSON ({type(exc).__name__}: {exc})") from None
    problem = _check_value(data)
    if problem:
        raise InvalidInputError(f"{path}: {problem}")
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


_MAX_DEPTH = 64


def _check_value(value: Any) -> str | None:
    """Why a parsed JSON value can't be used (too deep, or a string that isn't valid UTF-8)."""
    stack: list[tuple[Any, int]] = [(value, 0)]
    while stack:
        v, depth = stack.pop()
        if depth > _MAX_DEPTH:
            return f"values are nested more than {_MAX_DEPTH} levels deep"
        if isinstance(v, str):
            try:
                v.encode("utf-8")
            except UnicodeEncodeError:
                return f"text {v[:40]!r} contains a lone surrogate (not valid Unicode)"
        elif isinstance(v, dict):
            stack.extend((k, depth + 1) for k in v)
            stack.extend((x, depth + 1) for x in v.values())
        elif isinstance(v, list):
            stack.extend((x, depth + 1) for x in v)
    return None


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


def _expectation_columns(columns: list[str], rows: list[list[Any]]) -> frozenset[str] | None:
    """``<name>/value`` columns that hold a genai expectation (expected answer), not a score.

    ``mlflow.genai.evaluate``'s ``result_df`` puts feedback (scores) and expectations in
    ``<name>/value`` columns alike; the ``assessments`` column says which is which. Returns None
    when ``/value`` columns exist but some row's ``assessments`` is not a list (null, or a
    string), so scores and expectations cannot be told apart.
    """
    if not any(c.endswith("/value") for c in columns):
        return frozenset()
    if "assessments" not in columns:
        return None
    pos = columns.index("assessments")
    feedback: set[str] = set()
    expected: set[str] = set()
    for row in rows:
        items = row[pos]
        if not isinstance(items, list):
            return None
        for a in items:
            if isinstance(a, dict) and isinstance(a.get("assessment_name"), str):
                if a.get("feedback") is not None:
                    feedback.add(a["assessment_name"])
                elif a.get("expectation") is not None:
                    expected.add(a["assessment_name"])
    value_cols = {c for c in columns if c.endswith("/value")}
    known = {f"{n}/value" for n in feedback | expected}
    if value_cols - known:
        return None
    both = sorted(expected & feedback)
    if both:
        raise InvalidInputError(
            "assessment name(s) " + ", ".join(both) + " are both a scorer's feedback and an "
            "expectation, so the expectation would be dropped from the row key; rename the scorer"
        )
    return frozenset(f"{n}/value" for n in expected - feedback if f"{n}/value" in columns)


def _default_key(columns: list[str], prefix: str, expectations: frozenset[str]) -> list[str] | None:
    """The key columns for a layout MLflow is known to write, else None (the caller asks for --key).

    - A genai trace table (``trace_id``, ``request``, ``assessments``): ``request`` plus the
      expectation columns.
    - An ``mlflow.evaluate()`` table whose answers are in MLflow's default ``outputs`` column, as
      the last non-metric column: every column before it (features and target).

    Anything else (a ``predictions=`` column with another name, extra model outputs after
    ``outputs``, no answers column) can't be read safely from position or names.
    """
    data_cols = [c for c in columns if not _is_metric_column(c, prefix, expectations)]
    if {"trace_id", "request", "assessments"} <= set(data_cols):
        return ["request", *sorted(expectations)]
    if data_cols.count("outputs") == 1 and data_cols[-1] == "outputs" and len(data_cols) > 1:
        return data_cols[:-1]
    return None


def _number_text(value: float) -> str:
    text = repr(float(value))
    return text[:-2] if text.endswith(".0") else text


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


def _run_info(table: Path) -> tuple[str | None, str | None, str | None]:
    """(run_id, run_name, warning) when the table sits in an MLflow run's artifacts dir.

    ``meta.yaml`` (file store only) supplies just the run name, so an unreadable one is ignored
    with a warning rather than refused.
    """
    if table.parent.name != "artifacts":
        return None, None, None
    run_dir = table.parent.parent
    meta = run_dir / "meta.yaml"
    run_id: str | None = run_dir.name
    run_name: str | None = None
    warning: str | None = None
    if meta.is_file():
        try:
            import yaml

            info = yaml.safe_load(meta.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, ValueError, RecursionError, yaml.YAMLError) as exc:
            info = None
            warning = f"ignored unreadable {meta.name} ({type(exc).__name__}); run name not read"
        if isinstance(info, dict):
            if isinstance(info.get("run_id"), str) and _check_value(info["run_id"]) is None:
                run_id = info["run_id"]
            name_ = info.get("run_name")
            if isinstance(name_, str) and name_ and _check_value(name_) is None:
                run_name = name_
            elif name_ is not None:
                warning = f"ignored unusable run_name in {meta.name}"
        elif info is not None:
            warning = f"ignored {meta.name}: not a mapping"
    return run_id, run_name, warning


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
    ``key``: columns that identify a row (the inputs and expected answer); required unless the
    layout is one MLflow is known to write (see the module docstring).
    ``id_column``: pair rows by this column's value instead of the key hash (the key is still
    hashed into each example, so content changes are detected).
    ``lower_is_better``: imported metrics where lower is better. Every other metric is assumed
    higher-is-better, and the run carries a warning naming them.
    ``pass_at``: metric -> threshold; the metric is imported as 0/1 (1 if the score is at least
    the threshold) under the name ``<metric>>=<threshold>``, e.g. a 1-5 judge score as "scored 4
    or more". 0/1 metrics get osel's exact McNemar test, which ``osel check --p-adjust holm`` needs.
    """
    from osel.runner import evaluate

    src = find_table(Path(path))
    columns, rows = _read(src, encoding)
    prefix = src.name[: -len(TABLE_NAME)] if src.name.endswith(TABLE_NAME) else ""
    found_expectations = _expectation_columns(columns, rows)
    if found_expectations is None:
        raise InvalidInputError(
            f"{src.name} has <name>/value columns but its 'assessments' column is missing, null or "
            "a string in some rows, so osel can't tell scorer feedback (a score) from an "
            "expectation (an expected answer). Log mlflow.genai.evaluate's result_df with "
            "mlflow.log_table so 'assessments' stays a list"
        )
    expectations = found_expectations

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
        if m in lower:
            raise InvalidInputError(
                f"--pass-at needs a metric where higher is better; {m!r} is lower-is-better"
            )
        if isinstance(t, bool) or not isinstance(t, (int, float)) or not math.isfinite(t):
            raise InvalidInputError(f"--pass-at threshold for {m!r} must be a finite number")
    out_name = {m: (f"{m}>={_number_text(thresholds[m])}" if m in thresholds else m) for m in wanted}

    explicit = list(dict.fromkeys(_names(key)))
    found = explicit or _default_key(columns, prefix, expectations)
    if not found:
        listing = "\n  ".join(columns)
        raise InvalidInputError(
            f"{src.name}: osel can't tell which columns identify a row (the question and expected "
            "answer) and which hold the model's answer, so it won't guess. Name the identifying "
            f"columns with --key COLUMN (repeatable); columns:\n  {listing}"
        )
    key_cols: list[str] = found
    bad = [c for c in key_cols if c not in columns]
    if bad:
        raise InvalidInputError(
            f"key column(s) {', '.join(bad)} not in this table; columns: {', '.join(columns)}"
        )
    if id_column is not None and id_column not in columns:
        raise InvalidInputError(
            f"ID column {id_column!r} not in this table; columns: {', '.join(columns)}"
        )
    data_cols = [c for c in columns if not _is_metric_column(c, prefix, expectations)]
    left_out = [c for c in data_cols if c not in key_cols]
    answer_cols = {"outputs", "response", "predictions"}
    key_warnings: list[str] = []
    if explicit:
        if left_out:
            key_warnings.append(
                "--key leaves out data column(s) " + ", ".join(left_out) + ": changes in them "
                "between runs will NOT be detected (only the model's answer column should be "
                "left out)"
            )
        if id_column is not None and key_cols == [id_column]:
            key_warnings.append(
                f"the ID column {id_column!r} is the only key column, so changes to the questions "
                "or expected answers behind an ID can't be detected; add them with --key"
            )
        answers = [c for c in key_cols if c in answer_cols]
        if answers:
            key_warnings.append(
                "key column(s) " + ", ".join(answers) + " usually hold the model's answer; rows "
                "would be paired by what the model said, and changed answers look like a changed "
                "dataset"
            )
    clash = [c for c in key_cols if c in score_cols.values()]
    if clash:
        raise InvalidInputError(f"key column {clash[0]!r} is a metric column")

    pos_of = {c: i for i, c in enumerate(columns)}
    examples: list[dict[str, Any]] = []
    predictions: dict[str, Any] = {}
    seen: dict[str, int] = {}
    output_col = next((c for c in ("outputs", "response") if c in pos_of), None)
    for n, row in enumerate(rows):
        if id_column is not None:
            raw_id = row[pos_of[id_column]]
            if raw_id is None or isinstance(raw_id, (dict, list, bool)):
                raise InvalidInputError(
                    f"row {n} has {id_column} {raw_id!r}; expected a string or a number"
                )
            ex_id = str(raw_id)
        values = {c: row[pos_of[c]] for c in key_cols}
        h = key_hash(values)
        if id_column is None:
            ex_id = h[:16]
        # The content hash is part of the example, so a changed question or expected answer
        # changes the dataset identity even when rows are paired by an ID column.
        ex_input: dict[str, Any] = {"key_columns": key_cols, "key_sha256": h}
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
                "higher_is_better": m not in lower,
            },
        }
        for m in wanted
    ]
    run_id, run_name, meta_warning = _run_info(src)
    default_name = run_name or run_id or src.stem
    record = evaluate(examples, metrics=specs, predictions=predictions, name=name or default_name)
    record.config["importer"] = "mlflow"
    record.config["source"] = src.name
    record.config["mlflow_run_id"] = run_id
    record.config["key"] = {"columns": key_cols, "id_column": id_column, "left_out": left_out}
    if meta_warning:
        record.warnings.append(meta_warning)
    record.warnings.extend(key_warnings)
    assumed = [out_name[m] for m in wanted if m not in lower and m not in thresholds]
    if assumed:
        record.warnings.append(
            "direction assumed higher-is-better (MLflow's table does not say) for: "
            + ", ".join(assumed) + "; mark others with --lower-is-better METRIC"
        )
    suspicious = [
        out_name[m] for m in wanted
        if m not in lower and any(w in m.lower() for w in _USUALLY_LOWER)
    ]
    if suspicious:
        record.warnings.append(
            "CHECK DIRECTION: " + ", ".join(suspicious) + " usually means lower is better, but "
            "was imported as higher-is-better; if so, re-import with --lower-is-better"
        )
    if thresholds:
        record.config["pass_at"] = thresholds
    record.dataset["path"] = src.name
    return record
