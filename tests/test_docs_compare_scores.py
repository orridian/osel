"""Keep docs/compare-scores.md and docs/is-my-prompt-better.md in sync with real output."""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path

from osel.stats import mcnemar_exact, newcombe_paired_interval

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "compare-scores"


def _blocks(page: str, language: str) -> list[str]:
    text = (ROOT / "docs" / page).read_text(encoding="utf-8")
    return re.findall(rf"^```{language}\n(.*?)^```$", text, re.MULTILINE | re.DOTALL)


def _run(cwd: Path, *args: str) -> str:
    done = subprocess.run(
        [sys.executable, *args], cwd=cwd, capture_output=True, encoding="utf-8", timeout=60, check=False
    )
    assert done.returncode == 0, done.stderr
    return done.stdout


def test_script_and_outputs_on_the_page_are_real(tmp_path: Path) -> None:
    cwd = tmp_path / "scores"
    shutil.copytree(EXAMPLE, cwd)
    (script,) = _blocks("compare-scores.md", "python")
    assert script == (EXAMPLE / "compare_scores.py").read_text(encoding="utf-8")
    head, pass_fail, graded = _blocks("compare-scores.md", "text")
    assert (EXAMPLE / "old.csv").read_text(encoding="utf-8").startswith(head)

    assert graded.rstrip() in _run(cwd, "compare_scores.py", "old_judge.csv", "new_judge.csv")
    assert pass_fail.rstrip() in _run(cwd, "compare_scores.py", "old.csv", "new.csv")
    page = (ROOT / "docs" / "compare-scores.md").read_text(encoding="utf-8")
    power = _run(cwd, "-m", "osel", "power", "--from-runs", "old_run.json", "new_run.json")
    assert all(line in page for line in power.splitlines())


def test_totals_page_tables() -> None:
    page = (ROOT / "docs" / "is-my-prompt-better.md").read_text(encoding="utf-8")
    for worse, better in [(0, 4), (1, 5), (3, 7), (6, 10)]:
        iv = newcombe_paired_interval(38 - worse, worse, better, 12 - better)
        interval = f"{100 * iv.low:+.1f} to {100 * iv.high:+.1f} points"
        assert f"| {better} | {worse} | 38 to 42 | {interval} | {mcnemar_exact(worse, better):.3f} |" in page
        assert iv.low < 0 < iv.high
    for flips in (6, 8, 10, 15, 20, 30):
        better = next(b for b in range((flips + 1) // 2, flips + 1) if mcnemar_exact(flips - b, b) < 0.05)
        p = mcnemar_exact(flips - better, better)
        assert f"| {flips} | {better} | {flips - better} | {p:.3f} |" in page
    assert mcnemar_exact(0, 5) > 0.05
