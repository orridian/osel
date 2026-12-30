"""docs/compare-files.md: the page must agree with ``osel import`` followed by ``osel compare``.

The tests run docs/javascripts/compare-files.js (with paired-calculator.js) in Node and are skipped
when Node is not installed, except in CI (the CI environment variable is set), where they fail instead.
The static checks on the page and script always run.
"""

from __future__ import annotations

import base64
import json
import os
import random
import re
import shlex
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

from osel.cli import main
from osel.compare import compare_runs
from osel.errors import IncompatibleRunsError, InvalidInputError
from osel.importers import import_promptfoo, import_scores
from osel.record import RunRecord

ROOT = Path(__file__).resolve().parent.parent
CALCULATOR = ROOT / "docs" / "javascripts" / "paired-calculator.js"
SCRIPT = ROOT / "docs" / "javascripts" / "compare-files.js"
PAGE = ROOT / "docs" / "compare-files.md"
FIXTURES = ROOT / "tests" / "fixtures" / "promptfoo"
NODE = shutil.which("node")

needs_node = pytest.mark.skipif(NODE is None and not os.environ.get("CI"), reason="Node is not installed")

# Each request is {a, b, options}; a file is {name, data (base64), column}.
RUNNER = """
const fs = require("fs");
globalThis.OSELPaired = require(process.argv[1]);
const api = require(process.argv[2]);
const decode = (f) => Object.assign({}, f, { bytes: new Uint8Array(Buffer.from(f.data, "base64")) });
const calls = JSON.parse(fs.readFileSync(0, "utf8"));
process.stdout.write(JSON.stringify(calls.map(({ a, b, options }) => {
  try { return api.compareFiles(decode(a), decode(b), options || {}); }
  catch (e) { if (e.name !== "InputError") throw e; return { error: e.message }; }
})));
"""


def _node(program: str, data: Any) -> Any:
    assert NODE is not None, "Node is required to run these tests in CI"
    done = subprocess.run(
        [NODE, "-e", program, str(CALCULATOR), str(SCRIPT)],
        input=json.dumps(data), capture_output=True, encoding="utf-8", timeout=100,
    )  # fmt: skip
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def _file(name: str, content: str | bytes, column: int | None = None) -> dict[str, Any]:
    data = content.encode("utf-8") if isinstance(content, str) else content
    return {"name": name, "data": base64.b64encode(data).decode("ascii"), "column": column}


def _page(a: dict[str, Any], b: dict[str, Any], **options: str) -> dict[str, Any]:
    out: dict[str, Any] = _node(RUNNER, [{"a": a, "b": b, "options": options}])[0]
    return out


def _fixture(name: str, column: int | None = None) -> dict[str, Any]:
    return _file(name, (FIXTURES / name).read_bytes(), column)


# --- generated inputs ----------------------------------------------------------------------------


def _scores(rng: random.Random, ids: list[str], kind: str, rate: float, blank: float) -> str:
    """One scores file over ``ids`` in random order; ``blank`` is the share of unscored rows."""
    words = rng.choice([("1", "0"), ("true", "false"), ("PASS", "Fail"), (" 1.0 ", "0e0")])
    rows: list[tuple[str, str | None]] = []
    for i in rng.sample(ids, len(ids)):
        passed = rng.random() < rate
        rows.append((i, None if rng.random() < blank else words[0 if passed else 1]))
    if kind == "csv":
        out = ["id,note,score"]
        out += [f'"{i.replace(chr(34), chr(34) * 2)}","a, ""b""\nc",{v or ""}' for i, v in rows]
        return "\r\n".join(out) + "\r\n"
    return "\n".join(json.dumps({"id": i, "score": v}) for i, v in rows) + "\n"


HOSTILE_IDS = [
    "__proto__",
    "constructor",
    "toString",
    "hasOwnProperty",
    "x" * 5000,
    "é 中 😀",
    " padded ",
    "007",
]


def _promptfoo(rng: random.Random, n: int, rates: tuple[float, ...], version: int = 3) -> str:
    """A results file with one column per rate; vars exercise Python's canonical JSON."""
    odd: list[Any] = [1.0, -0.0, 1e16, 1.5e-5, 0.0001, 12345678901234567890, 0.1, -7, None, True,
                      "é \u2028 \x01 \"q\" \\",
                      {"__proto__": 1, "b": [2.5, {}], "a": []}, "😀", "\ue000"]  # fmt: skip
    results = []
    for test in range(n):
        vars_ = {"q": test, "odd": rng.choice(odd), "😀": 1, "\ue000": 2}
        for column, rate in enumerate(rates):
            passed = rng.random() < rate
            errored = not passed and rng.random() < 0.15
            row: dict[str, Any] = {
                "promptIdx": column, "testIdx": test, "vars": vars_, "success": passed,
                "score": 1 if passed else 0, "failureReason": 2 if errored else 0 if passed else 1,
            }  # fmt: skip
            if not errored:
                row["gradingResult"] = {"pass": passed, "score": 1 if passed else 0}
            results.append(row)
    rng.shuffle(results)
    prompts = [{"raw": "SECRET PROMPT {{q}}", "label": "SECRET PROMPT {{q}}", "provider": f"p{c}"}
               for c in range(len(rates))]  # fmt: skip
    return json.dumps(
        {"evalId": "e", "results": {"version": version, "prompts": prompts, "results": results}}
    )


