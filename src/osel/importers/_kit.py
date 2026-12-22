"""Shared building blocks for osel importers (internal; see docs/contributing-an-importer.md).

The existing importers (``lm_eval``, ``promptfoo``) predate this module and keep their own copies
of these helpers, so their behaviour and error messages are unchanged. New importers should use
the helpers here so every importer follows the same contract:

* Reading: :func:`read_text` refuses missing, unreadable, undecodable or oversized files with
  :class:`~osel.errors.InvalidInputError` (CLI exit code 2), never a traceback.
* Pairing: an example ID must identify *the same test case* across two runs of the tool. Build it
  from the tool's own stable ID if it has one, else from a position plus a content hash
  (:func:`pair_id`). Never from the prompt, model or provider: those are what is being compared.
* Duplicates: :func:`refuse_duplicates` rejects a file in which one ID appears twice (usually
  several runs concatenated, or ``--repeat``).
* Scores: :func:`finite_number` turns a per-example score into a finite float or refuses it.
  osel never re-scores; it imports the tool's own per-example values.
* Metrics: :class:`ToolScore` is a metric that reads a precomputed score from the prediction.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from osel.errors import InvalidInputError, MetricError
from osel.schema import Example

#: Default cap on the size of an untrusted input file (bytes). Importers may pass a larger one.
MAX_BYTES = 512 * 1024 * 1024


def read_text(path: str | Path, encoding: str = "utf-8", *, max_bytes: int = MAX_BYTES) -> str:
    """Read a whole input file, turning every failure into InvalidInputError."""
    src = Path(path)
    try:
        size = src.stat().st_size
    except FileNotFoundError:
        raise InvalidInputError(f"file not found: {src}") from None
    except OSError as exc:
        raise InvalidInputError(f"cannot read {src}: {exc}") from exc
    if size > max_bytes:
        raise InvalidInputError(f"{src}: {size} bytes is over the {max_bytes}-byte limit")
    try:
        return src.read_text(encoding=encoding)
    except (OSError, UnicodeDecodeError) as exc:
        raise InvalidInputError(f"cannot read {src}: {exc}") from exc


def read_json(path: str | Path, encoding: str = "utf-8", *, max_bytes: int = MAX_BYTES) -> Any:
    """Parse a whole JSON file; invalid JSON is InvalidInputError."""
    text = read_text(path, encoding, max_bytes=max_bytes)
    try:
        return json.loads(text)
    except (ValueError, RecursionError) as exc:
        raise InvalidInputError(f"{path}: not valid JSON ({_json_error(exc)})") from None


def read_jsonl(
    path: str | Path, encoding: str = "utf-8", *, max_bytes: int = MAX_BYTES
) -> list[dict[str, Any]]:
    """Parse a JSON Lines file of objects (blank lines skipped); anything else is refused.

    Lines are split on ``\\n`` only (``\\r\\n`` handled), never with ``str.splitlines``, which
    also splits on U+2028, U+2029 and U+0085: those are legal raw inside JSON strings.
    """
    rows: list[dict[str, Any]] = []
    text = read_text(path, encoding, max_bytes=max_bytes)
    for lineno, line in enumerate(text.split("\n"), 1):
        line = line.removesuffix("\r")
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except (ValueError, RecursionError) as exc:
            raise InvalidInputError(
                f"{path}: line {lineno} is not valid JSON ({_json_error(exc)})"
            ) from None
        if not isinstance(obj, dict):
            raise InvalidInputError(f"{path}: line {lineno} is not a JSON object")
        rows.append(obj)
    if not rows:
        raise InvalidInputError(f"{path}: no records found")
    return rows


def _json_error(exc: ValueError | RecursionError) -> str:
    # json.loads raises JSONDecodeError for syntax errors, a plain ValueError for integers over
    # the int-string conversion limit (4300 digits) and RecursionError for very deep nesting.
    if isinstance(exc, json.JSONDecodeError):
        return exc.msg
    if isinstance(exc, RecursionError):
        return "nested too deeply"
    return str(exc)


def content_hash(value: Any) -> str:
    """SHA-256 of ``value`` as canonical JSON (sorted keys, no whitespace).

    Unpaired surrogates (``"\\ud800"`` escaped in JSON) are not valid Unicode and are refused
    with InvalidInputError rather than hashed some other way.
    """
    text = json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str
    )
    try:
        data = text.encode("utf-8")
    except UnicodeEncodeError:
        raise InvalidInputError(
            "input contains an unpaired surrogate escape, which is not valid Unicode"
        ) from None
    return hashlib.sha256(data).hexdigest()


def pair_id(position: int | str, content: Any, *, digits: int = 12) -> str:
    """An example ID ``"<position>-<hash>"``: stable across re-runs, changes if the test changes."""
    return f"{position}-{content_hash(content)[:digits]}"


def refuse_duplicates(ids: Iterable[str], *, what: str = "example ID") -> None:
    """Raise InvalidInputError if any ID occurs more than once."""
    counts: dict[str, int] = {}
    for i in ids:
        counts[i] = counts.get(i, 0) + 1
    dupes = [k for k, n in counts.items() if n > 1]
    if dupes:
        raise InvalidInputError(
            f"{what} {dupes[0]!r} appears {counts[dupes[0]]} times; "
            "is this several runs concatenated, or a repeated run?"
        )


def finite_number(value: Any, what: str, where: str) -> float:
    """A finite float from a bool/int/float score, else InvalidInputError.

    Strings are refused on purpose: a stringified score usually means a legacy or re-serialised
    format that the importer should parse explicitly.
    """
    if isinstance(value, bool):
        return float(value)
    if isinstance(value, (int, float)):
        try:
            number = float(value)
        except OverflowError:
            number = math.inf
        if math.isfinite(number):
            return number
    raise InvalidInputError(f"{what} for {where} is {value!r}, not a finite number")


class ToolScore:
    """A metric that returns a score computed by the source tool.

    Each prediction is a mapping ``{"scores": {metric_name: float, ...}, ...}``. Subclass it in
    your importer with a ``version`` naming the tool, so records say where scores came from.
    """

    version = "tool-1"
    tool = "source tool"

    def __init__(self, name: str, higher_is_better: bool = True) -> None:
        self.name = name
        self.higher_is_better = bool(higher_is_better)

    def score(self, prediction: Any, example: Example) -> float:
        try:
            return float(prediction["scores"][self.name])
        except (KeyError, TypeError, ValueError) as exc:
            raise MetricError(f"no {self.tool} score for {self.name!r}: {exc}") from exc
