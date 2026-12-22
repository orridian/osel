"""Export one metric of a run as a Hugging Face ``.eval_results/*.yaml`` file.

The format is documented at https://huggingface.co/docs/hub/eval-results. It has one number per
result and no field for an interval or a sample size, so osel puts both in the documented free-text
``notes`` field and in a separate Markdown block for the model card. It never adds fields of its own.

Nothing here uses the network. The export never writes ``verifyToken``: that is a signature issued
for evaluations run on Hugging Face infrastructure, and an osel result is self-reported.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from datetime import date as _date
from datetime import datetime
from typing import Any

import yaml

from osel.errors import InvalidInputError
from osel.record import RunRecord
from osel.report import _md_cell

SCALES = ("percent", "as-is")
# The Hub rejects larger files ("File is larger than 10kB"); 10,000 is the stricter reading.
MAX_FILE_BYTES = 10_000
_REPO_ID = re.compile(r"[A-Za-z0-9][\w.-]*/[\w.-]+", re.ASCII)
_GIT_SHA = re.compile(r"[0-9a-f]{40}")


@dataclass(frozen=True)
class HFEvalExport:
    """``entries`` is the parsed content of ``yaml_text``; ``card`` is Markdown for the README."""

    entries: list[dict[str, Any]]
    yaml_text: str
    card: str


def _num(value: float) -> str:
    return f"{value:.4g}" if abs(value) < 1 else f"{value:.2f}"


def _repo_id(value: str, what: str) -> str:
    if not _REPO_ID.fullmatch(value):
        raise InvalidInputError(f"{what} must be a full Hub id like 'org/name', got {value!r}")
    return value


def _iso_date(value: str) -> str:
    try:
        if len(value) == 10:
            _date.fromisoformat(value)
        else:
            datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise InvalidInputError(
            f"date must be an ISO-8601 date or datetime, got {value!r}"
        ) from None
    return value


def _pick_metric(record: RunRecord, metric: str | None) -> str:
    names = list(record.aggregates)
    if metric is None:
        if len(names) != 1:
            raise InvalidInputError(
                f"the run has metrics {', '.join(names) or '(none)'}; choose one with --metric"
            )
        return names[0]
    if metric not in names:
        raise InvalidInputError(
            f"metric {metric!r} is not in the run; available: {', '.join(names) or '(none)'}"
        )
    return metric


def _run_date(record: RunRecord) -> str | None:
    """The evaluation date, only when osel itself called the system.

    For imported results and prediction files, ``created_at`` is when osel read the file, which can
    be long after the model was evaluated.
    """
    if "importer" in record.config or not record.config.get("system"):
        return None
    return _iso_date(record.created_at)


def export_hf_eval_results(
    record: RunRecord,
    *,
    model_id: str,
    dataset_id: str,
    task_id: str,
    scale: str,
    metric: str | None = None,
    dataset_revision: str | None = None,
    date: str | None = None,
    source_url: str | None = None,
    source_name: str | None = None,
    notes: str | None = None,
    allow_errors: bool = False,
) -> HFEvalExport:
    """Build the export (nothing is written or uploaded).

    ``model_id``, ``dataset_id`` and ``task_id`` are Hub identifiers a run does not contain.
    ``scale`` is ``"percent"`` (multiply a 0-1 score by 100) or ``"as-is"``; it has no default
    because leaderboards differ. Runs with unscored examples are refused unless ``allow_errors``,
    since osel's mean leaves those examples out.
    """
    _repo_id(model_id, "model id")
    _repo_id(dataset_id, "dataset id")
    if not task_id or task_id != task_id.strip() or not task_id.isprintable():
        raise InvalidInputError(
            f"task id must be a task 'id' from the dataset's eval.yaml, got {task_id!r}"
        )
    if scale not in SCALES:
        raise InvalidInputError(f"scale must be one of {', '.join(SCALES)}, got {scale!r}")
    if dataset_revision is not None and not _GIT_SHA.fullmatch(dataset_revision):
        raise InvalidInputError(
            f"dataset revision must be a full 40-character git SHA, got {dataset_revision!r}"
        )
    if source_url is not None and not re.fullmatch(r"https?://[^\s<>]+", source_url):
        raise InvalidInputError(f"source URL must start with http(s)://, got {source_url!r}")
    if source_name is not None and source_url is None:
        raise InvalidInputError("a source name needs a source URL")

    name = _pick_metric(record, metric)
    agg = record.aggregates[name]
    n, n_errors, mean = int(agg.get("n") or 0), int(agg.get("n_errors") or 0), agg.get("mean")
    if n == 0 or mean is None or not math.isfinite(mean):
        raise InvalidInputError(f"metric {name!r} has no scored examples, so there is no value")
    if n_errors and not allow_errors:
        raise InvalidInputError(
            f"metric {name!r}: {n_errors} of {n + n_errors} examples could not be scored and are "
            "left out of the mean, which can overstate the result. Fix the run, or pass "
            "--allow-errors to export it with that stated in the notes"
        )
    if scale == "percent":
        known = [v for v in (mean, agg.get("min"), agg.get("max")) if v is not None]
        if min(known) < 0 or max(known) > 1:
            raise InvalidInputError(
                f"metric {name!r} has scores outside 0-1, so 'percent' would be wrong; "
                "use --scale as-is"
            )
    factor = 100.0 if scale == "percent" else 1.0
    value = float(f"{mean * factor:.10g}")  # drop float noise such as 56.99999999999999

    low, high = agg.get("ci_low"), agg.get("ci_high")
    method = str(record.statistics.get("method", "method not recorded"))
    level = f"{float(record.statistics.get('confidence', 0.95)) * 100:g}% CI"
    if low is None or high is None:
        interval = f"{level} not available"
    elif low == high:
        # A bootstrap of identical scores has zero width; that is not certainty.
        interval = f"{level} not informative (every resample gave the same mean)"
    else:
        interval = f"{level} {_num(low * factor)} to {_num(high * factor)} ({method})"
        if agg.get("small_sample"):
            interval += ", unreliable at this small n"
    scored = f"n={n} scored examples"
    if n_errors:
        scored += f", {n_errors} of {n + n_errors} failed and excluded"
    unit = "0-100 scale" if scale == "percent" else "metric's own scale"
    direction = "" if agg.get("higher_is_better", True) else ", lower is better"
    facts = (
        f"{interval}; {scored}; metric {name} ({unit}{direction}); "
        f"self-reported, osel {record.osel_version}"
    )

    dataset: dict[str, Any] = {"id": dataset_id, "task_id": task_id}
    if dataset_revision is not None:
        dataset["revision"] = dataset_revision
    entry: dict[str, Any] = {"dataset": dataset, "value": value}
    when = _iso_date(date) if date is not None else _run_date(record)
    if when is not None:
        entry["date"] = when
    if source_url is not None:
        entry["source"] = {"url": source_url}
        if source_name is not None:
            entry["source"]["name"] = source_name
    entry["notes"] = f"{notes.strip()}; {facts}" if notes and notes.strip() else facts

    entries = [entry]
    text = f"# Self-reported result for {model_id}, exported by osel. Not verified.\n"
    text += yaml.safe_dump(entries, sort_keys=False, allow_unicode=True, width=10_000)
    size = len(text.encode("utf-8"))
    if size > MAX_FILE_BYTES:
        raise InvalidInputError(
            f"the file would be {size} bytes; the Hub rejects files over 10 kB. Shorten the notes"
        )

    rows = [
        ("Model", model_id),
        ("Benchmark", f"[{dataset_id}](https://huggingface.co/datasets/{dataset_id}), task {task_id}"),
        ("Metric", f"{name} ({unit}{direction})"),
        ("Score", _num(value)),
        ("Uncertainty", interval),
        ("Examples", scored),
    ]
    if when is not None:
        rows.append(("Evaluated", when))
    if source_url is not None:
        rows.append(("Source", f"{source_name}: {source_url}" if source_name else source_url))
    if notes and notes.strip():
        rows.append(("Setup", notes.strip()))
    rows.append(("Run", f"{record.run_id}, data {record.dataset.get('identity')}"))
    card = "\n".join(
        [
            f"### {_md_cell(name)} on {dataset_id}",
            "",
            "| | |",
            "| --- | --- |",
            *(f"| {k} | {_md_cell(v)} |" for k, v in rows),
            "",
            f"Self-reported with [osel](https://github.com/orridian/osel) {record.osel_version}; "
            "not verified by Hugging Face. An interval here covers only which examples were "
            "sampled, not run-to-run, prompt or setup differences. Overlapping intervals do not "
            "show that two models are tied: compare them on the same examples.",
            "",
        ]
    )
    return HFEvalExport(entries=entries, yaml_text=text, card=card)
