"""Self-contained HTML report of a comparison, for readers who do not have osel.

One file: inline CSS, no JavaScript, nothing loaded from the network. Every statistic is read from the
:class:`~osel.compare.Comparison`; nothing is recomputed here. The two run records only supply what a
Comparison does not hold: run names, dataset identity and the per-example scores.

Reports get shared, so model outputs, error messages and the dataset's folder are left out by default.
"""

from __future__ import annotations

import html
import json
import re
from decimal import Decimal
from typing import Any

from osel import __version__
from osel.compare import Comparison, MetricComparison
from osel.record import RunRecord
from osel.report import _fmt

DEFAULT_MAX_EXAMPLES = 100
MAX_OUTPUT_CHARS = 2000

# Replaced with U+FFFD: C0 and C1 control characters, which are invalid in HTML even when escaped (tab
# and newline are fine), and the bidirectional embedding, override and isolate characters, which could
# reorder the text around a name.
_UNSAFE = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]")

_CSS = """
:root { --bg:#fff; --fg:#1c2024; --muted:#59636e; --line:#d5dae0; --soft:#f4f6f8;
  --better:#116329; --worse:#a40e26; --warn:#7a4b00; color-scheme: light; }
@media screen and (prefers-color-scheme: dark) {
  :root { --bg:#14171a; --fg:#e6e9ec; --muted:#a0a9b3; --line:#3a4149; --soft:#1e2226;
    --better:#6fd08c; --worse:#ff9a9a; --warn:#f0c060; color-scheme: dark; }
}
* { box-sizing: border-box; }
body { margin:0 auto; padding:1.5rem 1rem; max-width:72rem; background:var(--bg); color:var(--fg);
  font:1rem/1.5 system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; overflow-wrap:anywhere; }
h1 { font-size:1.5rem; line-height:1.25; margin:0 0 1rem; }
h2 { font-size:1.15rem; margin:2rem 0 .5rem; }
h3 { font-size:1rem; margin:1rem 0 .25rem; }
table { width:100%; border-collapse:collapse; }
th, td { padding:.4rem .5rem; border-bottom:1px solid var(--line); text-align:left; vertical-align:top;
  unicode-bidi:isolate; }
thead th { color:var(--muted); font-size:.85em; white-space:nowrap; }
tbody th, .name { min-width:8em; }
.num { font-variant-numeric:tabular-nums; }
.num, .word { overflow-wrap:normal; }
.num span { white-space:nowrap; }
.scroll { overflow-x:auto; }
.better { color:var(--better); font-weight:600; }
.worse { color:var(--worse); font-weight:600; }
.muted { color:var(--muted); }
.box { border-left:4px solid var(--warn); background:var(--soft); padding:.5rem 1rem; }
pre { margin:.25rem 0 .75rem; padding:.5rem; background:var(--soft); white-space:pre-wrap;
  font-size:.85rem; }
footer { margin-top:2rem; border-top:1px solid var(--line); padding-top:.75rem; color:var(--muted);
  font-size:.85rem; }
@media screen and (max-width: 60rem) {
  .stack thead { position:absolute; width:1px; height:1px; overflow:hidden; clip-path:inset(50%); }
  .stack, .stack tbody, .stack tr, .stack th, .stack td { display:block; }
  .stack tr { border-bottom:1px solid var(--line); padding:.5rem 0; }
  .stack th, .stack td { border:0; padding:.1rem 0; }
  .stack [data-label]::before { content:attr(data-label) ": "; color:var(--muted); font-weight:400; }
}
@media print {
  body { max-width:none; padding:0; font-size:10pt; }
  table { font-size:8pt; }
  th, td { padding:.2rem .25rem; }
  .scroll { overflow:visible; }
  tr, .box { break-inside:avoid; }
  h2, h3 { break-after:avoid; }
}
"""


