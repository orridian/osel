"""Running research/power-table/build_table.py again must keep the committed page's title and text.

Computing every gap takes minutes, so this test reads the gaps back from the committed CSV. The CSV
rounds them to 2 decimals, so rows with gap values are left out of the comparison.
"""

from __future__ import annotations

import csv
import importlib.util
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _text_without_table_rows(path: Path) -> list[str]:
    return [line for line in path.read_text(encoding="utf-8").splitlines() if not line.startswith("| ")]


def test_rebuild_keeps_title_block_and_text(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    script = ROOT / "research" / "power-table" / "build_table.py"
    spec = importlib.util.spec_from_file_location("build_table", script)
    assert spec and spec.loader
    build = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build)
    committed_doc, committed_csv = build.OUT_DOC, build.OUT_CSV

    observed = build.observed_disagreement(build.AUDIT_PAIRS)
    gaps: dict[tuple[int, float], float] = {}
    with committed_csv.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            n = int(row["n"])
            for rate in build.RATES:
                gaps[n, rate] = float(row[f"mdd_pts_at_{100 * rate:.0f}pct"]) / 100
            if row["audit_key"]:
                gaps[n, observed[row["audit_key"]][0]] = float(row["mdd_pts_at_observed"]) / 100

    monkeypatch.setattr(build, "mdd", gaps.__getitem__)
    # A module loaded by path cannot be pickled for worker processes, so use threads here.
    monkeypatch.setattr(build, "ProcessPoolExecutor", ThreadPoolExecutor)
    monkeypatch.setattr(build, "OUT_DOC", tmp_path / "page.md")
    monkeypatch.setattr(build, "OUT_CSV", tmp_path / "power.csv")
    monkeypatch.setattr("sys.argv", ["build_table.py"])
    build.main()

    rebuilt = _text_without_table_rows(build.OUT_DOC)
    assert rebuilt[0] == "---"
    assert rebuilt == _text_without_table_rows(committed_doc)
    assert build.OUT_CSV.read_text(encoding="utf-8") == committed_csv.read_text(encoding="utf-8")
