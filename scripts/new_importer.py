"""Scaffold a new osel importer: module, tests, fixture folder, docs page, CHANGELOG line.

Usage::

    python scripts/new_importer.py NAME [--root REPO] [--dry-run]

NAME is the tool's CLI name, e.g. ``ragas`` or ``openai-evals``. The generated files are
skeletons full of TODOs; read docs/contributing-an-importer.md before filling them in. Nothing is
overwritten: the script stops if any target file already exists.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

MARKER = "    # new-importer-cases (scripts/new_importer.py inserts new cases above this line)\n"

MODULE = '''"""Import {title} results as osel runs.

TODO: describe the file this importer reads: which command writes it, its format and version,
and a link to the tool's source or docs that define it.

Pairing key. TODO: say what each example ID is built from and why it is stable across two runs of
the same test suite (the tool's own test ID, or position + content hash via _kit.pair_id). Never
include the model, prompt or provider: those are what users compare.

osel does not re-score anything. TODO: list the per-example metrics imported.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from osel.errors import InvalidInputError
from osel.importers import _kit
from osel.record import RunRecord

_METRIC_REF = "osel.importers.{module}:{cls}Score"


class {cls}Score(_kit.ToolScore):
    """A metric that returns a score computed by {title}."""

    version = "{name}-1"
    tool = "{title}"


def import_{module}(
    path: str | Path,
    *,
    name: str | None = None,
    lower_is_better: tuple[str, ...] = (),
    encoding: str = "utf-8",
) -> RunRecord:
    """Build a run record from a {title} results file (not saved)."""
    from osel.runner import evaluate

    src = Path(path)
    data = _kit.read_json(src, encoding)  # TODO: or _kit.read_jsonl for JSON Lines
    if not isinstance(data, dict):  # TODO: check the real top-level shape and version field
        raise InvalidInputError(f"{{src}}: not a {title} results file")
    rows: list[dict[str, Any]] = []  # TODO: extract one row per test case
    if not rows:
        raise InvalidInputError(f"{{src}}: no results found")

    # TODO: refuse repeated runs (--repeat / epochs / trials) explicitly, with a helpful message.
    examples: list[dict[str, Any]] = []
    predictions: dict[str, Any] = {{}}
    for pos, row in enumerate(rows):
        content = row.get("input")  # TODO: every content field that goes into the pairing key
        if content in (None, "", {{}}, []):
            # with no content the ID would be only a position, which mis-pairs silently
            raise InvalidInputError(f"{{src}}: test {{pos}} has no input to pair it by")
        ex_id = _kit.pair_id(pos, content)  # TODO: use the tool's stable test ID if any
        where = f"test {{ex_id}}"
        scores = {{"score": _kit.finite_number(row.get("score"), "score", where)}}  # TODO
        examples.append({{"id": ex_id, "input": {{"input_sha256": _kit.content_hash(row.get("input"))}}}})
        predictions[ex_id] = {{"scores": scores}}
    _kit.refuse_duplicates(e["id"] for e in examples)

    metric_names = ["score"]  # TODO
    # Never infer direction from the data: higher is better unless the user says otherwise (or
    # the tool's file declares it; then refuse a user override that contradicts it).
    stray = [m for m in lower_is_better if m not in metric_names]
    if stray:
        raise InvalidInputError(f"--lower-is-better names metric(s) not imported: {{stray}}")
    specs: list[str | dict[str, Any]] = [
        {{"use": _METRIC_REF, "params": {{"name": m, "higher_is_better": m not in lower_is_better}}}}
        for m in metric_names
    ]
    record = evaluate(examples, metrics=specs, predictions=predictions, name=name or src.stem)
    record.config["importer"] = "{name}"
    record.config["source"] = src.name
    record.dataset["path"] = src.name
    return record
'''

TEST = '''"""Importing {title} results as osel runs.

Fixtures in tests/fixtures/{module}/ MUST be written by the real tool (trimmed if large), with a
README.md saying which version and command produced them. Hand-written files are only for edge
cases the real tool cannot easily produce, and must say so.
"""

from __future__ import annotations

from pathlib import Path

import pytest

FIX = Path(__file__).parent / "fixtures" / "{module}"

pytestmark = pytest.mark.skip(reason="TODO: {title} importer not implemented yet")


def test_import_builds_a_run_from_per_example_scores():
    # TODO: import FIX / "baseline.json"; check IDs, per-example scores, and that the mean of
    # each metric equals the summary the tool itself reports for that file.
    raise NotImplementedError


def test_two_runs_on_the_same_tests_pair_and_compare():
    # TODO: import baseline and current; osel.compare_runs must pair every example.
    raise NotImplementedError


def test_changed_test_list_does_not_silently_pair():
    # TODO: reorder/insert a test; IDs (or dataset identity) must change.
    raise NotImplementedError


def test_repeated_run_is_refused():
    # TODO: a file from --repeat / epochs / trials must raise InvalidInputError.
    raise NotImplementedError


def test_legacy_or_stringified_format():
    # TODO: older format versions, or scores serialised as strings, are handled or refused.
    raise NotImplementedError
'''

DOC = '''# Compare two {title} runs

TODO: one paragraph: what {title} reports, and why a paired comparison helps.

## 1. Write the results to a file

```bash
# TODO: the exact {title} command that writes the file osel reads
```

## 2. Import each file

```bash
osel import {name} baseline.json -o a.json
osel import {name} current.json -o b.json
```

TODO: table of imported metrics and how the pairing key is built.

## 3. Compare

```bash
osel compare a.json b.json
```

## Limitations

TODO: what is refused (repeats, duplicates, unsupported versions) and why.
'''

FIXTURE_README = '''# {title} fixtures

TODO: for each file: {title} version, the exact command that produced it, and what was trimmed.
'''


def _module(name: str) -> str:
    mod = re.sub(r"[^0-9a-zA-Z]+", "_", name).strip("_").lower()
    if not mod or mod[0].isdigit():
        raise SystemExit(f"cannot make a Python module name from {name!r}")
    return mod


def _slug(name: str) -> str:
    return _module(name).replace("_", "-")


def plan(root: Path, name: str) -> dict[Path, str]:
    module = _module(name)
    cls = "".join(p.capitalize() for p in module.split("_"))
    title = name
    fmt = {"name": _slug(name), "module": module, "cls": cls, "title": title}
    return {
        root / "src" / "osel" / "importers" / f"{module}.py": MODULE.format(**fmt),
        root / "tests" / f"test_import_{module}.py": TEST.format(**fmt),
        root / "tests" / "fixtures" / module / "README.md": FIXTURE_README.format(**fmt),
        root / "docs" / f"howto-{_slug(name)}.md": DOC.format(**fmt),
    }


def _changelog(root: Path, name: str) -> tuple[Path, str] | None:
    path = root / "CHANGELOG.md"
    if not path.exists():
        return None
    text = path.read_text(encoding="utf-8")
    line = (
        f"- `osel import {_slug(name)} FILE` and `osel.import_{_module(name)}(...)`: "
        f"TODO describe ({name} importer).\n"
    )
    head = "## [Unreleased]\n"
    i = text.find(head)
    if i < 0:
        return None
    j = text.find("### Added\n", i)
    nxt = text.find("\n## [", i + len(head))
    if j < 0 or (0 <= nxt < j):
        text = text[: i + len(head)] + "\n### Added\n" + line + text[i + len(head):]
    else:
        k = j + len("### Added\n")
        text = text[:k] + line + text[k:]
    return path, text


def _conformance(root: Path, name: str) -> tuple[Path, str] | None:
    path = root / "tests" / "test_importer_conformance.py"
    if not path.exists():
        return None
    text = path.read_text(encoding="utf-8")
    if MARKER not in text:
        return None
    module = _module(name)
    case = (
        f"    # TODO enable once implemented (import import_{module} at the top):\n"
        f'    # Case("{_slug(name)}", import_{module}, FIX / "{module}" / "baseline.json",\n'
        f"    #      <writes a copy with one test duplicated>,\n"
        f"    #      <writes a copy with one hashed text field set to a given string>),\n"
    )
    return path, text.replace(MARKER, case + MARKER)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("name", help="tool name as used on the command line, e.g. ragas")
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    ap.add_argument("--dry-run", action="store_true", help="list files without writing")
    args = ap.parse_args(argv)
    root = Path(args.root)
    files = plan(root, args.name)
    existing = [p for p in files if p.exists()]
    if existing:
        print(f"refusing to overwrite: {', '.join(map(str, existing))}", file=sys.stderr)
        return 1
    edits = [e for e in (_changelog(root, args.name), _conformance(root, args.name)) if e]
    for path in [*files, *(p for p, _ in edits)]:
        print(("would write " if args.dry_run else "wrote ") + str(path.relative_to(root)))
    if args.dry_run:
        return 0
    for path, text in [*files.items(), *edits]:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
    module = _module(args.name)
    print(
        "\nNext steps (see docs/contributing-an-importer.md):\n"
        f"  1. add real {args.name} output files to tests/fixtures/{module}/\n"
        f"  2. implement src/osel/importers/{module}.py and un-skip its tests\n"
        f"  3. export import_{module} in src/osel/importers/__init__.py and osel/__init__.py\n"
        f"  4. add an `osel import {_slug(args.name)}` sub-command in src/osel/cli.py\n"
        "  5. enable its Case in tests/test_importer_conformance.py\n"
        f"  6. add docs/howto-{_slug(args.name)}.md to mkdocs.yml nav"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