def _e(value: Any) -> str:
    """Escape any value for HTML text or a quoted attribute."""
    text = str(value).replace("\r\n", "\n")
    text = text.encode("utf-8", "replace").decode("utf-8")  # lone surrogates cannot be written
    return html.escape(_UNSAFE.sub("\ufffd", text), quote=True)


def _bdi(value: Any) -> str:
    """Escaped text whose own direction (e.g. an Arabic name) cannot reorder its surroundings."""
    return f"<bdi>{_e(value)}</bdi>"


def _cut(text: str) -> str:
    if len(text) <= MAX_OUTPUT_CHARS:
        return text
    return f"{text[:MAX_OUTPUT_CHARS]}\n[cut: first {MAX_OUTPUT_CHARS} of {len(text)} characters]"


def _percent(fraction: float) -> str:
    """Exact percentage: 0.95 is "95%" and 0.99999 is "99.999%", never rounded up to "100%"."""
    return f"{(Decimal(str(fraction)) * 100).normalize():f}%"


def _list(items: list[str]) -> str:
    """Bullet list of plain-text items."""
    return "<ul>" + "".join(f"<li>{_bdi(i)}</li>" for i in items) + "</ul>"


def _cell(label: str, value: str, cls: str = "num") -> str:
    """Table cell. ``label`` repeats the column heading when rows are stacked on a narrow screen.

    ``cls``: "num" lines break only between numbers, "word" only between words, "name" (user text)
    anywhere, so a long name cannot make the page overflow.
    """
    text = " ".join(f"<span>{_e(t)}</span>" for t in value.split()) if cls == "num" else _e(value)
    return f'<td role="cell" class="{cls}" data-label="{_e(label)}">{text}</td>'


def _head(columns: list[str]) -> str:
    cells = "".join(f'<th role="columnheader" scope="col">{_e(c)}</th>' for c in columns)
    return f'<thead role="rowgroup"><tr role="row">{cells}</tr></thead>'


def _stored_means_mismatch(mc: MetricComparison) -> bool:
    """True if ``delta`` is not the mean difference of the per-example scores it should summarise.

    When every scored example is paired, ``delta`` comes from the means stored in the run files. Osel
    writes means that match the scores, so this happens only for an edited or damaged file. Rounding
    noise is not a mismatch. (When the runs scored different examples, ``delta`` is paired already.)
    """
    if mc.delta is None or mc.paired_mean_diff is None:
        return False
    scale = max(1.0, abs(mc.baseline_mean or 0.0), abs(mc.current_mean or 0.0))
    return abs(mc.delta - mc.paired_mean_diff) > 1e-9 * scale


def _result(mc: MetricComparison) -> str:
    """Same words as ``render_comparison``, plus a note if the run files contradict themselves."""
    note = ""
    if mc.direction in ("improved", "degraded"):
        if mc.ci_excludes_zero is False:
            note = " (CI includes 0)"
        elif mc.ci_note is not None:
            note = " (CI not informative)"
    if _stored_means_mismatch(mc):
        note += " (stored means do not match scores)"
    return mc.direction.upper() + note


def _reading(mc: MetricComparison, compatible: bool) -> str:
    """One plain sentence on what the interval does and does not say."""
    if not compatible:
        return "No paired statistics: the runs are incompatible, so this difference may not be meaningful."
    if mc.paired_n == 0:
        return "No example was scored in both runs, so the metric cannot be compared."
    if _stored_means_mismatch(mc):
        return (
            f"The means stored in the run files give a delta of {mc.delta:+.4f}, but the per-example "
            f"scores in the same files give {mc.paired_mean_diff:+.4f}. The files were edited or damaged, "
            "so do not rely on this result."
        )
    if mc.ci_note is not None:
        return f"The interval is not informative: {mc.ci_note}."
    if mc.ci_excludes_zero is None:
        return "No paired interval is available, so chance cannot be judged."
    if mc.ci_excludes_zero:
        return "The interval excludes 0."
    return (
        "The interval includes 0, so this comparison does not settle whether the metric changed. "
        "That is not evidence that the two runs perform the same."
    )


