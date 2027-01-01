"""Keep the README's promptfoo example in sync with real CLI output."""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures" / "promptfoo"


def _run(cwd: Path, *args: str) -> str:
    result = subprocess.run(
        [sys.executable, "-m", "osel", *args],
        cwd=cwd,
        capture_output=True,
        encoding="utf-8",
        timeout=30,
        check=False,
    )
    assert result.returncode == 0, (args, result.stdout, result.stderr)
    return result.stdout


def _lines(text: str) -> list[str]:
    return [" ".join(line.split()) for line in text.splitlines() if line.strip()]


def test_readme_promptfoo_quickstart(tmp_path: Path) -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    block = re.search(r"Part of the output:\s*```text\n(.*?)\n```", readme, re.DOTALL)
    assert block is not None, "Missing README promptfoo output"
    documented = _lines(block.group(1))
    rows = [line for line in documented if line.startswith("pass ")]
    assert len(rows) == 1, "Expected one documented pass row"
    summaries = [line for line in documented if line.startswith("pass: ")]
    assert len(summaries) == 1, "Expected one documented pass summary"

    for name in ("results_baseline.json", "results_current.json"):
        shutil.copyfile(FIXTURES / name, tmp_path / name)

    _run(tmp_path, "import", "promptfoo", "results_baseline.json", "-o", "a.json")
    _run(tmp_path, "import", "promptfoo", "results_current.json", "-o", "b.json")
    actual = _lines(_run(tmp_path, "compare", "a.json", "b.json", "--paired-method", "auto"))
    for line in rows + summaries:
        assert line in actual, f"Documented output missing from compare: {line!r}"