def _records(
    tmp_path: Path, a: dict[str, Any], b: dict[str, Any], **options: str
) -> tuple[RunRecord, RunRecord, str]:
    records = []
    metric = "pass"
    for side, f in (("a", a), ("b", b)):
        path = tmp_path / side / f["name"]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(base64.b64decode(f["data"]))
        if f["name"].endswith(".json") and b'"promptIdx"' in path.read_bytes():
            records.append(import_promptfoo(path, column=f["column"]))
        else:
            metric = options.get("score", "score")
            records.append(import_scores(path, id_columns=options.get("id", "id"), score_columns=metric))
    return records[0], records[1], metric


def _assert_same(
    tmp_path: Path, a: dict[str, Any], b: dict[str, Any], page: dict[str, Any], **options: str
) -> None:
    base, cur, metric = _records(tmp_path, a, b, **options)
    mc = next(m for m in compare_runs(base, cur, paired_method="auto").metrics if m.metric == metric)
    assert page.get("refusal") is None and "error" not in page, page
    assert mc.paired_method == "exact-binary"
    stats = page["stats"]
    assert page["matched"] == mc.paired_n == stats["n"]
    assert (stats["onlyA"], stats["onlyB"]) == (mc.discordant_b, mc.discordant_c)
    assert stats["diff"] == pytest.approx(mc.paired_mean_diff, abs=1e-12)
    assert stats["low"] == pytest.approx(mc.paired_ci_low, abs=1e-9)
    assert stats["high"] == pytest.approx(mc.paired_ci_high, abs=1e-9)
    assert stats["p"] == pytest.approx(mc.mcnemar_p, rel=1e-9)
    assert stats["rateA"] == pytest.approx(mc.paired_baseline_mean)
    assert stats["rateB"] == pytest.approx(mc.paired_current_mean)
    sa, sb = base.scores_by_id(metric), cur.scores_by_id(metric)
    flips = {(i, "A" if sa[i] > sb[i] else "B") for i in set(sa) & set(sb) if sa[i] != sb[i]}
    shown = {(f["id"], f["only"]) for f in page["flips"]}
    assert len(page["flips"]) == page["flipCount"] == len(flips) or len(page["flips"]) == 50
    assert shown <= flips and len(shown) == min(50, len(flips))
    errors = (base.aggregates[metric]["n_errors"], cur.aggregates[metric]["n_errors"])
    if metric != "pass":
        assert (page["erroredA"], page["erroredB"]) == errors


# --- parity with the Python importers and comparison ---------------------------------------------


@needs_node
def test_repository_promptfoo_fixtures(tmp_path: Path) -> None:
    for n, (a, b) in enumerate(
        [
            (_fixture("results_baseline.json"), _fixture("results_current.json")),
            (_fixture("results_multi.json", 0), _fixture("results_multi.json", 1)),
        ]
    ):
        for side in (a, b):
            side["column"] = side["column"] or 0
        page = _page(a, b)
        base, cur, _ = _records(tmp_path / str(n), a, b)
        try:
            compare_runs(base, cur, paired_method="auto")
        except IncompatibleRunsError:
            assert page["refusal"]
            continue
        _assert_same(tmp_path / str(n), a, b, page)


@needs_node
def test_generated_promptfoo_files(tmp_path: Path) -> None:
    rng = random.Random(1)
    for n, size in enumerate([1, 2, 7, 60, 400]):
        text = _promptfoo(rng, size, (0.6, 0.8), version=2 if n == 2 else 3)
        a, b = _file("r.json", text, 0), _file("r.json", text, 1)
        _assert_same(tmp_path / str(n), a, b, _page(a, b))


@needs_node
def test_generated_scores_files(tmp_path: Path) -> None:
    rng = random.Random(2)
    calls, inputs = [], []
    for n in range(12):
        size = rng.choice([8, 40, 300])
        ids = HOSTILE_IDS + [f"q{i}" for i in range(size)]
        blank = 0.1 if n % 3 == 0 else 0.0
        files = []
        for rate in (0.55, 0.75):
            kind = rng.choice(["csv", "jsonl"])
            text = _scores(rng, ids, kind, rate, blank)
            files.append(_file(f"r.{kind}", "\ufeff" + text if n % 4 == 0 else text))
        calls.append({"a": files[0], "b": files[1]})
        inputs.append(files)
    for n, ((a, b), page) in enumerate(zip(inputs, _node(RUNNER, calls), strict=True)):
        _assert_same(tmp_path / str(n), a, b, page)


@needs_node
def test_chosen_columns_and_number_ids(tmp_path: Path) -> None:
    a = _file("a.csv", "qid,ok\n1,1\n2,0\n3,1\n-0,1\n123456789012345678901,0\n")
    b = _file("b.jsonl", "".join(f'{{"qid": {i}, "ok": {s}}}\n' for i, s in
                                 [("1", "false"), ("2", "true"), ("3", "true"), ("-0", "true"),
                                  ("123456789012345678901", "true")]))  # fmt: skip
    a2 = _file("a.csv", base64.b64decode(a["data"]).replace(b"-0,", b"0,"))
    needs = _page(a2, b)
    assert needs["needs"] == "columns" and {"qid", "ok"} <= set(needs["columns"])
    _assert_same(tmp_path, a2, b, _page(a2, b, id="qid", score="ok"), id="qid", score="ok")


# --- refusals: never more permissive than the CLI ------------------------------------------------


