"""``osel demo`` must work with no files and must not say anything its own numbers contradict."""

from __future__ import annotations

from pathlib import Path

import pytest

from osel.cli import main
from osel.demo import demo_comparison, demo_scores


def test_demo_needs_no_files_and_leaves_none(capsys, tmp_path: Path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    assert main(["demo"]) == 0
    out = capsys.readouterr().out
    assert "72% -> 75%" in out and "72% -> 58%" in out
    assert "The scores are made up" in out
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize(
    ("better", "worse", "new_correct", "resolved"), [(13, 10, 75, False), (4, 18, 58, True)]
)
def test_demo_words_match_the_statistics(better: int, worse: int, new_correct: int, resolved: bool) -> None:
    old, new = demo_scores(better, worse)
    assert (len(old), sum(old), sum(new)) == (100, 72, new_correct)
    metric = demo_comparison(better, worse).to_dict()["metrics"][0]
    low, high = metric["paired_ci_low"], metric["paired_ci_high"]
    assert (low > 0 or high < 0) is resolved


def test_demo_shows_both_verdicts(capsys) -> None:
    main(["demo"])
    out = capsys.readouterr().out
    assert "flips 10 worse, 13 better" in out
    assert "flips 18 worse, 4 better" in out
    assert "DEGRADED" in out
