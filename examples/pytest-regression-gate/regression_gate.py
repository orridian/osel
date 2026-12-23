"""Turn per-case scores into osel runs and decide whether the new version really got worse."""

import osel
from osel.report import render_comparison


class RecordedScore:
    """The score your test already gave. osel does not grade anything again."""

    name = "score"
    version = "1"  # change this when you change how your tests score, then record a new baseline
    higher_is_better = True

    def score(self, prediction, example):
        return float(prediction)


def build_run(cases, scores, name):
    """An osel run from {case id: score}. A case without a score counts as a failed case."""
    examples = [{"id": c["id"], "input": c["question"], "reference": c["expected"]} for c in cases]
    return osel.evaluate(
        examples, predictions=scores, metrics=["regression_gate:RecordedScore"], name=name
    )


def check(baseline, current):
    """Return (report text, list of reasons to fail). An empty list means the gate passes."""
    try:
        comparison = osel.compare_runs(baseline, current, paired_method="auto")
    except osel.IncompatibleRunsError as exc:
        return str(exc), ["the cases or the scoring changed since the baseline; record a new baseline"]
    # require_ci=True: a lower average only counts if the interval excludes 0.
    regressions = osel.find_regressions(comparison, require_ci=True)
    return render_comparison(comparison), [f"{r.metric}: {r.reason}" for r in regressions]
