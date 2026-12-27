"""``osel demo`` must work with no files and must not say anything its own numbers contradict."""

from __future__ import annotations

from pathlib import Path

import pytest

from osel.cli import main
from osel.demo import demo_comparison, demo_scores, render_demo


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


def test_each_verdict_stands_under_its_own_numbers() -> None:
    first, second = render_demo().split("2. A cheaper model")
    assert "flips 10 worse, 13 better; McNemar exact p = 0.6776" in first
    assert "IMPROVED (CI includes 0)" in first
    assert "Can't tell. 13 questions got better, but 10 got worse. Luck alone often does that." in first
    assert "means the score went up, but the true change could be zero or a drop." in first
    assert "flips 18 worse, 4 better; McNemar exact p = 0.004344" in second
    assert "DEGRADED" in second
    assert ("Yes, the evidence says so. 18 questions got worse and only 4 got better. "
            "Luck alone rarely does that.") in second