def _flips(mc: MetricComparison) -> str:
    if mc.discordant_b is None or mc.discordant_c is None:
        return "n/a"
    # b counts 1 -> 0 and c counts 0 -> 1; which of them is worse depends on the metric.
    worse, better = (
        (mc.discordant_b, mc.discordant_c) if mc.higher_is_better else (mc.discordant_c, mc.discordant_b)
    )
    return f"{worse} worse, {better} better"


_METHODS = {
    "bootstrap": "bootstrap",
    "exact-binary": "exact (Newcombe score interval, McNemar p-value)",
}


def _metrics_section(cmp: Comparison) -> list[str]:
    ci_label = f"paired {_percent(cmp.confidence)} CI"
    out = [
        "<h2>Metrics</h2>",
        '<div class="scroll"><table class="stack" role="table">',
        _head(["metric", "baseline", "current", "delta", ci_label, "n", "p-value", "flips", "method",
               "result"]),
        '<tbody role="rowgroup">',
    ]
    for mc in cmp.metrics:
        ci = (
            f"[{_fmt(mc.paired_ci_low)}, {_fmt(mc.paired_ci_high)}]"
            if mc.paired_ci_low is not None
            else "n/a"
        )
        # As in the text output: show the means the delta was computed from, so every row adds up.
        shared = mc.scored_sets_differ and mc.paired_n > 0
        # Colour only conclusive results; the words always carry the meaning.
        conclusive = mc.ci_excludes_zero is True and not _stored_means_mismatch(mc)
        cls = {"improved": "better", "degraded": "worse"}.get(mc.direction, "") if conclusive else ""
        out.append(
            f'<tr role="row"><th role="rowheader" scope="row">{_e(mc.metric)}</th>'
            + _cell("baseline", _fmt(mc.paired_baseline_mean if shared else mc.baseline_mean))
            + _cell("current", _fmt(mc.paired_current_mean if shared else mc.current_mean))
            + _cell("delta", f"{mc.delta:+.4f}" if mc.delta is not None else "n/a")
            + _cell(ci_label, ci)
            + _cell("n", str(mc.paired_n))
            + _cell("p-value", f"{mc.mcnemar_p:.4g}" if mc.mcnemar_p is not None else "n/a")
            + _cell("flips", _flips(mc))
            + _cell("method", _METHODS.get(mc.paired_method or "", mc.paired_method or "n/a"), "word")
            + _cell("result", _result(mc), f"word {cls}".strip())
            + "</tr>"
        )
    out += ["</tbody></table></div>", "<h3>How to read each result</h3>", "<ul>"]
    for mc in cmp.metrics:
        text = f"{'higher' if mc.higher_is_better else 'lower'} is better. {_reading(mc, cmp.compatible)}"
        if mc.scored_sets_differ:
            text += (
                f" Failed examples {mc.baseline_n_errors} -> {mc.current_n_errors}; compared on the "
                f"{mc.paired_n} scored in both runs (each run's own mean: {_fmt(mc.baseline_mean)} over "
                f"{mc.baseline_n} -> {_fmt(mc.current_mean)} over {mc.current_n})."
            )
        elif mc.current_n_errors != mc.baseline_n_errors:
            text += (
                f" Failed examples {mc.baseline_n_errors} -> {mc.current_n_errors} (scored "
                f"{mc.baseline_n} -> {mc.current_n}; means use scored examples only)."
            )
        if mc.effect_size is not None:
            text += f" Current minus baseline, standardized: effect size d_z = {mc.effect_size:+.3f}."
        out.append(f"<li><strong>{_bdi(mc.metric)}</strong>: {_e(text)}</li>")
    out.append("</ul>")
    out.append(
        '<p class="muted">delta is current minus baseline. n is the number of examples scored in both '
        "runs. If the runs scored different examples, baseline, current and delta use only those n. "
        "Flips are examples whose pass/fail score changed; flips and p-values exist only for pass/fail "
        "(0/1) metrics compared with the exact method.</p>"
    )
    if cmp.missing_in_current:
        out.append(f"<p>Missing in current: {', '.join(_bdi(m) for m in cmp.missing_in_current)}</p>")
    if cmp.new_in_current:
        out.append(f"<p>New in current: {', '.join(_bdi(m) for m in cmp.new_in_current)}</p>")
    return out


