"""Shared code for importers of per-example evaluator scores (Phoenix, Langfuse).

Both platforms store, per dataset item and per run of an experiment, any number of named
evaluations, each with an optional numeric score, an optional label and an optional error. The
importer modules parse their own export format into :class:`Row` objects; this module turns rows
into osel examples and predictions: it picks the metrics, maps labels to 0/1 only when asked,
and refuses repeated runs of one item unless they are explicitly averaged.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

from osel.errors import InvalidInputError, MetricError
from osel.schema import Example

AGGREGATES = ("mean",)


@dataclass
class Obs:
    """One evaluation of one run: a score, a label, or an error (any may be missing)."""

    score: float | None = None
    label: str | None = None
    error: str | None = None


@dataclass
class Row:
    """One run of one dataset item, with its evaluations by evaluator name."""

    item_id: str
    content: str
    where: str
    repetition: int | None = None
    task_error: str | None = None
    obs: dict[str, Obs] = field(default_factory=dict)


class ImportedScore:
    """A metric that returns a score computed by another tool's evaluator.

    The prediction for each example is a mapping with ``scores`` (name -> value) and ``errors``
    (name -> message); a missing score is a per-example error, as in the other importers.
    """

    version = "evaluator-score-1"

    def __init__(self, name: str, higher_is_better: bool = True) -> None:
        self.name = name
        self.higher_is_better = bool(higher_is_better)

    def score(self, prediction: Any, example: Example) -> float:
        errors = prediction.get("errors") if isinstance(prediction, Mapping) else None
        if isinstance(errors, Mapping) and self.name in errors:
            raise MetricError(str(errors[self.name]))
        try:
            return float(prediction["scores"][self.name])
        except (KeyError, TypeError, ValueError) as exc:
            raise MetricError(f"no score for {self.name!r}: {exc}") from exc


def content_hash(*parts: Any) -> str:
    """SHA-256 of the parts as canonical JSON (sorted keys, no whitespace)."""
    try:
        text = json.dumps(
            list(parts), sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str
        )
        return hashlib.sha256(text.encode("utf-8")).hexdigest()
    except (UnicodeEncodeError, RecursionError, ValueError) as exc:
        raise InvalidInputError(f"cannot hash item content: {type(exc).__name__}") from None


def load_json(text: str, where: str) -> Any:
    """``json.loads`` whose failures (huge integers, deep nesting) are invalid input."""
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        raise
    except (ValueError, RecursionError) as exc:
        raise InvalidInputError(f"{where}: cannot read JSON ({type(exc).__name__})") from None


def number(value: Any, what: str, where: str) -> float | None:
    """A finite float, ``None`` for a missing value; anything else is invalid input."""
    if value is None:
        return None
    if isinstance(value, bool):
        return float(value)
    if isinstance(value, (int, float)):
        try:
            result = float(value)
        except OverflowError:
            result = math.inf
        if math.isfinite(result):
            return result
    raise InvalidInputError(f"{what} for {where} is {value!r}, not a finite number")


def names(value: Any) -> list[str]:
    """A name list; a single string means one name, not its letters."""
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    return [v for v in value if isinstance(v, str)]


def parse_pass_labels(value: Any) -> dict[str, set[str]]:
    """``{"evaluator": "label" | [labels]}`` or ``["evaluator=label", ...]`` -> name -> labels."""
    out: dict[str, set[str]] = {}
    if value is None:
        return out
    if isinstance(value, Mapping):
        for k, v in value.items():
            labels = names(v)
            if not isinstance(k, str) or not k or not labels:
                raise InvalidInputError(f"pass label for {k!r} must name at least one label")
            out.setdefault(k, set()).update(labels)
        return out
    for item in names(value):
        evaluator, sep, label = item.partition("=")
        if not sep or not evaluator or not label:
            raise InvalidInputError(
                f"--pass-label {item!r}: expected NAME=LABEL, e.g. correctness=correct"
            )
        out.setdefault(evaluator, set()).add(label)
    return out


@dataclass
class Built:
    examples: list[dict[str, Any]]
    predictions: dict[str, Any]
    specs: list[str | dict[str, Any]]
    metrics: list[str]
    warnings: list[str]
    repetitions: dict[str, int]


def build(
    rows: list[Row],
    *,
    source: str,
    id_field: str,
    metric_ref: str,
    metrics: Iterable[str] | None,
    pass_labels: Mapping[str, set[str]],
    aggregate: str | None,
    lower_is_better: Iterable[str],
    repeat_hint: str,
    kind: str = "evaluator",
) -> Built:
    """Examples, predictions and metric specs for ``osel.runner.evaluate``."""
    if aggregate is not None and aggregate not in AGGREGATES:
        raise InvalidInputError(
            f"aggregate must be one of {', '.join(AGGREGATES)}, got {aggregate!r}"
        )
    if not rows:
        raise InvalidInputError(f"{source}: no runs found")

    # Evaluators in order of first appearance, and whether each ever has a score or a label.
    order: list[str] = []
    has_score: set[str] = set()
    has_label: set[str] = set()
    for r in rows:
        for n, o in r.obs.items():
            if n not in order:
                order.append(n)
            if o.score is not None:
                has_score.add(n)
            if o.label is not None:
                has_label.add(n)

    unknown = [n for n in pass_labels if n not in order]
    if unknown:
        raise InvalidInputError(
            f"--pass-label names {kind}(s) not in {source}: {', '.join(unknown)}; "
            f"available: {', '.join(order) or '(none)'}"
        )
    usable = [n for n in order if n in has_score or n in pass_labels]
    label_only = [n for n in order if n not in usable and n in has_label]
    wanted = list(dict.fromkeys(names(metrics)))
    if wanted:
        missing = [m for m in wanted if m not in order]
        if missing:
            raise InvalidInputError(
                f"{kind}(s) {', '.join(missing)} not in {source}; "
                f"available: {', '.join(order) or '(none)'}"
            )
        unscored = [m for m in wanted if m not in usable]
        if unscored:
            raise InvalidInputError(
                f"{kind} {unscored[0]!r} has labels but no numeric scores in {source}; "
                f"map its labels to pass/fail with --pass-label {unscored[0]}=LABEL"
            )
    else:
        wanted = usable
    if not wanted:
        hint = (
            f"; {kind}(s) {', '.join(label_only)} have labels only: map one to pass/fail with "
            f"--pass-label {label_only[0]}=LABEL" if label_only else ""
        )
        raise InvalidInputError(f"{source}: no {kind} with numeric scores{hint}")
    lower = names(lower_is_better)
    stray = [m for m in lower if m not in wanted]
    if stray:
        raise InvalidInputError(
            f"--lower-is-better names metric(s) not being imported: {', '.join(stray)}"
        )

    warnings: list[str] = []
    skipped = [n for n in label_only if n not in wanted]
    if skipped and not names(metrics):
        warnings.append(
            f"{kind}(s) {', '.join(skipped)} have labels but no numeric scores and were not "
            f"imported; to import one, map its labels with --pass-label {skipped[0]}=LABEL"
        )

    groups: dict[str, list[Row]] = {}
    for r in rows:
        groups.setdefault(r.item_id, []).append(r)
    repeated = {k: len(v) for k, v in groups.items() if len(v) > 1}
    if repeated and aggregate is None:
        first = next(iter(repeated))
        raise InvalidInputError(
            f"{source} has {max(repeated.values())} runs of some {id_field}s (e.g. {first}: "
            f"{repeated[first]} runs). Repeated runs of one item are not independent examples. "
            f"{repeat_hint}"
        )

    examples: list[dict[str, Any]] = []
    predictions: dict[str, Any] = {}
    counts: dict[str, int] = {}
    partial: dict[str, int] = {}
    for item_id, group in groups.items():
        contents = {r.content for r in group}
        if len(contents) > 1:
            raise InvalidInputError(
                f"{id_field} {item_id} has different input or reference output in different "
                "runs of the same file; is this several datasets or versions concatenated?"
            )
        scores: dict[str, float] = {}
        errors: dict[str, str] = {}
        for m in wanted:
            values: list[float] = []
            failed: list[str] = []
            for r in group:
                value, err = _value(r, m, pass_labels.get(m), kind)
                if value is None:
                    failed.append(err)
                else:
                    values.append(value)
            if not failed:
                scores[m] = sum(values) / len(values)
            elif len(group) == 1:
                errors[m] = failed[0]
            else:
                # Failures are rarely random: averaging the remaining runs would bias the mean.
                errors[m] = f"{len(failed)} of {len(group)} runs have no score: {failed[0]}"
                if values:
                    partial[m] = partial.get(m, 0) + 1
        counts[item_id] = len(group)
        examples.append(
            {"id": item_id, "input": {id_field: item_id, "content_sha256": group[0].content}}
        )
        predictions[item_id] = {
            "scores": scores,
            "errors": errors,
            "task_error": next((r.task_error for r in group if r.task_error), None),
            "runs": len(group),
        }

    if repeated:
        sizes = sorted(set(counts.values()))
        span = str(sizes[0]) if len(sizes) == 1 else f"{sizes[0]} to {sizes[-1]}"
        warnings.append(
            f"averaged {span} runs per {id_field} (--aggregate mean): each example's score is "
            "its mean over runs, so the comparison treats items, not runs, as the independent "
            f"units; 0/1 {kind}s become fractions and get the bootstrap, not McNemar"
        )

    for m, k in partial.items():
        warnings.append(
            f"metric {m!r}: {k} {id_field}(s) have some runs without a score; those items are "
            "recorded as errors, not averaged over the remaining runs"
        )

    specs: list[str | dict[str, Any]] = [
        {"use": metric_ref, "params": {"name": m, "higher_is_better": m not in lower}}
        for m in wanted
    ]
    return Built(examples, predictions, specs, wanted, warnings, counts)


def _value(
    row: Row, name: str, positive: set[str] | None, kind: str = "evaluator"
) -> tuple[float | None, str]:
    o = row.obs.get(name)
    if o is None:
        if row.task_error:
            return None, f"task error, no {name!r} evaluation: {row.task_error}"
        return None, f"no {name!r} evaluation for {row.where}"
    if o.error:
        return None, f"{kind} {name!r} failed: {o.error}"
    if positive is not None:
        if o.label is None:
            return None, f"no label from {kind} {name!r} for {row.where}"
        return (1.0 if o.label in positive else 0.0), ""
    if o.score is None:
        return None, f"no score from {kind} {name!r} for {row.where}"
    return o.score, ""
