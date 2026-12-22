"""Self-contained HTML comparison report (`osel compare A B --html FILE`)."""

from __future__ import annotations

import json
import re
import shutil
from html.parser import HTMLParser
from pathlib import Path

import pytest

import osel
from osel.cli import main
from osel.compare import compare_runs
from osel.record import RunRecord, save_run
from osel.report import render_comparison
from osel.report_html import MAX_OUTPUT_CHARS, render_comparison_html

EVIL = [
    "<script>alert(1)</script>",
    "\"><img src=x onerror=alert(1)>",
    "' onmouseover='alert(1)",
    "</title></style><b>&amp;",
]
VOID = {"meta", "br", "img", "link", "input", "hr"}


class Page(HTMLParser):
    """Collects tags and text, and fails on unbalanced markup."""

    def __init__(self, text: str) -> None:
        super().__init__(convert_charrefs=True)
        self.tags: list[tuple[str, dict[str, str | None]]] = []
        self.rows: list[list[str]] = []
        self.words: list[str] = []
        self.stack: list[str] = []
        self.feed(text)
        self.close()
        assert self.stack == []

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))
        if tag not in VOID:
            self.stack.append(tag)
        if tag == "tr":
            self.rows.append([])
        if tag in ("td", "th"):
            self.rows[-1].append("")

    def handle_endtag(self, tag):
        assert self.stack.pop() == tag

    def handle_data(self, data):
        if "style" in self.stack:
            return
        self.words.append(data)
        if self.rows and ("td" in self.stack or "th" in self.stack):
            self.rows[-1][-1] += data

    @property
    def text(self) -> str:
        return " ".join(" ".join(self.words).split())

    def row(self, first: str) -> list[str]:
        return next(r for r in self.rows if r and r[0] == first)


def make(name: str, scores: list[dict], *, lower: tuple[str, ...] = (), **example) -> RunRecord:
    """Run record with the given per-example scores ({} = failed) and matching aggregates."""
    names = list(dict.fromkeys(m for s in scores for m in s))
    values = {m: [s[m] for s in scores if m in s] for m in names}
    return RunRecord(
        run_id=f"id-{name}", created_at="2026-12-22T00:00:00Z", name=name, osel_version="0",
        config={"secret_note": "CONFIG-TEXT"},
        dataset={"path": "C:\\Users\\someone\\data.jsonl", "identity": "sha256:abc",
                 "n_examples": len(scores)},
        metrics={m: {"version": "1", "higher_is_better": m not in lower} for m in names},
        environment={}, statistics={"confidence": 0.95, "bootstrap_samples": 200, "seed": 0},
        aggregates={
            m: {"n": len(v), "n_errors": len(scores) - len(v), "mean": sum(v) / len(v)}
            for m, v in values.items()
        },
        examples=[
            {"id": f"q{i}", "scores": s, "errors": [], **example} for i, s in enumerate(scores)
        ],
    )


def binary(name: str, bits: str, **kw) -> RunRecord:
    return make(name, [{"acc": float(b)} for b in bits], **kw)


def render(a: RunRecord, b: RunRecord, *, method: str = "auto", **kw) -> tuple[str, Page, object]:
    cmp = compare_runs(a, b, paired_method=method)
    text = render_comparison_html(cmp, a, b, **kw)
    return text, Page(text), cmp


def test_values_and_verdict_agree_with_text_output() -> None:
    a = make("a", [{"acc": float(i % 3 > 0), "f1": i / 40} for i in range(40)])
    b = make("b", [{"acc": float(i % 4 > 0), "f1": min(1, i / 40 + 0.1 + i % 2 / 50)} for i in range(40)])
    for method in ("auto", "bootstrap"):
        _, page, cmp = render(a, b, method=method)
        lines = render_comparison(cmp).splitlines()
        for mc in cmp.metrics:
            line = next(ln for ln in lines if ln.startswith(f"  {mc.metric} "))
            _, base, cur, delta, ci, n, p, flips, how, result = page.row(mc.metric)
            assert line.split()[1:5] == [base, cur, delta, n]
            assert ci in line and line.endswith(f"  {result}")
            if mc.paired_method == "exact-binary":
                extra = next(ln for ln in lines if ln.startswith(f"  {mc.metric}: exact"))
                assert flips in extra and extra.endswith(f"p = {p}") and "Newcombe" in how
            else:
                assert (p, flips, how) == ("n/a", "n/a", "bootstrap")
        for w in cmp.warnings:
            assert " ".join(w.split()) in page.text
    assert cmp.to_dict() == compare_runs(a, b, paired_method="bootstrap").to_dict()  # not modified


