"""Self-contained HTML comparison report (`osel compare A B --html FILE`)."""

from __future__ import annotations

import json
import math
import os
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
    assert "no difference" not in text.lower() and "word worse" not in text


def test_conclusive_result_and_equal_means() -> None:
    text, page, _ = render(binary("a", "1" * 40), binary("b", "1" * 20 + "0" * 20))
    assert page.row("acc")[-1] == "DEGRADED"
    assert "The interval excludes 0." in page.text and 'class="word worse"' in text
    _, page, _ = render(binary("a", "10" * 20), binary("b", "01" * 20))
    assert page.row("acc")[-1] == "UNCHANGED"
    assert "not evidence that the two runs perform the same" in page.text


def test_uninformative_interval() -> None:
    _, page, _ = render(binary("a", "1"), binary("b", "0"))
    assert page.row("acc")[-1] == "DEGRADED (CI not informative)"
    assert "only 1 paired example" in page.text


def test_flips_and_changes_respect_lower_is_better() -> None:
    a, b = binary("a", "1110" * 10, lower=("acc",)), binary("b", "0010" * 10, lower=("acc",))
    _, page, cmp = render(a, b)
    assert page.row("acc")[7] == "0 worse, 20 better"
    assert_same_as_text(page, cmp)
    assert page.row("q0") == ["q0", "acc", "1", "0", "better"]


def partial(name: str, scores: list[float | None]) -> RunRecord:
    return make(name, [{} if s is None else {"acc": s} for s in scores])


def assert_same_as_text(page: Page, cmp) -> None:
    """Every row and its failed-examples note say what `osel compare` prints."""
    lines = render_comparison(cmp).splitlines()
    for mc in cmp.metrics:
        row = page.row(mc.metric)
        line = next(ln for ln in lines if ln.startswith(f"  {mc.metric} "))
        assert line.split()[1:5] == [row[1], row[2], row[3], row[5]]
        assert row[4] in line and line.endswith(f"  {row[-1]}")
        for note in (ln.strip() for ln in lines if ln.startswith(f"  {mc.metric}: ")):
            if "failed examples" in note:
                assert note.split(": ", 1)[1].removeprefix("failed examples") in page.text
            elif "effect size" in note:
                assert note.split(": ", 1)[1] in page.text
            else:
                assert f"flips {row[7]}; " in note and note.endswith(f"p = {row[6]}")


def test_different_scored_sets_show_the_shared_means() -> None:
    """The runs' own means fall by 0.125 while the shared examples rise by 0.25."""
    a = partial("a", [0.0] * 30 + [1.0] * 30 + [None] * 60)
    b = partial("b", [1.0] * 15 + [0.0] * 15 + [1.0] * 30 + [0.0] * 60)
    text, page, cmp = render(a, b)
    assert cmp.metrics[0].scored_sets_differ
    row = page.row("acc")
    assert row[1:6] == ["0.5000", "0.7500", "+0.2500", "[0.1324, 0.3566]", "60"]
    assert (row[7], row[-1]) == ("0 worse, 15 better", "IMPROVED")
    assert 'class="word better"' in text and "word worse" not in text
    assert (
        "Failed examples 60 -> 0; compared on the 60 scored in both runs "
        "(each run's own mean: 0.5000 over 60 -> 0.3750 over 120)."
    ) in page.text
    assert "do not match" not in page.text
    assert_same_as_text(page, cmp)


def test_equal_counts_of_different_examples_are_explained() -> None:
    a = partial("a", [1.0, 0.0, 1.0, None])
    b = partial("b", [None, 0.0, 1.0, 1.0])
    _, page, cmp = render(a, b)
    assert page.row("acc")[1:4] == ["0.5000", "0.5000", "+0.0000"]
    assert "Failed examples 1 -> 1; compared on the 2 scored in both runs" in page.text
    assert_same_as_text(page, cmp)


@pytest.mark.parametrize("method", ["auto", "bootstrap"])
def test_nothing_shared_is_unknown(method: str) -> None:
    a, b = partial("a", [1.0] * 20 + [None] * 20), partial("b", [None] * 20 + [0.0] * 20)
    text, page, cmp = render(a, b, method=method)
    row = page.row("acc")
    assert row[1:] == ["1.0000", "0.0000", "n/a", "n/a", "0", "n/a", "n/a", "n/a", "UNKNOWN"]
    assert "word better" not in text and "word worse" not in text
    assert "No example was scored in both runs, so the metric cannot be compared." in page.text
    assert "each run's own mean: 1.0000 over 20 -> 0.0000 over 20" in page.text
    assert_same_as_text(page, cmp)


