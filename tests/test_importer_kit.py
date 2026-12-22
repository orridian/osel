"""The importer kit (src/osel/importers/_kit.py) and the scaffold script (scripts/new_importer.py)."""

from __future__ import annotations

import importlib.util
import shutil
import sys
from pathlib import Path

import pytest

from osel.errors import InvalidInputError
from osel.importers import _kit

ROOT = Path(__file__).resolve().parents[1]


def _load(path: Path, name: str):  # type: ignore[no-untyped-def]
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_pair_id_is_stable_and_content_sensitive():
    assert _kit.pair_id(3, {"b": 1, "a": 2}) == _kit.pair_id(3, {"a": 2, "b": 1})
    assert _kit.pair_id(3, {"a": 1}) != _kit.pair_id(3, {"a": 2})
    assert _kit.pair_id(3, {"a": 1}).startswith("3-")


def test_refuse_duplicates():
    _kit.refuse_duplicates(["a", "b"])
    with pytest.raises(InvalidInputError, match="appears 2 times"):
        _kit.refuse_duplicates(["a", "b", "a"])


@pytest.mark.parametrize("bad", [None, "1.0", float("nan"), float("inf"), 10**400, [1]])
def test_finite_number_refuses(bad):
    with pytest.raises(InvalidInputError):
        _kit.finite_number(bad, "score", "test 1")


def test_finite_number_accepts():
    assert _kit.finite_number(True, "s", "w") == 1.0
    assert _kit.finite_number(2, "s", "w") == 2.0


def test_readers_refuse_bad_files(tmp_path):
    with pytest.raises(InvalidInputError, match="not found"):
        _kit.read_text(tmp_path / "nope")
    big = tmp_path / "big.json"
    big.write_text("[" + "1," * 100 + "1]")
    with pytest.raises(InvalidInputError, match="limit"):
        _kit.read_json(big, max_bytes=10)
    deep = tmp_path / "deep.json"
    deep.write_text("[" * 100_000 + "]" * 100_000)
    with pytest.raises(InvalidInputError):
        _kit.read_json(deep)
    lines = tmp_path / "x.jsonl"
    lines.write_text('{"a": 1}\n[1]\n')
    with pytest.raises(InvalidInputError, match="line 2"):
        _kit.read_jsonl(lines)
    lines.write_bytes(b"\xff\xfe\x00")
    with pytest.raises(InvalidInputError):
        _kit.read_jsonl(lines)


def test_scaffold_generates_working_skeleton(tmp_path):
    gen = _load(ROOT / "scripts" / "new_importer.py", "new_importer_under_test")
    (tmp_path / "tests").mkdir()
    shutil.copy(ROOT / "CHANGELOG.md", tmp_path / "CHANGELOG.md")
    shutil.copy(ROOT / "tests" / "test_importer_conformance.py", tmp_path / "tests")
    assert gen.main(["Open-AI evals", "--root", str(tmp_path)]) == 0

    module = tmp_path / "src" / "osel" / "importers" / "open_ai_evals.py"
    assert (tmp_path / "tests" / "test_import_open_ai_evals.py").exists()
    assert (tmp_path / "tests" / "fixtures" / "open_ai_evals" / "README.md").exists()
    assert (tmp_path / "docs" / "howto-open-ai-evals.md").exists()
    changelog = (tmp_path / "CHANGELOG.md").read_text(encoding="utf-8")
    unreleased = changelog.split("## [Unreleased]")[1].split("\n## [")[0]
    assert "osel.import_open_ai_evals" in unreleased
    conf = (tmp_path / "tests" / "test_importer_conformance.py").read_text(encoding="utf-8")
    assert "# Case(\"open-ai-evals\", import_open_ai_evals" in conf
    assert gen.MARKER in conf

    mod = _load(module, "osel_generated_importer")
    empty = tmp_path / "r.json"
    empty.write_text("{}")
    with pytest.raises(InvalidInputError, match="no results"):
        mod.import_open_ai_evals(empty)
    # refuses to overwrite
    assert gen.main(["Open-AI evals", "--root", str(tmp_path)]) == 1


@pytest.mark.parametrize("sep", ["\u2028", "\u2029", "\u0085"])
def test_read_jsonl_splits_on_newlines_only(tmp_path, sep):
    src = tmp_path / "x.jsonl"
    src.write_text(f'{{"a": "1{sep}2"}}\r\n\r\n{{"a": "3"}}\r\n', encoding="utf-8", newline="")
    assert _kit.read_jsonl(src) == [{"a": f"1{sep}2"}, {"a": "3"}]
    src.write_text(f'{{"a": "1{sep}2"}}\n\n{{bad\n', encoding="utf-8")
    with pytest.raises(InvalidInputError, match="line 3"):
        _kit.read_jsonl(src)


@pytest.mark.parametrize("payload", ["1" * 5000, "[" * 100_000 + "]" * 100_000])
def test_readers_refuse_huge_ints_and_deep_nesting(tmp_path, payload):
    src = tmp_path / "x.json"
    src.write_text(payload, encoding="utf-8")
    with pytest.raises(InvalidInputError):
        _kit.read_json(src)
    src.write_text('{"a": ' + payload + "}\n", encoding="utf-8")
    with pytest.raises(InvalidInputError, match="line 1"):
        _kit.read_jsonl(src)


def test_content_hash_refuses_lone_surrogate_and_keeps_valid_hashes():
    with pytest.raises(InvalidInputError, match="surrogate"):
        _kit.content_hash({"q": "\ud800"})
    # pinned: same canonical JSON + SHA-256 as promptfoo.vars_hash in v0.1.0a6
    assert _kit.content_hash({"q": "caf\u00e9 \u2028 \U0001F600"}) == (
        "5b41cccf0e4618ee5c7c7d211c154c168052b248f98ee2b962de176901aba19d"
    )
