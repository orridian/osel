"""osel's own nesting limit: the same on every Python version and operating system.

Python 3.14 on Linux parses JSON nested 100,000 levels deep without an error, so nothing here may depend on
the interpreter giving up. Input one level over the limit parses fine everywhere: only osel refuses it.
"""

from __future__ import annotations

import ast
import json
from pathlib import Path

import pytest

import osel
from osel import _jsonio
from osel._jsonio import MAX_DEPTH, MAX_RUN_DEPTH, check_depth, too_deep
from osel.agreement import load_labels
from osel.cli import main
from osel.config import load_config
from osel.dataset import load_dataset
from osel.errors import InvalidInputError
from osel.importers import lighteval
from osel.record import RunStore, load_run, save_run
from osel.runner import load_predictions

FIX = Path(__file__).parent / "fixtures"


def nested(levels: int) -> str:
    return "[" * levels + "]" * levels


def value(levels: int) -> list:
    out: list = []
    for _ in range(levels - 1):
        out = [out]
    return out


@pytest.fixture
def no_parser(monkeypatch):
    """A parser without a limit, as on Python 3.14 on Linux: reaching it with deep text is the bug."""

    def parse(*args, **kwargs):
        raise AssertionError("over-limit text reached the parser")

    monkeypatch.setattr(json, "loads", parse)


# --- the check itself ------------------------------------------------------------------------


@pytest.mark.parametrize(
    "template",
    [
        "%s",
        '{"a": 1, "b": [[], {}, "x"], "c": %s}',
        '[%s, "tail", {"k": []}]',
        '{"q\\"[[": "\\\\", "r": %s, "s": "]]\\\\\\""}',
        '["", "", "[", "", %s]',
        '["\\ud83d\\n\\t", "caf\u00e9 \u2028 {", %s]',
    ],
)
def test_limit_is_exact(template: str) -> None:
    outer = 0 if template == "%s" else 1
    good, bad = template % nested(MAX_DEPTH - outer), template % nested(MAX_DEPTH - outer + 1)
    assert not too_deep(_jsonio.loads(good))
    assert too_deep(json.loads(bad))  # Python itself reads it
    with pytest.raises(ValueError, match="nested too deeply \\(over 200 levels\\)"):
        _jsonio.loads(bad)


@pytest.mark.parametrize("text", ["[" * 5000, "{" * 5000, '{"a":' * 5000, '"a\\\\"' + "[ " * 5000])
def test_unclosed_brackets_are_refused_before_parsing(text: str, no_parser) -> None:
    with pytest.raises(ValueError, match="nested"):
        _jsonio.loads(text)


def test_brackets_in_strings_and_many_siblings_do_not_count() -> None:
    texts = ["[" * 5000, '\\" [{' * 5000, "\\\\" + "[" * 5000, "]" * 5000 + "[" * 5000, '"' * 501 + "{" * 999]
    for data in (texts, {t: t for t in texts}, [{"a": [t]} for t in texts], [[{}]] * 5000):
        assert _jsonio.loads(json.dumps(data)) == data
        assert _jsonio.loads(json.dumps(data, ensure_ascii=False, indent=1)) == data


def test_check_agrees_with_the_real_depth() -> None:
    import random

    rng = random.Random(7)

    def tree(levels: int):
        if levels == 0:
            return rng.choice([1, None, 'a"[', "\\", "}{", ""])
        kids = [tree(levels - 1), *(tree(rng.randrange(min(levels, 3))) for _ in range(rng.randrange(3)))]
        rng.shuffle(kids)
        return kids if rng.random() < 0.5 else {f'k[{i}"\\': k for i, k in enumerate(kids)}

    for levels in (1, 2, 5, 15, 16, 17, 18, 40):
        for _ in range(20):
            text = json.dumps([tree(levels - 1)] + [0] * 3) + " " * 3
            depth = next(d for d in range(1, 60) if not too_deep(json.loads(text), d))
            check_depth(text, depth)
            if text.count("[") + text.count("{") > depth - 1:
                with pytest.raises(ValueError):
                    check_depth(text, depth - 1)


