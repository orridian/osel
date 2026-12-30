"""`osel compare --format markdown` says the same as the text output and is safe to post."""

from __future__ import annotations

import pytest

from osel.compare import Comparison, compare_runs
from osel.record import RunRecord
from osel.report import render_comparison, render_comparison_markdown


def _run(run_id: str, scores: list[float | None], metric: str = "m", higher: bool = True) -> RunRecord:
    kept = [s for s in scores if s is not None]
    return RunRecord(
        schema_version=1, run_id=run_id, name=run_id, created_at="2026-12-20T00:00:00Z", osel_version="0.1.0",
        dataset={"path": "d.jsonl", "n_examples": len(scores), "identity": "id1"},
        metrics={metric: {"version": "1", "higher_is_better": higher}},
        statistics={"confidence": 0.95, "bootstrap_samples": 200, "seed": 0},
        aggregates={
            metric: {"mean": sum(kept) / len(kept), "n": len(kept), "n_errors": len(scores) - len(kept)}
        },
        examples=[
            {"id": str(i), "scores": {} if s is None else {metric: s}, "errors": []}
            for i, s in enumerate(scores)
        ],
        config={}, environment={}, warnings=[],
    )


def _cells(cmp: Comparison) -> list[str]:
    row = render_comparison_markdown(cmp).splitlines()[4]
    return [c.strip() for c in row.strip("|").split("|")]


def test_result_says_when_the_interval_includes_zero() -> None:
    cmp = compare_runs(_run("b", [1.0] * 20), _run("c", [1.0] * 19 + [0.0]), paired_method="auto")
    assert _cells(cmp)[-2:] == ["exact-binary", "DEGRADED (CI includes 0)"]
    clear = compare_runs(_run("b", [1.0] * 40), _run("c", [1.0] * 20 + [0.0] * 20), paired_method="auto")
    assert _cells(clear)[-1] == "DEGRADED"
    single = compare_runs(_run("b", [1.0]), _run("c", [0.0]))
    assert _cells(single)[-1] == "DEGRADED (CI not informative)"


def test_uses_the_shared_means_when_the_scored_sets_differ() -> None:
    base = _run("b", [1.0, 1.0, 0.0, 0.0, None, None])
    cur = _run("c", [1.0, 0.0, 0.0, 0.0, 1.0, 1.0])
    cmp = compare_runs(base, cur)
    assert _cells(cmp)[1:5] == ["0.5000", "0.2500", "-0.2500", "4"]
    out = render_comparison_markdown(cmp)
    assert "- m: failed examples 2 -> 0; compared on the 4 scored in both runs" in out
    assert "**Warnings**" in out and "the runs did not score the same examples" in out


@pytest.mark.parametrize(("higher", "flips"), [(True, "3 worse, 1 better"), (False, "1 worse, 3 better")])
def test_flips_follow_the_metric_direction(higher: bool, flips: str) -> None:
    base = _run("b", [1.0, 1.0, 1.0, 0.0, 0.0], higher=higher)
    cur = _run("c", [0.0, 0.0, 0.0, 1.0, 0.0], higher=higher)
    out = render_comparison_markdown(compare_runs(base, cur, paired_method="auto"))
    assert f"flips {flips}; McNemar" in out


def test_every_row_and_note_matches_the_text_output() -> None:
    base, cur = _run("b", [1.0, 1.0, 0.0, None]), _run("c", [0.0, 1.0, 1.0, 1.0])
    cmp = compare_runs(base, cur, paired_method="auto")
    text = render_comparison(cmp)
    metric, b_mean, c_mean, delta, n, ci, _, result = _cells(cmp)
    row = next(line for line in text.splitlines() if line.startswith("  m  "))
    assert row.split(maxsplit=5)[:5] == [metric, b_mean, c_mean, delta, n]
    assert ci in row and row.endswith(result)
    notes = [ln[2:] for ln in render_comparison_markdown(cmp).splitlines() if ln.startswith("- m: ")]
    assert len(notes) >= 2 and all(f"  {note}" in text for note in notes)


@pytest.mark.parametrize(
    ("name", "shown"),
    [
        ("exact_match", "exact_match"),
        ("a|b", "a&#124;b"),
        ("a\\|b", "a&#92;&#124;b"),
        ("a\nb", "a b"),
        ("[x](https://e.example)", "&#91;x&#93;(https:&#8203;//e.example)"),
        ("<img src=x>", "&#60;img src=x>"),
        ("@octocat #12", "@&#8203;octocat #&#8203;12"),
        ("www.e.example", "www&#8203;.e.example"),
        ("GH-1", "GH&#8203;-1"),
        ("CVE-2024-3094", "CVE&#8203;-2024-3094"),
        (
            "https://github.com/o/r/issues/1",
            "https:&#8203;//github&#8203;.com/o/r/issues&#8203;/1",
        ),
        ("$x^2$", "<span>$</span>x^2<span>$</span>"),
        (":smile:", ":&#8203;smile:"),
        ("> q", "&#8203;> q"),
        ("1. q", "&#8203;1. q"),
        ("a: b", "a: b"),
        ("_a_ **b** `c`", "&#95;a&#95; &#42;&#42;b&#42;&#42; &#96;c&#96;"),
        ("&#64;octocat", "&#38;#&#8203;64;octocat"),
        ("a\u202eb", "a b"),
    ],
)
def test_metric_names_stay_plain_text(name: str, shown: str) -> None:
    cmp = compare_runs(_run("b", [1.0, 0.0], name), _run("c", [1.0, 1.0], name), paired_method="auto")
    assert len(_cells(cmp)) == 8
    assert _cells(cmp)[0] == shown
    assert f"- {shown}: exact paired interval" in render_comparison_markdown(cmp)