def test_edited_run_file_is_not_conclusive() -> None:
    """The only way delta and the paired evidence can still disagree: stored means that are wrong."""
    a, b = binary("a", "0" * 20 + "1" * 20), binary("b", "1" * 40)
    a.aggregates["acc"]["mean"] = 1.5
    text, page, cmp = render(a, b)
    assert cmp.metrics[0].direction == "degraded" and cmp.metrics[0].ci_excludes_zero is True
    assert page.row("acc")[-1] == "DEGRADED (stored means do not match scores)"
    assert "word worse" not in text and "word better" not in text
    assert "give a delta of -0.5000, but the per-example scores in the same files give +0.5000" in page.text
    assert "The interval excludes 0." not in page.text


def test_rounding_noise_is_not_a_mismatch() -> None:
    a, b = make("a", [{"m": 1e9}] * 40), make("b", [{"m": 1e9 + 1}] * 40)
    a.aggregates["m"]["mean"] = math.nextafter(1e9, 0)  # the last digit of a large mean
    _, page, cmp = render(a, b, method="bootstrap")
    assert abs(cmp.metrics[0].delta - cmp.metrics[0].paired_mean_diff) > 1e-9
    assert page.row("m")[-1] == "IMPROVED" and "do not match" not in page.text


def test_unchanged_despite_rounding_noise() -> None:
    a, b = make("a", [{"m": 0.3}] * 10), make("b", [{"m": 0.1 + 0.2}] * 10)
    _, page, _ = render(a, b, method="bootstrap")
    assert page.row("m")[-1] == "UNCHANGED" and "do not match" not in page.text


def test_failed_examples_are_reported() -> None:
    a = make("a", [{"acc": 1.0}, {"acc": 0.0}, {"acc": 1.0}, {"acc": 0.0}])
    b = make("b", [{"acc": 1.0}, {}, {"acc": 1.0}, {"acc": 0.0}])
    _, page, cmp = render(a, b)
    assert page.row("q1") == ["q1", "acc", "0", "not scored", "scored in one run only"]
    assert "Failed examples 0 -> 1; compared on the 3 scored in both runs" in page.text
    assert_same_as_text(page, cmp)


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


def test_bidi_and_c1_characters_cannot_disturb_the_page() -> None:
    bad = "".join(map(chr, [*range(0x7F, 0xA0), *range(0x202A, 0x202F), *range(0x2066, 0x206A)]))
    a, b = binary("a" + bad, "10"), binary("b" + bad, "11")
    a.metrics["gone" + bad] = {}
    b.metrics["new" + bad] = {}
    a.warnings = [bad]
    text, page, _ = render(a, b)
    assert not set(bad) & set(text)
    assert "\ufffd" in text
    # Right-to-left names keep their letters but are isolated from the text around them.
    name = "\u05d0\u05d1"
    a, b = make(name, [{name: 1.0}]), make("b", [{name: 0.0}])
    a.metrics["g" + name] = b.metrics["n" + name] = {}
    text, _, _ = render(a, b)
    assert f"<h1>Comparison: <bdi>{name}</bdi> -&gt; <bdi>b</bdi></h1>" in text
    assert f"<strong><bdi>{name}</bdi></strong>" in text
    assert f"<bdi>g{name}</bdi>" in text and f"<bdi>n{name}</bdi>" in text


@pytest.mark.parametrize(
    ("confidence", "label"),
    [(0.95, "95%"), (0.9, "90%"), (0.975, "97.5%"), (0.999, "99.9%"), (0.99999, "99.999%")],
)
def test_confidence_is_not_rounded(confidence: float, label: str) -> None:
    a, b = binary("a", "10" * 5), binary("b", "11" * 5)
    cmp = compare_runs(a, b, confidence=confidence, paired_method="auto")
    page = Page(render_comparison_html(cmp, a, b))
    assert page.rows[0][4] == f"paired {label} CI"


def test_run_level_facts_stay_on_their_own_side() -> None:
    a, b = binary("a", "10"), binary("b", "11")
    a.examples[0]["errors"] = [{"stage": "score", "type": "E", "message": "m"}]
    a.warnings, b.warnings = ["warned-in-baseline"], ["warned-in-current"]
    _, page, _ = render(a, b)
    assert page.row("examples with errors")[1:] == ["1", "0"]
    assert page.row("run ID")[1:] == ["id-a", "id-b"]
    assert "Baseline run warned-in-baseline Current run warned-in-current" in page.text


def test_content_security_policy() -> None:
    """Exact policy: nothing may load, and the inline stylesheet must still apply."""
    _, page, _ = render(binary("a", "10"), binary("b", "11"))
    policies = [a["content"] for _, a in page.tags if a.get("http-equiv") == "Content-Security-Policy"]
    assert policies == [
        "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"
    ]
    assert [t for t, _ in page.tags].count("style") == 1