@needs_node
def test_unmatched_items_are_refused_like_the_cli(tmp_path: Path) -> None:
    a = _file("a.csv", "id,score\n1,1\n2,0\n3,1\n")
    b = _file("b.csv", "id,score\n2,1\n3,1\n4,0\n5,1\n")
    page = _page(a, b)
    assert (page["matched"], page["onlyA"], page["onlyB"]) == (2, 1, 2)
    assert "cannot be compared" in page["refusal"] and "same items" in page["refusal"]
    assert page.get("stats") is None and page.get("commands") is None
    assert page["onlyAIds"] == ["1"] and page["onlyBIds"] == ["4", "5"]
    base, cur, _ = _records(tmp_path, a, b)
    with pytest.raises(IncompatibleRunsError):
        compare_runs(base, cur, paired_method="auto")


@needs_node
def test_errored_items_are_counted_and_announced(tmp_path: Path) -> None:
    a = _file("a.csv", "id,score\n1,1\n2,\n3,1\n4,0\n")
    b = _file("b.csv", "id,score\n1,0\n2,1\n3,\n4,1\n")
    page = _page(a, b)
    assert (page["matched"], page["erroredA"], page["erroredB"]) == (2, 1, 1)
    assert any("not scored" in w for w in page["warnings"])
    _assert_same(tmp_path, a, b, page)
    empty = _page(_file("a.csv", "id,score\n1,1\n2,\n"), _file("b.csv", "id,score\n1,\n2,1\n"))
    assert "No item was scored in both" in empty["refusal"]
    text = _promptfoo(random.Random(3), 80, (0.3, 0.3))
    page = _page(_file("r.json", text, 0), _file("r.json", text, 1))
    assert page["erroredA"] > 0 and any("counts them as fails" in w for w in page["warnings"])


BAD_SCORES = [
    ("a.csv", "id,score\n1,1\n1,0\n", "more than once"),
    ("a.jsonl", '{"id": "__proto__", "score": 1}\n{"id": "__proto__", "score": 0}\n', "more than once"),
    ("a.csv", "id,score\n1,1\n ,0\n", "empty id"),
    ("a.jsonl", '{"id": 1.0, "score": 1}\n', "text or a whole number"),
    ("a.jsonl", '{"id": true, "score": 1}\n', "text or a whole number"),
    ("a.jsonl", '{"id": "1", "id": "2", "score": 1}\n', "more than one"),
    ("a.jsonl", '{"id": "1", "score": 1}\n{"id": "2", "score": 1,}\n', "not valid JSON"),
    ("a.jsonl", '{"id": "1", "score": NaN}\n', "finite"),
    ("a.jsonl", '{"id": "1", "score": [1]}\n', "not a number"),
    ("a.csv", "id,score\n1,1\n2,yes\n", "not a number"),
    ("a.csv", "id,score\n1,pass\n2,0\n", "mixes"),
    ("a.csv", "id,score\n1,\n2,\n", "every cell is empty"),
    ("a.csv", "id,score\n1,1,x\n", "fields"),
    ("a.csv", 'id,score\n"1,1\n', "not valid CSV"),
    ("a.csv", 'id,score\n"1"x,1\n', "not valid CSV"),
    ("a.csv", "id;score\n1;1\n", "separated by"),
    ("a.csv", "id,score,score\n1,1,1\n", "more than one"),
    ("a.csv", "id,score\n", "no rows"),
    ("a.csv", "", "no rows"),
    ("a.csv", '{"id": "1", "score": 1}\n{"id": "2", "score": 1}\n', "rename"),
    ("a.csv", b"id,score\n\xff,1\n", "UTF-8"),
    ("a.csv", b"\x1f\x8b\x08\x00", "gzip"),
]


@needs_node
def test_bad_scores_files_are_refused_like_the_cli(tmp_path: Path) -> None:
    good = _file("b.csv", "id,score\n1,1\n2,0\n")
    pages = _node(RUNNER, [{"a": _file(name, text), "b": good} for name, text, _ in BAD_SCORES])
    for n, ((name, text, message), page) in enumerate(zip(BAD_SCORES, pages, strict=True)):
        assert message in page["error"] and "File A" in page["error"], (text, page)
        if isinstance(text, bytes) and text.startswith(b"\x1f\x8b"):
            continue
        path = tmp_path / str(n) / name
        path.parent.mkdir()
        path.write_bytes(text.encode() if isinstance(text, str) else text)
        with pytest.raises(InvalidInputError):
            import_scores(path)


@needs_node
def test_graded_scores_point_to_osel_compare() -> None:
    page = _page(_file("a.csv", "id,score\n1,0.5\n2,1\n"), _file("b.csv", "id,score\n1,1\n2,0\n"))
    assert "graded" in page["error"] and "osel compare" in page["error"]


def _results(*rows: dict[str, Any], **extra: Any) -> str:
    base = {"promptIdx": 0, "testIdx": 0, "vars": {}, "success": True, "score": 1}
    return json.dumps({"results": {"version": 3, "results": [base | r for r in rows]}, **extra})


BAD_PROMPTFOO = [
    (_results({}, {}), "more than once"),
    (_results({"success": "yes"}), "true/false"),
    (_results({"score": "1"}), "finite number"),
    (_results({"gradingResult": {"score": None}}), "finite number"),
    (_results({"namedScores": {"m": "x"}}), "finite number"),
    (_results({"namedScores": {"pass": 1}}), "clashes"),
    (_results({"repeatGroupId": "g"}), "--repeat"),
    (_results({}, config={"evaluateOptions": {"repeat": 3}}), "--repeat"),
    (_results({"testIdx": -1}), "non-negative"),
    (_results({"promptIdx": True}), "non-negative"),
    (_results().replace('"version": 3', '"version": 4'), "not supported"),
    (_results(), "No results"),
    ("\ufeff" + _results({}), "byte-order mark"),
    (_results({})[:-1], "not valid JSON"),
    ('{"results": {"version": 3}}', "not a promptfoo"),
    (_results({"vars": {"q": "\ud800"}}), "surrogate"),
    ('{"results":' + "[" * 100000, "nested too deeply"),
]


