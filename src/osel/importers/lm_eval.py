"""Import EleutherAI lm-evaluation-harness per-sample logs as an osel run.

lm-eval writes one JSON object per document and filter when run with ``--log_samples``
(``samples_<task>_<timestamp>.jsonl``). Each object holds ``doc_id``, ``doc``, ``target``,
``filter``, ``metrics`` (the metric names), ``doc_hash``, ``target_hash``, ``prompt_hash`` and
one top-level value per metric, already scored by lm-eval.

osel does not re-score anything. Each sample becomes one example whose ID is ``doc_id`` and whose
scores are lm-eval's own per-sample values, so osel's paired statistics compare two lm-eval runs
document by document.

Dataset identity is built from ``doc_hash`` and ``target_hash`` (or a hash of ``doc`` and
``target`` for logs without them), not from the prompt: two runs over the same documents are
comparable even when the prompt, few-shot examples or model differ, which is usually the change
being measured. Different ``--limit`` values or task versions give different identities.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from osel.dataset import canonical_json
from osel.errors import InvalidInputError, MetricError
from osel.record import RunRecord
from osel.schema import Example

_METRIC_REF = "osel.importers.lm_eval:PrecomputedScore"


class PrecomputedScore:
    """A metric that returns a score computed elsewhere (here: by lm-eval).

    The prediction for each example is a mapping that contains the score under the metric's name.
    """

    version = "lm-eval-1"

    def __init__(self, name: str, higher_is_better: bool = True) -> None:
        self.name = name
        self.higher_is_better = bool(higher_is_better)

    def score(self, prediction: Any, example: Example) -> float:
        try:
            return float(prediction["scores"][self.name])
        except (KeyError, TypeError, ValueError) as exc:
            raise MetricError(f"no lm-eval score for {self.name!r}: {exc}") from exc


def _sha(obj: Any) -> str:
    text = obj if isinstance(obj, str) else canonical_json(obj)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _read_samples(path: Path, encoding: str) -> list[dict[str, Any]]:
    try:
        text = path.read_text(encoding=encoding)
    except FileNotFoundError:
        raise InvalidInputError(f"file not found: {path}") from None
    except (OSError, UnicodeDecodeError) as exc:
        raise InvalidInputError(f"cannot read {path}: {exc}") from exc
    samples = []
    for lineno, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as exc:
            raise InvalidInputError(f"{path}: line {lineno} is not valid JSON ({exc.msg})") from None
        if not isinstance(obj, dict) or "doc_id" not in obj:
            raise InvalidInputError(
                f"{path}: line {lineno} is not an lm-eval sample (no 'doc_id'); "
                "use the samples_<task>_<time>.jsonl file written by --log_samples"
            )
        samples.append(obj)
    if not samples:
        raise InvalidInputError(f"{path}: no samples found")
    return samples


def _score_value(value: Any, metric: str, doc_id: Any) -> float:
    if isinstance(value, bool):
        return float(value)
    if isinstance(value, (int, float)) and math.isfinite(value):
        return float(value)
    raise InvalidInputError(
        f"metric {metric!r} has a non-numeric per-sample value for doc_id {doc_id} "
        f"({type(value).__name__}); it is a corpus-level metric in lm-eval (e.g. bleu, f1 "
        "aggregations) and has no per-example score osel can compare"
    )


def import_lm_eval(
    path: str | Path,
    *,
    metrics: Iterable[str] | None = None,
    filter: str | None = None,  # noqa: A002 - matches lm-eval's own field name
    name: str | None = None,
    lower_is_better: Iterable[str] = (),
    encoding: str = "utf-8",
) -> RunRecord:
    """Build a run record from an lm-eval ``--log_samples`` JSONL file (not saved).

    ``metrics``: lm-eval metric names to import; may be omitted when the file has exactly one.
    ``filter``: lm-eval filter to use (e.g. ``strict-match``); required when the file has several.
    ``lower_is_better``: imported metrics where a lower value is better (default: higher is better).
    """
    from osel.runner import evaluate

    src = Path(path)
    samples = _read_samples(src, encoding)

    filters = sorted({str(s.get("filter", "none")) for s in samples})
    if filter is None:
        if len(filters) > 1:
            raise InvalidInputError(
                f"{src.name} has several lm-eval filters ({', '.join(filters)}); "
                "choose one with --filter"
            )
        chosen_filter = filters[0]
    else:
        if filter not in filters:
            raise InvalidInputError(
                f"no samples with filter {filter!r}; this file has: {', '.join(filters)}"
            )
        chosen_filter = filter
    rows = [s for s in samples if str(s.get("filter", "none")) == chosen_filter]

    available: list[str] = []
    for s in rows:
        for m in s.get("metrics") or []:
            if isinstance(m, str) and m not in available:
                available.append(m)
    wanted = list(metrics) if metrics is not None else []
    if not wanted:
        if len(available) != 1:
            raise InvalidInputError(
                f"{src.name} has metrics {', '.join(available) or '(none)'}; choose with --metric"
            )
        wanted = available
    missing = [m for m in wanted if m not in available]
    if missing:
        raise InvalidInputError(
            f"metric(s) {', '.join(missing)} not in this file; available: {', '.join(available)}"
        )
    lower = list(lower_is_better)
    stray = [m for m in lower if m not in wanted]
    if stray:
        raise InvalidInputError(
            f"--lower-is-better names metric(s) not being imported: {', '.join(stray)}"
        )

    counts: dict[str, int] = {}
    for s in rows:
        key = str(s["doc_id"])
        counts[key] = counts.get(key, 0) + 1
    dupes = [k for k, n in counts.items() if n > 1]
    if dupes:
        raise InvalidInputError(
            f"doc_id {dupes[0]} appears {counts[dupes[0]]} times for filter {chosen_filter!r}; "
            "is this several runs concatenated?"
        )

    examples: list[dict[str, Any]] = []
    predictions: dict[str, Any] = {}
    for s in rows:
        ex_id = str(s["doc_id"])
        doc_hash = s.get("doc_hash") or _sha(s.get("doc"))
        target_hash = s.get("target_hash") or _sha(str(s.get("target")))
        examples.append(
            {"id": ex_id, "input": {"doc_hash": doc_hash}, "reference": target_hash}
        )
        predictions[ex_id] = {
            "scores": {m: _score_value(s.get(m), m, s["doc_id"]) for m in wanted},
            "response": s.get("filtered_resps"),
        }

    specs: list[str | dict[str, Any]] = [
        {"use": _METRIC_REF, "params": {"name": m, "higher_is_better": m not in lower}}
        for m in wanted
    ]
    record = evaluate(
        examples, metrics=specs, predictions=predictions, name=name or src.stem
    )
    record.config["importer"] = "lm-eval"
    record.config["source"] = src.name
    record.config["filter"] = chosen_filter
    record.dataset["path"] = src.name
    return record