def test_numbers_and_headings_never_break_inside_a_token() -> None:
    long = "m" * 300
    a = make("a" * 300, [{long: float(i % 3 > 0)} for i in range(40)])
    b = make("b" * 300, [{long: float(i % 4 > 0)} for i in range(40)])
    text, _, _ = render(a, b)
    css = text[text.index("<style>") : text.index("</style>")]
    general = css[: css.index("@media screen and (max-width")]  # outside any width or print query
    for rule in (
        ".num, .word { overflow-wrap:normal; }",
        ".num span { white-space:nowrap; }",
        "thead th { color:var(--muted); font-size:.85em; white-space:nowrap; }",
        "tbody th, .name { min-width:8em; }",
    ):
        assert rule in general
    assert "overflow-wrap:anywhere" in general  # inherited by names
    assert css.count("overflow-wrap") == 2 and css.count("white-space") == 3  # nothing overrides them
    assert "(max-width: 60rem)" in css  # the ten-column table needs about 930 px
    # Every word of a numeric cell is in its own unbreakable span; user text never is.
    cells = re.findall(r'<td role="cell" class="num"[^>]*>(.*?)</td>', text)
    assert cells and all(re.fullmatch(r"(<span>[^\s<]+</span> ?)+", c) for c in cells)
    assert not re.search(r"<span>[^<]*(mmm|aaa|bbb)", text)
    assert re.search(r"<span>\[-?\d\.\d{4},</span> <span>-?\d\.\d{4}\]</span>", text)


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


def test_long_error_messages_are_cut() -> None:
    a, b = binary("a", "1"), binary("b", "0")
    b.examples[0]["errors"] = [{"stage": "score", "type": "E", "message": "y" * 5000}]
    text, page, _ = render(a, b, include_outputs=True)
    assert "y" * 1900 in text and "y" * (MAX_OUTPUT_CHARS + 1) not in text
    assert f"first 2000 of {5000 + len('error [score] E: ')} characters" in page.text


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


def test_cli_refuses_to_overwrite_an_input_run(tmp_path: Path, capsys, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    save_run(binary("a", "10"), "a.json")
    save_run(binary("b", "11"), "b.json")
    save_run(binary("a", "10"), "st/id-a.json")
    save_run(binary("b", "11"), "st/id-b.json")
    os.link("a.json", "linked.html")
    before = {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    files, store = ["compare", "a.json", "b.json"], ["--store", "st", "compare", "id-a", "id-b"]
    cases = [(files, t) for t in ("a.json", "b.json", "./b.json", str(tmp_path / "a.json"), "linked.html")]
    cases += [(store, "st/id-a.json"), (store, "st/id-b.json")]
    if Path("A.JSON").exists():  # case-insensitive file system
        cases += [(files, "./A.JSON"), (store, "ST/ID-B.JSON")]
    for argv, target in cases:
        assert main([*argv, "--html", target]) == 2, target
        got = capsys.readouterr()
        assert "refusing to write --html" in got.err and got.out == ""
    assert {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()} == before


def test_cli_refuses_a_target_that_is_not_a_regular_file(tmp_path: Path, capsys, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    save_run(binary("a", "10"), "a.json")
    save_run(binary("b", "11"), "b.json")
    targets = [os.devnull, str(tmp_path), ""] + (["nul", "CON", "COM1"] if os.name == "nt" else [])
    for target in targets:
        assert main(["compare", "a.json", "b.json", "--html", target]) == 2, target
        got = capsys.readouterr()
        assert "not a regular file" in got.err and "internal error" not in got.err and got.out == ""
    assert sorted(p.name for p in tmp_path.iterdir()) == ["a.json", "b.json"]


def test_cli_failed_write_keeps_the_old_report(tmp_path: Path, capsys, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    save_run(binary("a", "10"), "a.json")
    save_run(binary("b", "11"), "b.json")
    argv = ["compare", "a.json", "b.json", "--html", "r.html"]
    Path("r.html").write_text("old", encoding="utf-8")

    def fail(self, target):
        raise PermissionError(13, "denied")

    with monkeypatch.context() as m:
        m.setattr(Path, "replace", fail)
        assert main(argv) == 2
    assert "cannot write HTML report" in capsys.readouterr().err
    assert Path("r.html").read_text(encoding="utf-8") == "old"
    assert main(argv) == 0
    assert Path("r.html").read_text(encoding="utf-8").endswith("</html>\n")
    assert sorted(p.name for p in tmp_path.iterdir()) == ["a.json", "b.json", "r.html"]