@needs_node
def test_bad_promptfoo_files_are_refused_like_the_cli(tmp_path: Path) -> None:
    good = _file("b.json", _results({}), 0)
    pages = _node(RUNNER, [{"a": _file("a.json", text, 0), "b": good} for text, _ in BAD_PROMPTFOO])
    for n, ((text, message), page) in enumerate(zip(BAD_PROMPTFOO, pages, strict=True)):
        assert message in page["error"], (n, page)
        path = tmp_path / f"{n}.json"
        path.write_text(text, encoding="utf-8")
        with pytest.raises(InvalidInputError):
            import_promptfoo(path)


@needs_node
def test_very_deep_json_is_a_normal_error() -> None:
    """100,000 complete levels: some Python versions read this, so the page sets its own limit."""
    deep = "[" * 100_000 + "]" * 100_000
    objects = '{"k":' * 100_000 + "1" + "}" * 100_000
    good = _file("b.csv", "id,score\n1,1\n")
    cases = []
    for nested in (deep, objects):
        cases.append(_file("a.json", _results({"vars": {"q": "@"}}).replace('"@"', nested), 0))
        row = '{"id": "2", "score": 1, "extra": ' + nested + "}\n"
        cases.append(_file("a.jsonl", row))
        cases.append(_file("a.jsonl", '{"id": "1", "score": 1}\n' + row))
        cases.append(_file("a.csv", row))
        cases.append(_file("a.json", nested))
    for page in _node(RUNNER, [{"a": a, "b": good} for a in cases]):
        assert page["error"].startswith("File A: ") and "nested too deeply" in page["error"], page


@needs_node
def test_long_runs_of_spaces_do_not_freeze_the_page() -> None:
    good = _file("b.csv", "id,score\n1,1\n")
    timed = """
    globalThis.OSELPaired = require(process.argv[1]);
    const api = require(process.argv[2]);
    const bytes = new TextEncoder().encode("id," + " ".repeat(200000) + "x\\n1,1\\n");
    const start = Date.now();
    api.loadFile("a.csv", bytes);
    process.stdout.write(JSON.stringify(Date.now() - start));
    """
    assert _node(timed, None) < 3000
    spaced = _file("a.json", " " * 5000 + _results({}), 0)
    assert _page(spaced, _file("b.json", _results({}), 0))["matched"] == 1
    assert _page(good, good)["matched"] == 1


@needs_node
def test_several_columns_need_a_choice_and_hide_prompt_text() -> None:
    text = _promptfoo(random.Random(4), 5, (0.5, 0.5))
    page = _page(_file("r.json", text), _file("r.json", text))
    assert page["needs"] == "column" and page["side"] == "A"
    assert [c["index"] for c in page["columns"]] == [0, 1]
    assert "p1" in page["columns"][1]["text"] and "SECRET" not in json.dumps(page)


@needs_node
def test_mixed_formats_and_size_limit_are_refused() -> None:
    scores = _file("a.csv", "id,score\n1,1\n")
    assert "same format" in _page(scores, _file("b.json", _results({}), 0))["error"]
    big = """
    globalThis.OSELPaired = require(process.argv[1]);
    const api = require(process.argv[2]);
    let message = "";
    try { api.loadFile("big.csv", { length: 50 * 1024 * 1024 + 1 }); } catch (e) { message = e.message; }
    process.stdout.write(JSON.stringify(message));
    """
    assert "50 MB" in _node(big, None)


@needs_node
def test_at_most_50_flips_are_listed() -> None:
    a = _file("a.csv", "id,score\n" + "".join(f"{i},0\n" for i in range(120)))
    b = _file("b.csv", "id,score\n" + "".join(f"{i},1\n" for i in range(120)))
    page = _page(a, b)
    assert page["flipCount"] == 120 and len(page["flips"]) == 50


# --- the printed commands repeat the comparison --------------------------------------------------