def _file_name(path: Any) -> str:
    return re.split(r"[\\/]", str(path))[-1]


def _runs_section(baseline: RunRecord, current: RunRecord) -> list[str]:
    def failed(run: RunRecord) -> int:
        return sum(1 for e in run.examples if e.get("errors"))

    rows: list[tuple[str, Any, Any]] = [
        ("name", baseline.name, current.name),
        ("run ID", baseline.run_id, current.run_id),
        ("created", baseline.created_at, current.created_at),
        ("osel version", baseline.osel_version, current.osel_version),
        ("dataset file", _file_name(baseline.dataset.get("path")), _file_name(current.dataset.get("path"))),
        ("dataset identity", baseline.dataset.get("identity"), current.dataset.get("identity")),
        ("examples", baseline.dataset.get("n_examples"), current.dataset.get("n_examples")),
        ("examples with errors", failed(baseline), failed(current)),
    ]
    return [
        "<h2>Runs</h2>",
        '<table class="stack" role="table">',
        _head(["", "baseline", "current"]),
        '<tbody role="rowgroup">',
        *(
            f'<tr role="row"><th role="rowheader" scope="row">{_e(label)}</th>'
            f"{_cell('baseline', str(b), 'name')}{_cell('current', str(c), 'name')}</tr>"
            for label, b, c in rows
        ),
        "</tbody></table>",
    ]


def _score_text(example: dict[str, Any], metric: str) -> str:
    score = (example.get("scores") or {}).get(metric)
    return "not scored" if score is None else f"{score:.6g}"


def _changes(
    cmp: Comparison, base: dict[Any, dict[str, Any]], cur: dict[Any, dict[str, Any]]
) -> list[tuple[Any, list[tuple[str, str, str, str]]]]:
    """Examples whose score differs, or that only one run scored: worse, then unscored, then better."""
    rank = {"worse": 0, "scored in one run only": 1, "better": 2}
    found = []
    for ex_id in [*base, *(i for i in cur if i not in base)]:
        b_ex, c_ex = base.get(ex_id, {}), cur.get(ex_id, {})
        rows = []
        for mc in cmp.metrics:
            b = (b_ex.get("scores") or {}).get(mc.metric)
            c = (c_ex.get("scores") or {}).get(mc.metric)
            if b == c:
                continue
            if b is None or c is None:
                change = "scored in one run only"
            else:
                change = "better" if (c > b) == mc.higher_is_better else "worse"
            b_text, c_text = _score_text(b_ex, mc.metric), _score_text(c_ex, mc.metric)
            if b_text == c_text:  # differ only beyond the shown digits
                b_text, c_text = repr(b), repr(c)
            rows.append((mc.metric, b_text, c_text, change))
        if rows:
            found.append((ex_id, rows))
    return sorted(found, key=lambda item: min(rank[r[3]] for r in item[1]))


def _output_block(label: str, example: dict[str, Any]) -> str:
    parts = []
    if "prediction" in example:
        value = example["prediction"]
        text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
        parts.append(f"<pre>{_e(_cut(text))}</pre>")
    for err in example.get("errors") or []:
        text = f"error [{err.get('stage')}] {err.get('type')}: {err.get('message')}"
        parts.append(f"<pre>{_e(_cut(text))}</pre>")
    return f"<div>{_e(label)} output:{''.join(parts) or ' not recorded'}</div>"


