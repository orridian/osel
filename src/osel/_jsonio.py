"""Small helpers for reading untrusted JSON / JSON Lines text safely (internal)."""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterator
from itertools import accumulate
from typing import Any

from osel.errors import InvalidInputError

# Most levels of nested objects and arrays osel reads. Python's own limit depends on its version and the
# operating system (on Linux, 3.14 parses 100,000 levels), so osel sets one that is the same everywhere.
# The ceiling is Python's default limit of 1,000 calls: saving a run and reading YAML can need about
# 2 calls per level.
MAX_DEPTH = 200
# A run file puts stored data (a prediction, the config) a few levels below its own top level. Anything
# osel accepted as input must still load after it was saved.
MAX_RUN_DEPTH = MAX_DEPTH + 10

_BRACES_TO_BRACKETS = bytes.maketrans(b"{}", b"[]")
_NOT_STRUCTURE = bytes(set(range(256)) - set(b'"[]{}'))
_STEP = {ord("["): 1, ord("]"): -1}
_ROUNDS = 16
_STRING = re.compile(rb'"[^"]*(?:"|\Z)')


def _too_deep_message(limit: int) -> str:
    return f"JSON is nested too deeply (over {limit} levels)"


def check_depth(text: str, limit: int = MAX_DEPTH) -> None:
    """Raise ``ValueError`` if JSON ``text`` nests over ``limit`` levels, before anything parses it.

    Brackets inside strings do not count. There is no recursion and no Python loop over the text, only a
    few passes at C speed: drop escapes, keep just quotes and brackets, and drop strings. Then each
    removal of all ``[]`` pairs takes away one level, from the inside out. Ordinary data is gone after a
    few rounds; whatever is left is measured with a running count of open brackets.
    """
    if text.count("[") + text.count("{") <= limit:
        return
    data = text.encode("utf-8", "surrogatepass")
    if b"\\" in data:
        data = data.replace(b"\\\\", b"").replace(b'\\"', b"")
    data = data.translate(_BRACES_TO_BRACKETS, _NOT_STRUCTURE)
    # Two quotes in a row cancel out; what is left are strings that contain brackets.
    data = _STRING.sub(b"", data.replace(b'""', b""))
    if b"[" * (limit + 1) in data:
        raise ValueError(_too_deep_message(limit))
    removed = 0
    while b"[]" in data and removed < _ROUNDS:
        data = data.replace(b"[]", b"")
        removed += 1
    if removed + max(accumulate(map(_STEP.__getitem__, data)), default=0) > limit:
        raise ValueError(_too_deep_message(limit))


def too_deep(value: Any, limit: int = MAX_DEPTH) -> bool:
    """True if already parsed data nests dicts, lists and tuples over ``limit`` levels.

    For data that did not come through :func:`loads`: YAML, Python literals, objects from another
    library. It goes level by level without recursion, visits a shared container once per level, and
    reports a container that contains itself as too deep.
    """
    level = [value] if isinstance(value, (dict, list, tuple)) else []
    for _ in range(limit):
        if not level:
            return False
        below: dict[int, Any] = {}
        for item in level:
            for child in item.values() if isinstance(item, dict) else item:
                if isinstance(child, (dict, list, tuple)):
                    below[id(child)] = child
        level = list(below.values())
    return bool(level)


def json_lines(text: str) -> Iterator[tuple[int, str]]:
    """Yield ``(line_number, line)`` splitting on ``\\n`` only (``\\r\\n`` handled).

    ``str.splitlines`` also splits on U+2028, U+2029, U+0085, ``\\v``, ``\\f`` and ``\\x1c-\\x1e``;
    the first three may appear raw inside JSON strings (e.g. files written with
    ``ensure_ascii=False``), so it would break valid records apart.
    """
    for lineno, line in enumerate(text.split("\n"), start=1):
        yield lineno, line.removesuffix("\r")


def loads(
    text: str,
    *,
    object_pairs_hook: Callable[[list[tuple[str, Any]]], Any] | None = None,
    max_depth: int = MAX_DEPTH,
) -> Any:
    """``json.loads`` that raises only ``json.JSONDecodeError``-like ``ValueError``.

    Nesting over ``max_depth`` levels is refused before parsing. Huge integers (over the int-string
    conversion limit) raise a plain ``ValueError``, which gets a short message.
    """
    check_depth(text, max_depth)
    try:
        return json.loads(text, object_pairs_hook=object_pairs_hook)
    except json.JSONDecodeError:
        raise
    except RecursionError:
        # Only if the caller has already used up most of Python's call limit.
        raise ValueError(_too_deep_message(max_depth)) from None
    except ValueError as exc:
        raise ValueError(f"JSON value cannot be read ({exc})") from None


def error_text(exc: ValueError) -> str:
    """A short message for an exception raised by :func:`loads`."""
    if isinstance(exc, json.JSONDecodeError):
        return f"{exc.msg} (column {exc.colno})"
    return str(exc)


def utf8(text: str, what: str = "input") -> bytes:
    """UTF-8 bytes for hashing; lone surrogates (e.g. ``"\\ud800"`` in JSON) are refused."""
    try:
        return text.encode("utf-8")
    except UnicodeEncodeError as exc:
        raise InvalidInputError(
            f"{what} contains an unpaired surrogate (U+{ord(exc.object[exc.start]):04X}), "
            "which is not valid Unicode; fix the escape sequence in the file"
        ) from None