def test_inconclusive_is_not_presented_as_no_difference() -> None:
    text, page, cmp = render(binary("a", "1" * 30 + "0" * 10), binary("b", "1" * 28 + "0" * 12))
    assert cmp.metrics[0].ci_excludes_zero is False
    assert page.row("acc")[-1] == "DEGRADED (CI includes 0)"
    assert "not evidence that the two runs perform the same" in page.text
    assert "no difference" not in text.lower() and 'class="worse"' not in text


def test_conclusive_result_and_equal_means() -> None:
    text, page, _ = render(binary("a", "1" * 40), binary("b", "1" * 20 + "0" * 20))
    assert page.row("acc")[-1] == "DEGRADED"
    assert "The interval excludes 0." in page.text and 'class="worse"' in text
    _, page, _ = render(binary("a", "10" * 20), binary("b", "01" * 20))
    assert page.row("acc")[-1] == "UNCHANGED"
    assert "not evidence that the two runs perform the same" in page.text


def test_uninformative_interval() -> None:
    _, page, _ = render(binary("a", "1"), binary("b", "0"))
    assert page.row("acc")[-1] == "DEGRADED (CI not informative)"
    assert "only 1 paired example" in page.text


def test_flips_and_changes_respect_lower_is_better() -> None:
    a, b = binary("a", "1110" * 10, lower=("acc",)), binary("b", "0010" * 10, lower=("acc",))
    _, page, _ = render(a, b)
    assert page.row("acc")[7] == "0 worse, 20 better"
    assert page.row("q0") == ["q0", "acc", "1", "0", "better"]


def test_failed_examples_are_reported() -> None:
    a = make("a", [{"acc": 1.0}, {"acc": 0.0}, {"acc": 1.0}, {"acc": 0.0}])
    b = make("b", [{"acc": 1.0}, {}, {"acc": 1.0}, {"acc": 0.0}])
    _, page, _ = render(a, b)
    assert page.row("q1") == ["q1", "acc", "0", "not scored", "scored in one run only"]
    assert "Failed examples 0 -> 1 (scored 4 -> 3" in page.text
    assert "3 examples scored in both runs" in page.text


@pytest.mark.parametrize("evil", EVIL)
def test_all_user_text_is_escaped(evil: str) -> None:
    def run(name: str, score: float) -> RunRecord:
        rec = make(name + evil, [{evil: score}, {evil: 1.0}], prediction=evil)
        rec.examples[0]["id"] = evil
        rec.examples[0]["errors"] = [{"stage": evil, "type": evil, "message": evil}]
        rec.dataset.update(path=evil, identity=evil, n_examples=evil)
        rec.created_at = rec.osel_version = evil
        rec.warnings = [evil]
        return rec

    a, b = run("a", 1.0), run("b", 0.0)
    b.metrics["new" + evil] = {}
    a.metrics["gone" + evil] = {}
    clean_a, clean_b = make("a", [{"m": 1.0}, {"m": 1.0}]), make("b", [{"m": 0.0}, {"m": 1.0}])
    allowed = {t for t, _ in render(clean_a, clean_b, include_outputs=True)[1].tags} | {"p", "pre", "div"}
    text, page, _ = render(a, b, include_outputs=True)
    assert evil not in text
    assert {t for t, _ in page.tags} <= allowed
    names = {name for _, attrs in page.tags for name in attrs}
    assert not {n for n in names if n.startswith("on") or n in ("src", "style")}
    assert page.words.count(evil) >= 6  # shown as text, not dropped

    b.dataset["identity"] = "other"
    cmp = compare_runs(a, b, allow_incompatible=True)
    text = render_comparison_html(cmp, a, b)
    assert evil not in text and {t for t, _ in Page(text).tags} <= allowed


def test_unwritable_characters_are_replaced(tmp_path: Path) -> None:
    text, _, _ = render(binary("a\x00\ud800", "10"), binary("b", "11"))
    (tmp_path / "r.html").write_text(text, encoding="utf-8")
    assert "\x00" not in text


def test_self_contained() -> None:
    text, page, _ = render(binary("a", "10"), binary("b", "11"))
    tags = {t for t, _ in page.tags}
    assert not tags & {"script", "link", "img", "iframe", "object", "form"}
    assert not re.search(r"url\(|@import|\ssrc=", text)
    assert "prefers-color-scheme: dark" in text and "@media print" in text
    assert any(a.get("name") == "viewport" for t, a in page.tags if t == "meta")