def _examples_section(
    cmp: Comparison, baseline: RunRecord, current: RunRecord, max_examples: int, include_outputs: bool
) -> list[str]:
    out = ["<h2>Examples that changed</h2>"]
    if not cmp.compatible:
        return [*out, "<p>Not listed: the runs are incompatible, so examples cannot be paired.</p>"]
    base = {e["id"]: e for e in baseline.examples}
    cur = {e["id"]: e for e in current.examples}
    changed = _changes(cmp, base, cur)
    if not changed:
        return [*out, "<p>No example has a different score in the two runs.</p>"]
    shown = changed[:max_examples]
    out.append(
        f"<p>Showing {len(shown)} of {len(changed)} changed examples: first those with a worse score on "
        "any metric, then those scored in one run only, then the rest. A changed example has a different "
        "score on at least one metric, or was scored in only one run.</p>"
    )
    if not include_outputs:
        out.append(
            '<p class="muted">Model outputs and error messages are left out because reports get shared. '
            "The person who made this report can include them.</p>"
        )
    if not shown:
        return out
    out += [
        '<table class="stack" role="table">',
        _head(["example", "metric", "baseline", "current", "change"]),
        '<tbody role="rowgroup">',
    ]
    for ex_id, rows in shown:
        for metric, b, c, change in rows:
            out.append(
                f'<tr role="row"><th role="rowheader" scope="row">{_e(ex_id)}</th>'
                + _cell("metric", metric, "name")
                + _cell("baseline", b)
                + _cell("current", c)
                + _cell("change", change, "word")
                + "</tr>"
            )
        if include_outputs:
            out.append(
                '<tr role="row"><td role="cell" colspan="5">'
                + _output_block("baseline", base.get(ex_id, {}))
                + _output_block("current", cur.get(ex_id, {}))
                + "</td></tr>"
            )
    out.append("</tbody></table>")
    return out


def render_comparison_html(
    cmp: Comparison,
    baseline: RunRecord,
    current: RunRecord,
    *,
    max_examples: int = DEFAULT_MAX_EXAMPLES,
    include_outputs: bool = False,
) -> str:
    """Render ``cmp`` (made from ``baseline`` and ``current``) as one self-contained HTML document.

    ``max_examples`` caps the listed changed examples; the total is always stated. ``include_outputs``
    adds stored predictions and error messages, which may be sensitive.
    """
    if (cmp.baseline_run, cmp.current_run) != (baseline.run_id, current.run_id):
        raise ValueError("the comparison was not made from these two runs")
    if max_examples < 0:
        raise ValueError("max_examples must be 0 or more")

    title = f"{baseline.name} -> {current.name}"
    body = [f"<h1>Comparison: {_bdi(baseline.name)} -&gt; {_bdi(current.name)}</h1>"]
    if cmp.issues:
        body.append(
            '<div class="box"><strong>INCOMPATIBLE: showing aggregate deltas only, no paired '
            f"statistics.</strong>{_list(cmp.issues)}</div>"
        )
    body += _metrics_section(cmp)
    warnings = [
        ("This comparison", cmp.warnings),
        ("Baseline run", baseline.warnings),
        ("Current run", current.warnings),
    ]
    if any(items for _, items in warnings):
        body.append('<h2>Warnings</h2><div class="box">')
        body += [f"<h3>{label}</h3>{_list(items)}" for label, items in warnings if items]
        body.append("</div>")
    body += _runs_section(baseline, current)
    body += _examples_section(cmp, baseline, current, max_examples, include_outputs)
    lines = [
        "<!DOCTYPE html>",
        '<html lang="en">',
        "<head>",
        '<meta charset="utf-8">',
        '<meta http-equiv="Content-Security-Policy" '
        "content=\"default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'\">",
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        f"<title>osel comparison: {_e(title)}</title>",
        f"<style>{_CSS}</style>",
        "</head>",
        "<body>",
        "<main>",
        *body,
        "</main>",
        f"<footer>Made with osel {_e(__version__)}, an open-source tool for comparing evaluation runs: "
        '<a href="https://github.com/orridian/osel">github.com/orridian/osel</a></footer>',
        "</body>",
        "</html>",
    ]
    return "\n".join(lines) + "\n"
