"""Install pins in examples/ and integrations/ must name the version in this repository."""

from __future__ import annotations

import re
from pathlib import Path

import osel

ROOT = Path(__file__).resolve().parents[1]
# "osel==0.1.0a8", "osel[extra]==0.1.0a8" and "orridian/osel/integrations/github-action@v0.1.0a8".
PIN = re.compile(r"(?:\bosel(?:\[[\w,-]+\])?\s*==\s*|osel/integrations/[\w-]+@v)(\d[\w.]*\w)")
SUFFIXES = {".cfg", ".ipynb", ".md", ".py", ".toml", ".txt", ".yaml", ".yml"}


def _pins(text: str) -> list[tuple[int, str]]:
    return [(n, m[1]) for n, line in enumerate(text.splitlines(), 1) for m in PIN.finditer(line)]


def test_pin_pattern_reads_each_kind_of_pin() -> None:
    text = (
        'pip install "osel==0.1.0a1".\n'
        "osel[lighteval] == 0.1.0a2\n"
        "uses: orridian/osel/integrations/github-action@v0.1.0a3\n"
    )
    assert _pins(text) == [(1, "0.1.0a1"), (2, "0.1.0a2"), (3, "0.1.0a3")]
    assert _pins("osel==<new-version>, needs osel 0.1.0a7 or newer, my-tool==1.0") == []


def test_example_and_integration_pins_match_the_package_version() -> None:
    found = [
        (f"{path.relative_to(ROOT).as_posix()}:{line}", version)
        for folder in ("examples", "integrations")
        for path in sorted((ROOT / folder).rglob("*"))
        if path.is_file() and path.suffix in SUFFIXES
        for line, version in _pins(path.read_text(encoding="utf-8"))
    ]
    assert {place.split("/")[0] for place, _ in found} == {"examples", "integrations"}
    old = [f"{place} pins {version}" for place, version in found if version != osel.__version__]
    assert not old, f"these pins should be {osel.__version__}: {old}"