def test_too_deep_on_python_data() -> None:
    assert not too_deep(value(MAX_DEPTH)) and too_deep(value(MAX_DEPTH + 1))
    assert not too_deep("[" * 5000) and not too_deep(None) and not too_deep([])
    assert too_deep({"a": (value(MAX_DEPTH - 1),)}) and too_deep(value(100_000))
    loop: list = []
    loop.append(loop)
    assert too_deep(loop)
    shared: list = []
    for _ in range(100):  # 2**100 paths, but only 100 different lists
        shared = [shared, shared]
    assert not too_deep(shared)


# --- every reader ----------------------------------------------------------------------------


def _write(path: Path, text: str) -> Path:
    path.write_text(text, encoding="utf-8")
    return path


def _dataset(tmp_path: Path, levels: int, suffix: str = ".jsonl") -> Path:
    row = '{"id": "a", "input": ' + nested(levels) + ', "reference": "x [[["}'
    return _write(tmp_path / f"d{suffix}", row + "\n" if suffix == ".jsonl" else f"[{row}]")


@pytest.mark.parametrize(("suffix", "around"), [(".jsonl", 1), (".json", 2)])
def test_dataset(tmp_path: Path, capsys, suffix: str, around: int) -> None:
    path = _dataset(tmp_path, MAX_DEPTH - around, suffix)
    assert len(load_dataset(path)) == 1 and main(["dataset", "validate", str(path)]) == 0
    capsys.readouterr()
    path = _dataset(tmp_path, MAX_DEPTH - around + 1, suffix)
    assert main(["dataset", "validate", str(path)]) == 2
    out = capsys.readouterr()
    assert "nested too deeply" in out.out + out.err


@pytest.mark.parametrize(
    ("argv", "name", "text"),
    [
        (["import", "lm-eval"], "s.jsonl", '{"doc_id": 0, "x": %s}\n'),
        (["import", "promptfoo"], "r.json", '{"results": %s}'),
        (["import", "deepeval"], "r.json", '{"testCases": %s}'),
        (["import", "lighteval"], "r.json", '[{"doc": %s}]'),
        (["import", "lighteval"], "r.jsonl", '{"doc": %s}\n'),
        (["import", "scores"], "s.json", '[{"id": "a", "score": %s}]'),
        (["import", "scores"], "s.jsonl", '{"id": "a", "score": %s}\n'),
        (["run", "show"], "run.json", '{"run_id": %s}'),
        (["report"], "run.json", '{"run_id": %s}'),
    ],
)
def test_readers_refuse_without_help_from_python(tmp_path: Path, capsys, no_parser, argv, name, text) -> None:
    for levels in (MAX_RUN_DEPTH, 100_000):
        path = _write(tmp_path / name, text % nested(levels))
        assert main(["--store", str(tmp_path / "store"), *argv, str(path)]) == 2
        assert "nested too deeply" in capsys.readouterr().err


def test_predictions_and_labels(tmp_path: Path, no_parser) -> None:
    line = '{"id": "a", "output": ' + nested(MAX_RUN_DEPTH) + ', "label": 1}\n'
    path = _write(tmp_path / "p.jsonl", line)
    with pytest.raises(InvalidInputError) as info:
        load_predictions(path)
    assert "nested too deeply" in str(info.value.details)
    with pytest.raises(InvalidInputError, match="nested too deeply"):
        load_labels(path)


@pytest.mark.parametrize("name", ["c.yaml", "c.json"])
def test_config(tmp_path: Path, name: str) -> None:
    text = '{"dataset": "d.jsonl", "predictions": "p.jsonl", "metrics": [{"name": "exact_match", "x": %s}]}'
    with pytest.raises(InvalidInputError, match="nested too deeply"):
        load_config(_write(tmp_path / name, text % nested(MAX_DEPTH - 2)))
    with pytest.raises(InvalidInputError, match="nested too deeply"):
        load_config(_write(tmp_path / name, text % nested(3000)))
    try:
        load_config(_write(tmp_path / name, text % nested(MAX_DEPTH - 3)))
    except InvalidInputError as exc:  # the option may be unknown, but the depth is fine
        assert "nested" not in str(exc)


