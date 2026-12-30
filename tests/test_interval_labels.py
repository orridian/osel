"""Every run summary says which method made its intervals, and its warnings match."""

from __future__ import annotations

import json
from pathlib import Path

import osel
from osel.cli import main
from osel.record import RunRecord, load_run, save_run
from osel.report import render_run, render_run_markdown, run_summary

TEXT = "CI: Wilson score interval for 0/1 metrics, bootstrap for others"
MARKDOWN = "CI: percentile bootstrap. For 0/1 metrics, osel run show prints a Wilson interval instead."
SAVED = "bootstrap intervals are unreliable below 30"


def _run(
    passed: int, n: int, *, graded: bool = False, exact: bool = True, confidence: float = 0.95
) -> RunRecord:
    """``n`` examples: the first ``passed`` are right, the others share one of two words (F1 of 2/3)."""
    metrics: list = (["exact_match"] if exact else []) + (["token_f1"] if graded else [])
    return osel.evaluate(
        [{"id": str(i), "input": "q", "reference": "a b"} for i in range(n)],
        metrics=metrics,
        predictions={str(i): "a b" if i < passed else "b" for i in range(n)},
        confidence=confidence,
    )


def _after_table(text: str) -> str:
    lines = text.splitlines()
    return lines[max(i for i, ln in enumerate(lines) if ln.startswith(("  exact_match", "  token_f1"))) + 1]


def test_the_two_reports_name_their_method() -> None:
    run = _run(36, 40)
    text, markdown = render_run(run), render_run_markdown(run)
    assert "[0.769, 0.960]" in text and _after_table(text) == f"  95% {TEXT}"
    assert "[0.8000, 0.9750]" in markdown and markdown.endswith(f" |\n\n95% {MARKDOWN}")


def test_no_pass_fail_metric() -> None:
    run = _run(20, 40, graded=True, exact=False)
    assert "Wilson" not in render_run(run)
    assert render_run_markdown(run).endswith(" |\n\n95% CI: percentile bootstrap.")


def test_confidence_level_of_the_run() -> None:
    run = _run(36, 40, confidence=0.9)
    assert _after_table(render_run(run)) == f"  90% {TEXT}" and "90% CI  " in render_run(run)
    assert f"\n90% {MARKDOWN}" in render_run_markdown(run) and "95%" not in render_run_markdown(run)
    half = _run(36, 40, confidence=0.975)
    assert f"  97.5% {TEXT}" in render_run(half) and "| 97.5% CI |" in render_run_markdown(half)


def test_small_mixed_run_words_each_warning_for_its_interval() -> None:
    run = _run(5, 8, graded=True)
    text = render_run(run)
    assert _after_table(text) == f"  95% {TEXT}"
    assert "- metric 'exact_match': only 8 scored examples, so the Wilson interval is wide" in text
    assert f"- metric 'token_f1': only 8 scored examples; {SAVED}" in text
    markdown = render_run_markdown(run)
    assert markdown.count(SAVED) == 2 and "Wilson interval is wide" not in markdown


def test_other_warnings_are_shown_as_saved() -> None:
    run = _run(5, 8)
    run.warnings = [f"metric 'other': only 8 scored examples; {SAVED}", "metric 'exact_match': only a note"]
    assert all(f"    - {w}" in render_run(run) for w in run.warnings)


def test_saved_files_and_json_are_unchanged(tmp_path: Path, capsys) -> None:
    run = _run(5, 8, graded=True)
    path = save_run(run, tmp_path / "run.json")
    before, summary = path.read_bytes(), json.dumps(run_summary(run))
    render_run(run)
    render_run_markdown(run)
    assert save_run(run, tmp_path / "again.json").read_bytes() == before
    assert json.dumps(run_summary(run)) == summary == json.dumps(run_summary(load_run(path)))
    assert [w for w in json.loads(before)["warnings"] if w.endswith(SAVED)] == run.warnings
    assert main(["run", "show", str(path), "--json"]) == 0
    out = capsys.readouterr().out
    assert out.count(SAVED) == 2 and "Wilson" not in out
    assert path.read_bytes() == before