def test_cap_states_total_and_lists_worse_first() -> None:
    a, b = binary("a", "0" * 5 + "1" * 7), binary("b", "1" * 5 + "0" * 7)
    _, page, _ = render(a, b, max_examples=8)
    assert "Showing 8 of 12 changed examples" in page.text
    listed = [r for r in page.rows if re.fullmatch(r"q\d+", r[0])]
    assert [r[-1] for r in listed] == ["worse"] * 7 + ["better"]
    _, page, _ = render(a, b, max_examples=0)
    assert "Showing 0 of 12 changed examples" in page.text
    assert "No example has a different score" in render(a, a)[1].text


def test_sensitive_text_needs_opt_in() -> None:
    a, b = binary("a", "11", prediction="OUTPUT-TEXT"), binary("b", "01", prediction="x" * 5000)
    b.examples[0]["errors"] = [{"stage": "score", "type": "ValueError", "message": "ERROR-TEXT"}]
    text, page, _ = render(a, b)
    for private in ("OUTPUT-TEXT", "xxxx", "ERROR-TEXT", "someone", "CONFIG-TEXT"):
        assert private not in text
    assert "left out because reports get shared" in page.text
    text, page, _ = render(a, b, include_outputs=True)
    assert text.count("OUTPUT-TEXT") == 1  # only the example that changed
    assert "ERROR-TEXT" in text and "x" * (MAX_OUTPUT_CHARS + 1) not in text
    assert "first 2000 of 5000 characters" in page.text
    assert "someone" not in text and "CONFIG-TEXT" not in text


def test_incompatible_runs() -> None:
    a, b = binary("a", "10"), binary("b", "11")
    b.dataset["identity"] = "sha256:other"
    cmp = compare_runs(a, b, allow_incompatible=True)
    page = Page(render_comparison_html(cmp, a, b))
    assert "INCOMPATIBLE" in page.text and cmp.issues[0] in page.text
    assert page.row("acc")[4:] == ["n/a", "0", "n/a", "n/a", "n/a", "IMPROVED"]
    assert "examples cannot be paired" in page.text


def test_rejects_other_runs_and_negative_cap() -> None:
    a, b = binary("a", "10"), binary("b", "11")
    cmp = compare_runs(a, b)
    with pytest.raises(ValueError, match="not made from"):
        render_comparison_html(cmp, b, a)
    with pytest.raises(ValueError, match="0 or more"):
        render_comparison_html(cmp, a, b, max_examples=-1)


def test_cli_writes_file_and_keeps_stdout(tmp_path: Path, examples_dir: Path, capsys, monkeypatch) -> None:
    qs = tmp_path / "qs"
    shutil.copytree(examples_dir / "quickstart", qs)
    monkeypatch.chdir(qs)
    for cfg, out in (("config.yaml", "a.json"), ("config_v2.yaml", "b.json")):
        save_run(osel.run_evaluation(osel.load_config(cfg)), out)
    for extra in ([], ["--json"]):
        assert main(["compare", "a.json", "b.json", *extra]) == 0
        plain = capsys.readouterr().out
        assert main(["compare", "a.json", "b.json", *extra, "--html", "r.html"]) == 0
        got = capsys.readouterr()
        assert got.out == plain and "HTML report written to r.html" in got.err
    assert json.loads(plain)["metrics"]
    page = Page(Path("r.html").read_text(encoding="utf-8"))
    assert "capitals-v1 -> capitals-v2" in page.text
    assert page.row("exact_match")[1:4] == ["0.8000", "0.6000", "-0.2000"]


@pytest.mark.parametrize(
    ("argv", "message"),
    [
        (["--html-include-outputs"], "need --html"),
        (["--html-max-examples", "0"], "need --html"),
        (["--html", "r.html", "--html-max-examples", "-1"], "0 or more"),
        (["--html", "missing-dir/r.html"], "cannot write HTML report"),
    ],
)
def test_cli_invalid_input_exits_2(argv, message, tmp_path: Path, capsys, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    save_run(binary("a", "10"), "a.json")
    save_run(binary("b", "11"), "b.json")
    assert main(["compare", "a.json", "b.json", *argv]) == 2
    got = capsys.readouterr()
    assert message in got.err and got.out == ""
    assert not Path("r.html").exists()