def test_yaml_aliases_cannot_hide_depth(tmp_path: Path) -> None:
    lines = ["x0: &x0 []"] + [f"x{i}: &x{i} [*x{i - 1}]" for i in range(1, MAX_DEPTH + 1)]
    with pytest.raises(InvalidInputError, match="nested too deeply"):
        load_config(_write(tmp_path / "c.yaml", "\n".join(lines)))
    with pytest.raises(InvalidInputError, match="nested too deeply"):
        load_config(_write(tmp_path / "c.yaml", "x: &x [*x]"))


def test_deepeval_from_python_data() -> None:
    case = {"name": "t", "input": "q", "actualOutput": value(MAX_DEPTH), "metricsData": []}
    with pytest.raises(InvalidInputError, match="nested too deeply"):
        osel.import_deepeval({"testCases": [case]})


def test_lighteval_string_cells(tmp_path: Path, monkeypatch) -> None:
    with pytest.raises(InvalidInputError):  # Python's tokenizer stops at 200 brackets on its own
        lighteval._literal(nested(MAX_DEPTH + 1), "gold", 1, tmp_path)
    monkeypatch.setattr(ast, "literal_eval", lambda text: value(MAX_DEPTH + 1))
    with pytest.raises(InvalidInputError, match="nested too deeply"):
        lighteval._literal("[]", "gold", 1, tmp_path)


def test_examples_from_python() -> None:
    rows = [{"id": "a", "input": value(MAX_DEPTH), "reference": "x"}]
    with pytest.raises(InvalidInputError) as info:
        osel.evaluate(rows, metrics=["exact_match"], predictions={"a": "x"})
    assert "row 1: nested too deeply" in str(info.value.details)


# --- writing, reading back and comparing -----------------------------------------------------


def test_data_at_the_limit_survives_save_load_and_compare(tmp_path: Path, capsys) -> None:
    rows = [{"id": "a", "input": value(MAX_DEPTH - 1), "reference": "x"}]
    record = osel.evaluate(rows, metrics=["exact_match"], predictions={"a": value(MAX_DEPTH)})
    path = save_run(record, tmp_path / "run.json")
    assert load_run(path).examples[0]["prediction"] == value(MAX_DEPTH)
    html = str(tmp_path / "r.html")
    store = ["--store", str(tmp_path / "store")]
    assert main([*store, "compare", str(path), str(path), "--html", html, "--html-include-outputs"]) == 0
    assert main([*store, "report", str(path), "--format", "json", "--full"]) == 0
    capsys.readouterr()


@pytest.mark.parametrize("levels", [MAX_DEPTH + 1, 100_000])
def test_deeper_predictions_are_stored_as_a_note(tmp_path: Path, levels: int) -> None:
    rows = [{"id": "a", "input": "q", "reference": "x"}]
    record = osel.evaluate(rows, metrics=["exact_match"], predict=lambda _: value(levels))
    assert record.examples[0]["prediction"] == "<nested over 200 levels>"
    warning = next(w for w in record.warnings if "not JSON-serializable" in w)
    assert "nested over 200 levels" in warning and "a short note" in warning
    assert record.examples[0]["scores"] == {"exact_match": 0.0}
    load_run(save_run(record, tmp_path / "run.json"))


def test_a_deep_file_in_the_store_does_not_stop_listing(tmp_path: Path, capsys) -> None:
    store = RunStore(tmp_path)
    _write(tmp_path / "bad.json", nested(100_000))
    assert [p.name for p in store.list()] == ["bad.json"]
    assert main(["--store", str(tmp_path), "run", "list"]) == 0
    assert "(unreadable)" in capsys.readouterr().out