@needs_node
def test_printed_commands_repeat_the_result(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    text = _promptfoo(random.Random(5), 50, (0.5, 0.8))
    cases = [
        (_file("my results.json", text, 0), _file("my results.json", text, 1), "pass"),
        (_file("-a.csv", "qid,my score\n1,1\n2,0\n"), _file("b.csv", "qid,my score\n1,1\n2,1\n"), "my score"),
    ]
    for n, (a, b, metric) in enumerate(cases):
        folder = tmp_path / str(n)
        folder.mkdir()
        monkeypatch.chdir(folder)
        for f in (a, b):
            Path(f["name"]).write_bytes(base64.b64decode(f["data"]))
        page = _page(a, b, id="qid", score=metric) if metric != "pass" else _page(a, b)
        lines = page["commands"].split("\n")
        assert lines[0] == "pip install osel" and lines[-1].endswith("--paired-method auto")
        for line in lines[1:]:
            argv = shlex.split(line)
            assert argv.pop(0) == "osel"
            if argv[0] == "compare":
                argv.append("--json")
                capsys.readouterr()
            assert main(argv) == 0, line
        metrics = {m["metric"]: m for m in json.loads(capsys.readouterr().out)["metrics"]}
        assert metrics[metric]["mcnemar_p"] == pytest.approx(page["stats"]["p"])
        diff = metrics[metric]["paired_mean_diff"]
        assert diff > 0 and diff == pytest.approx(page["stats"]["diff"])  # B minus A, not A minus B


@needs_node
def test_unsafe_names_are_not_put_into_commands() -> None:
    body = "id,score\n1,1\n2,0\n"
    page = _page(_file('$(rm -rf ~)".csv', body), _file("`x`.csv", "id,score\n1,1\n2,1\n"))
    assert "$" not in page["commands"] and "`" not in page["commands"]
    assert '"A.csv"' in page["commands"] and '"B.csv"' in page["commands"]


# --- the page, as a visitor uses it ---------------------------------------------------------------

# A minimal stand-in for the page. Steps: {pick: side, name, text}, {choose: id, value}, {click: id},
# {drop: side, name, text}. The page's text is recorded after each one.
DOM_RUNNER = """
const fs = require("fs");
const vm = require("vm");
class El {
  constructor(tag) { this.tag = tag || "div"; this.kids = []; this.text = "";
    this.attrs = {}; this.on = {}; this.value = ""; }
  set textContent(v) { this.text = String(v); this.kids = []; }
  get textContent() { return this.text + this.kids.map((k) => k.textContent)
    .join(this.tag === "p" ? "" : "|"); }
  appendChild(k) { this.kids.push(k); return k; }
  replaceChildren(...kids) { this.text = ""; this.kids = kids; }
  setAttribute(k, v) { this.attrs[k] = v; }
  removeAttribute(k) { delete this.attrs[k]; }
  remove() {}
  focus() {}
  select() {}
  addEventListener(name, f) { this.on[name] = f; }
  find(id) { if (this.id === id) return this;
    for (const k of this.kids) { const f = k.find(id); if (f) return f; } return null; }
}
const byId = {};
for (const id of ["drop-a", "drop-b", "file-a", "file-b", "choice-a", "choice-b", "choice-columns",
                  "example", "clear", "error", "status", "share", "copied", "details"]) {
  byId["osel-files-" + id] = new El();
  byId["osel-files-" + id].id = "osel-files-" + id;
}
const find = (id) => byId[id] || Object.values(byId).map((e) => e.find(id)).find(Boolean) || null;
const painted = [];
let release = null;
const context = {
  document: { getElementById: find, createElement: (t) => new El(t) },
  navigator: {}, TextDecoder, Uint8Array,
  setTimeout: (f) => { const s = find("osel-files-status"), c = find("osel-files-choice-a");
    painted.push(s.textContent + " / " + c.textContent); setImmediate(f); },
  window: { location: { href: "https://example.org/docs/compare-files/", hash: "" }, addEventListener() {} },
};
context.window.window = context.window;
vm.createContext(context);
vm.runInContext(fs.readFileSync(process.argv[1], "utf8"), context);
context.OSELPaired = context.window.OSELPaired;
vm.runInContext(fs.readFileSync(process.argv[2], "utf8"), context);
const file = (name, text, hold) => {
  const b = Buffer.from(text, "utf8");
  return { name, size: b.length,
    arrayBuffer: () => hold ? new Promise((r) => { release = () => r(b); }) : Promise.resolve(b) };
};
(async () => {
  const out = [];
  for (const s of JSON.parse(fs.readFileSync(0, "utf8"))) {
    if (s.pick) { const i = find("osel-files-file-" + s.pick); i.files = [file(s.name, s.text, s.hold)];
      i.on.change(); }
    else if (s.drop) find("osel-files-drop-" + s.drop).on.drop({ preventDefault() {},
      dataTransfer: { files: Array(s.count ?? 1).fill(file(s.name, s.text)) } });
    else if (s.choose) { const e = find(s.choose); e.value = s.value; e.on.change(); }
    else if (s.copy) { const all = (e) => [e, ...e.kids.flatMap(all)];
      all(find("osel-files-share")).filter((e) => e.tag === "button")[s.copy === "markdown" ? 1 : 0]
        .on.click(); }
    else if (s.release) release();
    else if (s.breakStatistics) context.window.OSELPaired.report = () => { throw new RangeError("boom"); };
    else find(s.click).on.click();
    for (let n = 0; n < 5; n++) await new Promise((r) => setImmediate(r));
    const text = (id) => find("osel-files-" + id).textContent;
    const all = (e) => [e, ...e.kids.flatMap(all)];
    const names = ["status", "details"].flatMap((id) => all(find("osel-files-" + id)))
      .filter((e) => e.tag === "bdi").map((e) => e.textContent);
    out.push({ names, error: text("error"), status: text("status"), details: text("details"),
               copied: text("copied"),
               share: text("share") + find("osel-files-share").kids.map((k) => k.value).join(""),
               painted: painted.splice(0).join(" || "),
               choices: text("choice-a") + text("choice-b") + text("choice-columns") });
  }
  process.stdout.write(JSON.stringify(out));
})();
"""


@needs_node
def test_page_flow() -> None:
    a, b = "id,score\n1,1\n2,0\n3,0\n", "id,score\n1,1\n2,1\n3,0\n"
    multi = _promptfoo(random.Random(6), 30, (0.4, 0.9))
    out = _node(DOM_RUNNER, [
        {"click": "osel-files-example"},
        {"click": "osel-files-clear"},
        {"pick": "a", "name": "a.csv", "text": a},
        {"drop": "b", "name": "b.csv", "text": b},
        {"pick": "b", "name": "b.csv", "text": "id,score\n1,1\n"},
        {"pick": "b", "name": "b.csv", "text": "id,score\n1,x\n"},
        {"pick": "a", "name": "r.json", "text": multi},
        {"pick": "b", "name": "r.json", "text": multi},
        {"choose": "osel-files-column-a", "value": "0"},
        {"choose": "osel-files-column-b", "value": "1"},
        {"pick": "a", "name": "a.jsonl", "text": "[" * 100_000 + "]" * 100_000},
        {"click": "osel-files-example"},
        {"copy": True},
        {"breakStatistics": True},
        {"click": "osel-files-example"},
    ])  # fmt: skip
    example, cleared, one, both, unmatched, broken, _, waiting, half, done, deep, _, copied, _, failed = out
    assert "File A: " in deep["error"] and "nested too deeply" in deep["error"] and deep["status"] == ""
    assert "https://example.org/docs/calculator/#counts=" in copied["share"]
    assert "did not allow copying" in copied["copied"]
    assert copied["status"] == example["status"]  # a live region: copying must not change it
    assert "could not compare" in failed["error"] and failed["status"] == ""
    assert "made-up example" in example["status"] and "Exact McNemar" in example["status"]
    assert "pip install osel" in example["details"]
    assert cleared == dict.fromkeys(cleared, "") | {"names": []}
    assert one["status"] == "" and "Exact McNemar" in both["status"]
    assert "Copy link" in both["share"] and "made-up" not in both["status"]
    assert "cannot be compared" in unmatched["status"] and "Exact McNemar" not in unmatched["status"]
    assert unmatched["details"].count("pip install") == 0
    assert "File B" in broken["error"] and broken["status"] == ""
    assert "Column 0" in waiting["choices"] and waiting["status"] == ""
    assert half["status"] == "" and "Exact McNemar" in done["status"]
    assert "Items that flipped" in done["details"] and "SECRET" not in json.dumps(out)


# --- names in the printed commands ---------------------------------------------------------------


def _run_commands(
    folder: Path, page: dict[str, Any], contents: list[str], monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> dict[str, Any]:
    """Save the two files under the names the page printed, then run its commands through the CLI."""
    folder.mkdir()
    monkeypatch.chdir(folder)
    for name, content in zip(page["inputs"], contents, strict=True):
        (folder / name).write_text(content, encoding="utf-8")
    for line in page["commands"].split("\n")[1:]:
        argv = shlex.split(line)[1:]
        if argv[0] == "compare":
            argv.append("--json")
            capsys.readouterr()
        assert main(argv) == 0, line
    out: dict[str, Any] = json.loads(capsys.readouterr().out)
    return out


@needs_node
@pytest.mark.parametrize(
    ("name_a", "name_b"),
    [
        ("results.json", "results.json"),  # old/results.json and new/results.json
        ("Results.json", "results.JSON"),  # one file on Windows and macOS
        ("B.json", "\u00e9.json"),  # B's placeholder is A's real name
        ("osel-run-b.json", "osel-run-a.json"),  # the commands would write over an input
        ("results.json", "results.json."),  # one file on Windows, which drops the last dot
        ("osel-run-a.json. ", "new.json"),
        ("osel-run-a.json", "osel-input-a.json"),  # A's new name must not be B's real name
        ("osel-input-b.json", "osel-run-b.json"),
        ("osel-copy-b.json", "OSEL-RUN-A.json"),
    ],
)
def test_names_that_clash_are_replaced_and_explained(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
    name_a: str, name_b: str,
) -> None:  # fmt: skip
    old = _promptfoo(random.Random(7), 40, (0.3,))
    new = _promptfoo(random.Random(8), 40, (0.95,))
    # Same tests, other outcomes.
    new_data, old_data = json.loads(new), json.loads(old)
    by_test = {r["testIdx"]: r for r in new_data["results"]["results"]}
    for row in old_data["results"]["results"]:
        by_test[row["testIdx"]]["vars"] = row["vars"]
    new = json.dumps(new_data)
    page = _page(_file(name_a, old, 0), _file(name_b, new, 0))
    first, second = page["inputs"]
    assert first.lower() != second.lower()
    assert not {first.lower(), second.lower()} & {"osel-run-a.json", "osel-run-b.json"}
    rename = "".join(part if isinstance(part, str) else part["name"] for part in page["rename"])
    assert first in rename and second in rename and "rename" in rename
    assert first.lower() != name_b.lower() and second.lower() != name_a.lower()
    out = _run_commands(tmp_path / "run", page, [old, new], monkeypatch, capsys)
    metric = next(m for m in out["metrics"] if m["metric"] == "pass")
    assert metric["direction"] == "improved"
    assert metric["paired_mean_diff"] == pytest.approx(page["stats"]["diff"]) and page["stats"]["diff"] > 0


@needs_node
def test_one_file_dropped_twice_keeps_its_name() -> None:
    text = _promptfoo(random.Random(9), 20, (0.4, 0.8))
    for name in ("results.json", "\u00e9.json"):
        page = _page(_file(name, text, 0), _file(name, text, 1))
        assert page["inputs"][0] == page["inputs"][1]
        assert page["commands"].count(f'"{page["inputs"][0]}"') == 2
    assert _page(_file("r.json", text, 0), _file("r.json", text, 1))["rename"] is None


@needs_node
def test_placeholder_keeps_the_format() -> None:
    lines = '{"id": "1", "score": 1}\n{"id": "2", "score": 0}\n'
    page = _page(_file("\u00e9", lines), _file("b.jsonl", lines.replace('"score": 0', '"score": 1')))
    assert page["inputs"][0] == "A.json"


# --- warnings, cautions and the page's messages --------------------------------------------------


def _cautions(a: dict[str, Any], b: dict[str, Any], **options: str) -> str:
    page = _page(a, b, **options)
    return " ".join(page["cautions"])


@needs_node
def test_cautions_say_what_changes_the_meaning() -> None:
    errored = _promptfoo(random.Random(3), 80, (0.3, 0.3))
    a, b = _file("secret.json", errored, 0), _file("secret.json", errored, 1)
    page = _page(a, b)
    want = (f"Caution: {page['erroredA']} items in A and {page['erroredB']} in B ended in a provider or "
            "grader error and are counted as fails.")  # fmt: skip
    assert want in page["cautions"]
    unscored = _cautions(
        _file("a.csv", "id,score\nk1,1\nk2,\nk3,1\n"), _file("b.csv", "id,score\nk1,0\nk2,1\nk3,1\n")
    )
    assert "1 item in A and 0 in B had no score" in unscored and "k2" not in unscored
    numbers = _file("a.csv", "n,latency_ok\n1,1\n2,0\n3,1\n")
    both = _cautions(numbers, numbers, id="n", score="latency_ok")
    assert "row numbers" in both and "lower is better" in both and "latency" not in both
    shared = json.dumps({"results": {"version": 3, "results": [
        {"promptIdx": 0, "testIdx": i, "vars": {}, "success": True, "score": 1} for i in range(2)
    ]}})  # fmt: skip
    assert "share their vars" in _cautions(_file("a.json", shared, 0), _file("a.json", shared, 0))
    clean = _file("a.csv", "id,score\nk1,1\nk2,0\n")
    assert _page(clean, clean)["cautions"] == []


@needs_node
def test_one_item_and_identical_scores_are_explained(tmp_path: Path) -> None:
    one = _file("a.csv", "id,score\nk,1\n")
    assert ("Only 1 item was compared. That cannot show which one is better, and the interval is not "
            "informative.") in _page(one, one)["warnings"]  # fmt: skip
    same = "id,score\nk,1\nm,1\n"
    page = _page(_file("a.csv", same), _file("b.csv", same))
    assert any("every score is 1" in w for w in page["warnings"])
    (tmp_path / "a.csv").write_text(same, encoding="utf-8")
    assert any("every score is 1" in w for w in import_scores(tmp_path / "a.csv").warnings)


@needs_node
def test_doubled_quotes_row_numbers_and_lower_is_better(tmp_path: Path) -> None:
    a = _file("a.csv", 'id,score\n"say ""hi""",1\nplain,0\n')
    b = _file("b.jsonl", '{"id": "say \\"hi\\"", "score": 0}\n{"id": "plain", "score": 0}\n')
    page = _page(a, b)
    assert page["matched"] == 2 and page["flips"] == [{"id": 'say "hi"', "only": "A"}]
    _assert_same(tmp_path, a, b, page)
    numbered = _file("a.csv", "id,score\n1,1\n2,0\n")
    assert any("just row numbers" in w for w in _page(numbered, numbered)["warnings"])
    errors = _file("a.csv", "id,errorRate\nk,1\nm,0\n")
    assert any("lower is better" in w for w in _page(errors, errors, score="errorRate")["warnings"])


@needs_node
def test_files_without_a_shared_column_say_so() -> None:
    page = _page(_file("a.csv", "qid,ok\n1,1\n"), _file("b.csv", "name,passed\n1,1\n"))
    assert "share no column names" in page["error"] and "qid" in page["error"] and "passed" in page["error"]


@needs_node
def test_too_many_promptfoo_columns_are_refused() -> None:
    rows = [{"promptIdx": i, "testIdx": 0, "vars": {}, "success": True, "score": 1} for i in range(501)]
    text = json.dumps({"results": {"version": 3, "results": rows}})
    page = _page(_file("a.json", text), _file("a.json", text))
    assert "File A: " in page["error"] and "more than 500" in page["error"]
    rows.pop()
    text = json.dumps({"results": {"version": 3, "results": rows}})
    assert _page(_file("a.json", text), _file("a.json", text))["needs"] == "column"


@needs_node
def test_page_messages_and_copied_cautions() -> None:
    good = "id,score\nk1,1\nk2,0\nk3,0\n"
    better = "id,score\nk1,1\nk2,1\nk3,\n"
    bad = 'id,score\n"k1,1\n'  # refused as soon as it is read
    out = _node(DOM_RUNNER, [
        {"pick": "b", "name": "new.csv", "text": bad},
        {"pick": "a", "name": "old.csv", "text": good},
        {"pick": "b", "name": "new.csv", "text": better},
        {"copy": "markdown"},
        {"click": "osel-files-example"},
        {"copy": "markdown"},
        {"click": "osel-files-clear"},
        {"pick": "a", "name": "slow.csv", "text": bad, "hold": True},
        {"pick": "a", "name": "old.csv", "text": good},
        {"release": True},
        {"pick": "b", "name": "new.csv", "text": good},
    ])  # fmt: skip
    failed, still, both, copied, _, example, _, _, newer, late, done = out
    assert "File B" in failed["error"] and "File B" in still["error"]
    assert both["error"] == "" and "A = old.csv (baseline), B = new.csv (new version)" in both["status"]
    assert "Reading File A" in still["painted"] and "Read old.csv" not in still["painted"]
    markdown = copied["share"].split("Copy as Markdown", 1)[1]
    assert "Caution: 0 items in A and 1 in B had no score" in markdown
    assert markdown.index("Caution:") < markdown.index("[Open this result]")
    assert not re.search(r"old\.csv|new\.csv|k[123]", markdown)
    assert "without these cautions" in both["share"]
    assert "Made-up example data, not a real evaluation." in example["share"]
    assert newer == late | {"painted": newer["painted"]} and late["error"] == ""
    assert "Read old.csv" in late["choices"] and "A = old.csv" in done["status"]
    assert "without these cautions" not in done["share"]


@needs_node
def test_file_names_cannot_swap_the_labels_around_them() -> None:
    scores = "id,score\n1,1\n2,0\n"
    # Closes the <bdi>'s isolation, starts a paragraph, then right-to-left override; Hebrew letters.
    hidden, hebrew = "old\u2069\u2029\u202e.csv", "\u05d0\u05d1.csv"
    out = _node(DOM_RUNNER, [
        {"pick": "a", "name": hidden, "text": scores},
        {"pick": "b", "name": hebrew, "text": scores.replace("0", "1")},
    ])  # fmt: skip
    shown = out[-1]
    assert len(shown["names"]) == 4  # both names, in the result and in the note on renaming
    assert ["old\ufffd\ufffd\ufffd.csv" in name for name in shown["names"]] == [True, False, True, False]
    assert [hebrew in name for name in shown["names"]] == [False, True, False, True]


@needs_node
def test_hidden_direction_characters_are_not_shown() -> None:
    marks = "\u001c\u001d\u001e\u0085\u2028\u2029\u061c\u200e\u200f\u202a\u202e\u2066\u2069"
    a = f"key{marks},ok{marks}\nq{marks}1,1\nq{marks}2,0\n"
    out = _node(DOM_RUNNER, [
        {"pick": "a", "name": f"a{marks}.csv", "text": a},
        {"pick": "b", "name": "b.csv", "text": "other,score\n1,1\n"},  # no shared column: an error
        {"pick": "b", "name": "b.csv", "text": a.replace("2,0", "2,1")},
        {"choose": "osel-files-column-id", "value": f"key{marks}"},
        {"choose": "osel-files-column-score", "value": f"ok{marks}"},
    ])  # fmt: skip
    assert "Items that flipped" in out[-1]["details"]
    for step in out:
        shown = "".join(step[key] for key in ("error", "status", "details", "choices", "share"))
        assert not set(marks) & set(shown)


@needs_node
def test_dropping_two_files_at_once_removes_the_earlier_result() -> None:
    scores = "id,score\n1,1\n2,0\n"
    out = _node(DOM_RUNNER, [
        {"pick": "a", "name": "a.csv", "text": scores},
        {"pick": "b", "name": "b.csv", "text": scores},
        {"drop": "b", "name": "text", "text": "", "count": 0},  # dragged text changes nothing
        {"drop": "b", "name": "c.csv", "text": scores, "count": 2},
        {"pick": "a", "name": "a.csv", "text": scores},  # the message stays until B has a file
        {"drop": "b", "name": "c.csv", "text": scores},
    ])  # fmt: skip
    _, both, dragged, two, still, again = out
    assert dragged | {"painted": ""} == both | {"painted": ""}
    assert still["error"] == two["error"] and still["status"] == ""
    assert "Exact McNemar" in both["status"]
    assert "Drop one file at a time on File B" in two["error"]
    assert two["status"] == two["details"] == two["share"] == "" and "Read a.csv" in two["choices"]
    assert again["error"] == "" and "B = c.csv" in again["status"]


# --- the page and script themselves (no Node needed) ---------------------------------------------


def test_script_is_local_and_safe() -> None:
    js = SCRIPT.read_text(encoding="utf-8")
    for banned in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "fetch(",
                   "XMLHttpRequest", "sendBeacon", "WebSocket", "import(", "http:", "https:", "localStorage",
                   "sessionStorage", "indexedDB", "document.cookie", "mcnemarExact", "newcombe"):  # fmt: skip
        assert banned not in js, banned
    page = PAGE.read_text(encoding="utf-8")
    assert re.findall(r'src="([^"]+)"', page) == [
        "../javascripts/paired-calculator.js", "../javascripts/compare-files.js",
    ]  # fmt: skip


def test_page_has_labels_and_the_elements_the_script_uses() -> None:
    page = PAGE.read_text(encoding="utf-8")
    ids = re.findall(r'\bid="([^"]+)"', page)
    assert len(ids) == len(set(ids))
    for name in re.findall(r'byId\("([a-z-]+)"', SCRIPT.read_text(encoding="utf-8")):
        assert f"osel-files-{name}" in ids or name.endswith("-"), name
    assert re.findall(r'<input type="file" id="([^"]+)"', page) == re.findall(r'<label for="([^"]+)"', page)
    assert 'role="alert"' in page and 'role="status"' in page
    for claim in ("never leave", "made up"):
        assert claim in page
    assert "compare-files.md" in (ROOT / "mkdocs.yml").read_text(encoding="utf-8")
    for name in ("index.md", "howto-promptfoo.md", "calculator.md"):
        assert "(compare-files.md)" in (ROOT / "docs" / name).read_text(encoding="utf-8"), name
    assert "compare-files" in (ROOT / "README.md").read_text(encoding="utf-8")
