"""Command-line interface.

Exit codes (stable):
  0  success / check passed
  1  regression detected (``osel check``)
  2  invalid input (bad dataset, config, run file, arguments, incompatible runs)
  3  internal error (a bug in osel - please report it)
"""

from __future__ import annotations

import argparse
import os
import sys
import traceback
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from osel import __version__
from osel.compare import compare_runs, find_regressions
from osel.config import load_config
from osel.dataset import validate_dataset
from osel.errors import (
    EXIT_INTERNAL_ERROR,
    EXIT_INVALID_INPUT,
    EXIT_OK,
    EXIT_REGRESSION,
    InvalidInputError,
    OselError,
)
from osel.record import RunStore, load_run, save_run
from osel.report import (
    render_check,
    render_comparison,
    render_run,
    render_run_markdown,
    run_summary,
    to_json,
)
from osel.runner import run_evaluation


def _out(text: str) -> None:
    print(text)


def _err(text: str) -> None:
    print(text, file=sys.stderr)


# --- commands -------------------------------------------------------------------------------


def cmd_dataset_validate(args: argparse.Namespace) -> int:
    dataset, errors = validate_dataset(args.path, encoding=args.encoding)
    if args.json:
        _out(
            to_json(
                {
                    "valid": dataset is not None,
                    "path": args.path,
                    "n_examples": len(dataset) if dataset else None,
                    "identity": dataset.identity if dataset else None,
                    "errors": [{"row": e.row, "message": e.message} for e in errors],
                }
            )
        )
    elif dataset is not None:
        _out(f"VALID: {args.path}: {len(dataset)} examples, identity {dataset.identity}")
    else:
        _err(f"INVALID: {args.path}: {len(errors)} problem(s)")
        for e in errors[:50]:
            _err(f"  - {e}")
        if len(errors) > 50:
            _err(f"  ... and {len(errors) - 50} more")
    return EXIT_OK if dataset is not None else EXIT_INVALID_INPUT


def cmd_eval_run(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    if args.name:
        config.name = args.name
    record = run_evaluation(config)
    path = RunStore(args.store).save(record)
    if args.output:
        save_run(record, args.output)
    if args.quiet:
        _out(f"Saved run {record.run_id} -> {path}")
    elif args.json:
        _out(to_json(run_summary(record)))
    else:
        _out(render_run(record))
        _out(f"\nSaved run {record.run_id} -> {path}")
        if args.output:
            _out(f"Also written to {args.output}")
    return EXIT_OK


def cmd_import_lm_eval(args: argparse.Namespace) -> int:
    from osel.importers import import_lm_eval

    record = import_lm_eval(
        args.samples,
        metrics=args.metric,
        filter=args.filter,
        name=args.name,
        lower_is_better=args.lower_is_better or (),
    )
    path = RunStore(args.store).save(record)
    if args.output:
        save_run(record, args.output)
    if args.json:
        _out(to_json(run_summary(record)))
    else:
        _out(render_run(record))
        _out(f"\nSaved run {record.run_id} -> {path}")
        if args.output:
            _out(f"Also written to {args.output}")
    return EXIT_OK


def cmd_import_promptfoo(args: argparse.Namespace) -> int:
    from osel.importers import import_promptfoo

    record = import_promptfoo(
        args.results,
        prompt=args.prompt,
        provider=args.provider,
        column=args.column,
        name=args.name,
    )
    path = RunStore(args.store).save(record)
    if args.output:
        save_run(record, args.output)
    if args.json:
        _out(to_json(run_summary(record)))
    else:
        _out(render_run(record))
        _out(f"\nSaved run {record.run_id} -> {path}")
        if args.output:
            _out(f"Also written to {args.output}")
    return EXIT_OK


def cmd_import_deepeval(args: argparse.Namespace) -> int:
    from osel.importers import import_deepeval

    record = import_deepeval(
        args.results,
        name=args.name,
        lower_is_better=args.lower_is_better or (),
        higher_is_better=args.higher_is_better or (),
    )
    path = RunStore(args.store).save(record)
    if args.output:
        save_run(record, args.output)
    if args.json:
        _out(to_json(run_summary(record)))
    else:
        _out(render_run(record))
        _out(f"\nSaved run {record.run_id} -> {path}")
        if args.output:
            _out(f"Also written to {args.output}")
    return EXIT_OK


def cmd_import_lighteval(args: argparse.Namespace) -> int:
    from osel.importers import import_lighteval

    record = import_lighteval(
        args.details,
        metrics=args.metric,
        name=args.name,
        lower_is_better=args.lower_is_better or (),
    )
    path = RunStore(args.store).save(record)
    if args.output:
        save_run(record, args.output)
    if args.json:
        _out(to_json(run_summary(record)))
    else:
        _out(render_run(record))
        _out(f"\nSaved run {record.run_id} -> {path}")
        if args.output:
            _out(f"Also written to {args.output}")
    return EXIT_OK


def _same_file(a: Path, b: Path) -> bool:
    """True for the same file under any name: links, relative paths, or a different case."""
    if a.exists() and b.exists():
        return a.samefile(b)
    return str(a.resolve()).casefold() == str(b.resolve()).casefold()


def _write_all(files: list[tuple[Path, str]]) -> None:
    """Write every file with LF line ends, or put everything back and raise."""
    before: list[tuple[Path, bytes | None]] = []
    try:
        for path, _ in files:
            path.parent.mkdir(parents=True, exist_ok=True)
        for path, text in files:
            before.append((path, path.read_bytes() if path.exists() else None))
            path.write_bytes(text.encode("utf-8"))
    except OSError:
        for path, old in before:
            try:
                if old is not None:
                    path.write_bytes(old)
                else:
                    path.unlink(missing_ok=True)
            except OSError:
                _err(f"warning: could not restore {path}")
        raise


def cmd_export_hf(args: argparse.Namespace) -> int:
    from osel.hf_export import export_hf_eval_results

    run_path = RunStore(args.store).resolve(args.run)
    record = load_run(run_path)
    export = export_hf_eval_results(
        record,
        model_id=args.model,
        dataset_id=args.dataset,
        task_id=args.task,
        scale=args.scale,
        metric=args.metric,
        dataset_revision=args.dataset_revision,
        date=args.date,
        source_url=args.source_url,
        source_name=args.source_name,
        notes=args.notes,
        allow_errors=args.allow_errors,
    )
    out = Path(args.output)
    if out.suffix != ".yaml":
        raise InvalidInputError(f"--output must end in .yaml (the Hub reads *.yaml), got {out}")
    files = [(out, export.yaml_text)]
    if args.card:
        files.append((Path(args.card), export.card))
    try:
        if args.card and _same_file(out, Path(args.card)):
            raise InvalidInputError("--output and --card must be different files")
        for path, _ in files:
            if path.is_dir():
                raise InvalidInputError(f"cannot write {path}: it is a directory")
            if _same_file(path, run_path):
                raise InvalidInputError(
                    f"refusing to write {path}: it is the run being exported, even with --force"
                )
        existing = [str(p) for p, _ in files if p.exists()]
        if existing and not args.force:
            raise InvalidInputError("file already exists; pass --force to replace it", existing)
        _write_all(files)
    except OSError as exc:
        raise InvalidInputError(f"cannot write the export: {exc}") from exc
    for path, _ in files:
        _out(f"Wrote {path}")
    for warning in record.warnings:
        _err(f"run warning: {warning}")
    agg = record.aggregates[args.metric or next(iter(record.aggregates))]
    scores = [v for v in (agg.get("min"), agg.get("max"), agg["mean"]) if v is not None]
    if args.scale == "as-is" and min(scores) >= 0 and max(scores) <= 1:
        _err("hint: all scores are between 0 and 1; for a 0-100 leaderboard use --scale percent")
    _out(f"Nothing was uploaded. To publish, add the .yaml to .eval_results/ in {args.model}.")
    if "date" not in export.entries[0]:
        _out("No date written: this run does not record when the model was evaluated (use --date).")
    if not args.card:
        _out("\nModel card block (--card FILE writes it to a file):\n")
        _out(export.card)
    return EXIT_OK


def cmd_run_show(args: argparse.Namespace) -> int:
    record = RunStore(args.store).load(args.run)
    _out(to_json(run_summary(record)) if args.json else render_run(record))
    return EXIT_OK


def cmd_run_list(args: argparse.Namespace) -> int:
    store = RunStore(args.store)
    runs = store.list()
    if args.json:
        rows = []
        for path in runs:
            record = store.load(str(path))
            rows.append({
                "run_id": record.run_id,
                "created_at": record.created_at,
                "name": record.name,
                "path": str(path),
            })
        _out(to_json(rows))
        return EXIT_OK
    if not runs:
        _out(f"No runs stored in {store.root}")
        return EXIT_OK
    for p in runs:
        _out(p.stem)
    return EXIT_OK


def cmd_compare(args: argparse.Namespace) -> int:
    store = RunStore(args.store)
    cmp = compare_runs(
        store.load(args.baseline), store.load(args.current),
        allow_incompatible=args.allow_incompatible,
        paired_method=args.paired_method,
    )
    _out(to_json(cmp.to_dict()) if args.json else render_comparison(cmp))
    return EXIT_OK


def cmd_compare_repeated(args: argparse.Namespace) -> int:
    from osel.repeated import compare_repeated, render_repeated

    store = RunStore(args.store)
    cmp = compare_repeated(
        [store.load(r) for r in args.baseline], [store.load(r) for r in args.current]
    )
    _out(to_json(cmp.to_dict()) if args.json else render_repeated(cmp))
    return EXIT_OK


def cmd_report(args: argparse.Namespace) -> int:
    record = RunStore(args.store).load(args.run)
    if args.format == "json":
        text = to_json(record.to_dict() if args.full else run_summary(record))
    elif args.format == "markdown":
        text = render_run_markdown(record)
    else:
        text = render_run(record)
    if args.output:
        Path(args.output).write_text(text + "\n", encoding="utf-8")
        _out(f"Report written to {args.output}")
    else:
        _out(text)
    return EXIT_OK


def _parse_max_drop(items: Sequence[str]) -> dict[str, float]:
    limits: dict[str, float] = {}
    for item in items:
        name, sep, value = item.partition("=")
        try:
            if not sep or not name:
                raise ValueError
            limits[name] = float(value)
        except ValueError:
            raise InvalidInputError(f"--max-drop expects METRIC=NUMBER, got {item!r}") from None
    return limits


def cmd_check(args: argparse.Namespace) -> int:
    store = RunStore(args.store)
    try:
        baseline_path = store.resolve(args.baseline)
    except InvalidInputError as exc:
        if args.missing_baseline == "warn":
            _err(f"WARNING: baseline not found ({exc.message}); check skipped.")
            return EXIT_OK
        raise InvalidInputError(
            f"baseline not found: {args.baseline}. Create one with `osel eval run "
            "CONFIG --output baseline.json`, or pass --missing-baseline warn."
        ) from exc
    baseline = store.load(str(baseline_path))
    current = store.load(args.current)
    cmp = compare_runs(baseline, current, paired_method=args.paired_method)
    regressions = find_regressions(
        cmp,
        tolerance=args.tolerance,
        per_metric=_parse_max_drop(args.max_drop),
        require_ci=args.require_ci,
        p_adjust=args.p_adjust,
        max_new_errors=args.max_new_errors,
    )
    if args.p_adjust == "holm":
        for mc in cmp.metrics:
            if mc.mcnemar_p is None:
                cmp.warnings.append(
                    f"metric {mc.metric!r}: no p-value available for Holm adjustment; "
                    "mean degradation cannot be confirmed. Use --paired-method auto for 0/1 metrics."
                )
    if args.json:
        _out(
            to_json(
                {
                    "passed": not regressions,
                    "comparison": cmp.to_dict(),
                    "regressions": [r.__dict__ for r in regressions],
                }
            )
        )
    else:
        _out(render_check(cmp, regressions))
    return EXIT_REGRESSION if regressions else EXIT_OK


def cmd_agreement(args: argparse.Namespace) -> int:
    from osel.agreement import agreement, load_labels, render_agreement

    store = RunStore(args.store)
    sets = []
    for ref in (args.a, args.b):
        try:
            path = store.resolve(ref)
        except InvalidInputError:
            path = Path(ref)
        sets.append(load_labels(path, metric=args.metric, field_name=args.field))
    a, b = sets
    a_name, b_name = args.names or (a.name, b.name)
    if a_name == b_name:
        a_name, b_name = f"{a_name} #1", f"{b_name} #2"
    report = agreement(
        a.labels, b.labels,
        a_name=a_name, b_name=b_name,
        kind=args.kind, reference=args.reference, positive=args.positive,
        confidence=args.confidence, n_resamples=args.resamples, seed=args.seed,
    )
    report.unlabelled_a, report.unlabelled_b = len(a.unlabelled), len(b.unlabelled)
    for side, ls in ((a_name, a), (b_name, b)):
        if ls.unlabelled:
            report.warnings.append(
                f"{side}: {len(ls.unlabelled)} item(s) have no label (null or unscored) and were left out"
            )
    _out(to_json(report.to_dict()) if args.json else render_agreement(report))
    return EXIT_OK


def _disagreement_from_runs(paths: list[str], metric: str | None, store: RunStore) -> dict[str, Any]:
    from osel.stats import is_binary

    base, cur = store.load(paths[0]), store.load(paths[1])
    names = [m for m in base.metrics if m in cur.metrics]
    if metric is None:
        binary = [
            m for m in names
            if is_binary(list(base.scores_by_id(m).values()))
            and is_binary(list(cur.scores_by_id(m).values()))
        ]
        if len(binary) != 1:
            raise InvalidInputError(
                "choose a metric with --metric", [f"0/1 metrics in both runs: {binary or 'none'}"]
            )
        metric = binary[0]
    if metric not in names:
        raise InvalidInputError(f"metric {metric!r} is not in both runs", names)
    b, c = base.scores_by_id(metric), cur.scores_by_id(metric)
    ids = [i for i in b if i in c]
    if not ids:
        raise InvalidInputError("the two runs share no example IDs")
    xs, ys = [b[i] for i in ids], [c[i] for i in ids]
    if not (is_binary(xs) and is_binary(ys)):
        raise InvalidInputError(f"metric {metric!r} is not 0/1 in both runs")
    disagree = sum(1 for x, y in zip(xs, ys, strict=True) if x != y)
    return {
        "metric": metric,
        "paired_questions": len(ids),
        "disagreements": disagree,
        "disagreement": disagree / len(ids),
        "observed_gap": (sum(ys) - sum(xs)) / len(ids),
    }


def cmd_power(args: argparse.Namespace) -> int:
    import math

    from osel.stats import min_detectable_difference, questions_needed

    def bad(msg: str) -> InvalidInputError:
        return InvalidInputError(msg)

    if not 0 < args.power < 1:
        raise bad("--power must be between 0 and 1")
    if not 0 < args.alpha < 1:
        raise bad("--alpha must be between 0 and 1")
    result: dict[str, Any] = {"power": args.power, "alpha": args.alpha}
    rate = args.disagreement
    n = args.questions
    if args.from_runs:
        if rate is not None:
            raise bad("use either --disagreement or --from-runs, not both")
        est = _disagreement_from_runs(args.from_runs, args.metric, RunStore(args.store))
        result["from_runs"] = est
        rate = est["disagreement"]
        if n is None and args.gap is None:
            n = est["paired_questions"]
        if rate == 0:
            raise bad("the two runs never disagree; the disagreement rate cannot be estimated")
    if rate is None:
        raise bad("give --disagreement R (fraction of questions where the two systems differ)"
                  " or --from-runs A B")
    if not 0 < rate <= 1:
        raise bad("--disagreement must be in (0, 1]")
    if (n is None) == (args.gap is None):
        raise bad("give exactly one of --questions N or --gap G")
    result["disagreement"] = rate
    if n is not None:
        if n < 1:
            raise bad("--questions must be a positive integer")
        mdd = min_detectable_difference(n, rate, args.power, args.alpha)
        result.update(questions=n, min_detectable_gap=None if math.isinf(mdd) else mdd)
        if args.json:
            _out(to_json(result))
        elif math.isinf(mdd):
            _out(f"With {n} questions and {rate:.1%} disagreement, no gap can be detected"
                 f" with {args.power:.0%} power at alpha={args.alpha:g}.")
        else:
            _out(f"With {n} questions and {rate:.1%} disagreement, the exact McNemar test"
                 f" detects a gap of {100 * mdd:.1f} points or more with {args.power:.0%} power"
                 f" (alpha={args.alpha:g}). Smaller true gaps will often look like ties.")
    else:
        gap = abs(args.gap)
        if gap == 0 or gap > rate:
            raise bad("--gap must be non-zero and at most the disagreement rate")
        need = questions_needed(gap, rate, args.power, args.alpha)
        result.update(gap=gap, questions_needed=need)
        if args.json:
            _out(to_json(result))
        else:
            _out(f"To detect a {100 * gap:.1f}-point gap at {rate:.1%} disagreement with"
                 f" {args.power:.0%} power (alpha={args.alpha:g}), you need about {need}"
                 " paired questions.")
    if "from_runs" in result and not args.json:
        est = result["from_runs"]
        _out(f"(Estimated from runs: metric {est['metric']}, {est['disagreements']} of"
             f" {est['paired_questions']} questions differ; observed gap"
             f" {100 * est['observed_gap']:+.1f} points.)")
    return EXIT_OK


# --- parser ---------------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="osel",
        description="Reproducible, local-first evaluation runs.",
        epilog="Exit codes: 0 ok, 1 regression, 2 invalid input, 3 internal error.",
    )
    p.add_argument("--version", action="version", version=f"osel {__version__}")
    p.add_argument(
        "--store", default=".osel/runs", help="run store directory (default: .osel/runs)"
    )
    sub = p.add_subparsers(dest="command", required=True, metavar="COMMAND")

    ds = sub.add_parser("dataset", help="dataset commands").add_subparsers(
        dest="sub", required=True, metavar="SUBCOMMAND"
    )
    v = ds.add_parser("validate", help="validate a dataset file against the schema")
    v.add_argument("path")
    v.add_argument("--encoding", default="utf-8")
    v.add_argument("--json", action="store_true", help="machine-readable output")
    v.set_defaults(func=cmd_dataset_validate)

    ev = sub.add_parser("eval", help="evaluation commands").add_subparsers(
        dest="sub", required=True, metavar="SUBCOMMAND"
    )
    r = ev.add_parser("run", help="execute a configured evaluation and store the run")
    r.add_argument("config", help="evaluation config (.yaml/.yml/.json)")
    r.add_argument("--output", "-o", help="also write the run record to this path")
    r.add_argument("--name", help="override the run name")
    r.add_argument("--json", action="store_true")
    r.add_argument("--quiet", action="store_true", help="print only the saved-run line")
    r.set_defaults(func=cmd_eval_run)

    im = sub.add_parser("import", help="import results from other evaluation tools").add_subparsers(
        dest="import_command", required=True, metavar="SOURCE"
    )
    le = im.add_parser(
        "lm-eval",
        help="import an lm-evaluation-harness --log_samples file (samples_<task>_<time>.jsonl)",
    )
    le.add_argument("samples", help="per-sample JSONL file written by lm-eval --log_samples")
    le.add_argument(
        "--metric", action="append",
        help="lm-eval metric to import (repeatable); optional if the file has exactly one",
    )
    le.add_argument("--filter", help="lm-eval filter to use, e.g. strict-match (needed if several)")
    le.add_argument(
        "--lower-is-better", action="append", metavar="METRIC",
        help="imported metric where lower is better (repeatable)",
    )
    le.add_argument("--name", help="run name (default: the file name)")
    le.add_argument("-o", "--output", help="also write the run record to this path")
    le.add_argument("--json", action="store_true", help="print a JSON summary")
    le.set_defaults(func=cmd_import_lm_eval)
    pf = im.add_parser(
        "promptfoo",
        help="import one (prompt, provider) column of a promptfoo `eval -o results.json` file",
    )
    pf.add_argument("results", help="results file written by promptfoo eval -o results.json")
    pf.add_argument("--prompt", help="prompt label (or ID) of the column to import")
    pf.add_argument("--provider", help="provider ID or label of the column to import")
    pf.add_argument("--column", type=int, metavar="N", help="column index (promptfoo promptIdx)")
    pf.add_argument("--name", help="run name (default: the file name)")
    pf.add_argument("-o", "--output", help="also write the run record to this path")
    pf.add_argument("--json", action="store_true", help="print a JSON summary")
    pf.set_defaults(func=cmd_import_promptfoo)
    de = im.add_parser(
        "deepeval",
        help="import a DeepEval test run (test_run_<time>.json from DEEPEVAL_RESULTS_FOLDER, "
        "or .deepeval/.latest_run_full.json)",
    )
    de.add_argument("results", help="DeepEval test-run JSON file")
    de.add_argument(
        "--lower-is-better", action="append", metavar="METRIC",
        help="DeepEval metric whose score is better when lower (repeatable; default: higher is better)",
    )
    de.add_argument(
        "--higher-is-better", action="append", metavar="METRIC",
        help="state that METRIC is better when higher and skip the threshold check (repeatable)",
    )
    de.add_argument("--name", help="run name (default: the file name)")
    de.add_argument("-o", "--output", help="also write the run record to this path")
    de.add_argument("--json", action="store_true", help="print a JSON summary")
    de.set_defaults(func=cmd_import_deepeval)
    lv = im.add_parser(
        "lighteval",
        help="import a Hugging Face lighteval details file (details_<task>_<time>.parquet)",
    )
    lv.add_argument(
        "details",
        help="per-sample details file written by lighteval --save-details (Parquet; needs "
        "osel[lighteval]) or a JSON Lines export of its rows",
    )
    lv.add_argument(
        "--metric", action="append",
        help="lighteval metric to import (repeatable); optional if the file has exactly one",
    )
    lv.add_argument(
        "--lower-is-better", action="append", metavar="METRIC",
        help="imported metric where lower is better (repeatable)",
    )
    lv.add_argument("--name", help="run name (default: the file name)")
    lv.add_argument("-o", "--output", help="also write the run record to this path")
    lv.add_argument("--json", action="store_true", help="print a JSON summary")
    lv.set_defaults(func=cmd_import_lighteval)

    ex = sub.add_parser("export", help="write a run in another tool's format").add_subparsers(
        dest="export_command", required=True, metavar="FORMAT"
    )
    hf = ex.add_parser(
        "hf-eval-results",
        help="write a Hugging Face .eval_results YAML file locally (never uploads)",
    )
    hf.add_argument("run", help="run ID, prefix, 'latest' or file path")
    hf.add_argument("--model", required=True, metavar="ORG/NAME", help="Hub id of the model evaluated")
    hf.add_argument("--dataset", required=True, metavar="ORG/NAME",
                    help="Hub id of the benchmark dataset")
    hf.add_argument("--task", required=True, metavar="ID",
                    help="task id, as defined in the benchmark's eval.yaml")
    hf.add_argument("--scale", required=True, choices=["percent", "as-is"],
                    help="percent: multiply a 0-1 score by 100; as-is: leave it. Match the leaderboard")
    hf.add_argument("--output", "-o", required=True, metavar="FILE.yaml", help="file to write")
    hf.add_argument("--metric", help="metric to export; optional if the run has exactly one")
    hf.add_argument("--dataset-revision", metavar="SHA", help="git SHA of the benchmark dataset used")
    hf.add_argument("--date", help="when the model was evaluated: 2026-01-15 or 2026-01-15T10:30:00Z")
    hf.add_argument("--source-url", metavar="URL", help="link to logs, a paper or the full run")
    hf.add_argument("--source-name", metavar="TEXT", help="display name for --source-url")
    hf.add_argument("--notes", help="evaluation setup, e.g. '5-shot, no tools'; put before osel's notes")
    hf.add_argument("--card", metavar="FILE.md", help="write the model card block here, not to stdout")
    hf.add_argument("--allow-errors", action="store_true",
                    help="export even if some examples could not be scored (stated in the notes)")
    hf.add_argument("--force", action="store_true", help="replace existing files")
    hf.set_defaults(func=cmd_export_hf)

    rn = sub.add_parser("run", help="inspect stored runs").add_subparsers(
        dest="sub", required=True, metavar="SUBCOMMAND"
    )
    s = rn.add_parser("show", help="show a stored run (ID, unique prefix, 'latest' or path)")
    s.add_argument("run")
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=cmd_run_show)
    ls = rn.add_parser("list", help="list stored run IDs")
    ls.add_argument("--json", action="store_true", help="machine-readable run list")
    ls.set_defaults(func=cmd_run_list)

    c = sub.add_parser("compare", help="compare two compatible runs")
    c.add_argument("baseline", help="run ID, prefix, 'latest' or file path")
    c.add_argument("current", help="run ID, prefix, 'latest' or file path")
    c.add_argument(
        "--allow-incompatible", action="store_true",
        help="show aggregate deltas even if dataset/metric versions differ (no paired stats)",
    )
    c.add_argument("--json", action="store_true")
    c.add_argument(
        "--paired-method", choices=["bootstrap", "auto"], default="bootstrap",
        help="paired interval: bootstrap (default) or auto (exact interval for 0/1 metrics)",
    )
    c.set_defaults(func=cmd_compare)

    cr = sub.add_parser(
        "compare-repeated",
        help="compare several baseline runs with several current runs (run-to-run noise)",
    )
    cr.add_argument("--baseline", nargs="+", required=True, metavar="RUN",
                    help="baseline runs: IDs, prefixes or file paths")
    cr.add_argument("--current", nargs="+", required=True, metavar="RUN",
                    help="current runs: IDs, prefixes or file paths")
    cr.add_argument("--json", action="store_true")
    cr.set_defaults(func=cmd_compare_repeated)

    rp = sub.add_parser("report", help="export a report for a run")
    rp.add_argument("run")
    rp.add_argument("--format", choices=["json", "text", "markdown"], default="text")
    rp.add_argument("--full", action="store_true", help="JSON: include per-example results")
    rp.add_argument("--output", "-o")
    rp.set_defaults(func=cmd_report)

    ck = sub.add_parser("check", help="CI regression check: exit 1 if a metric degraded")
    ck.add_argument("--baseline", required=True, help="baseline run: ID, prefix, 'latest' or file path")
    ck.add_argument("--current", required=True, help="current run: ID, prefix, 'latest' or file path")
    ck.add_argument(
        "--tolerance", type=float, default=0.0,
        help="allowed absolute degradation of each metric mean (default 0)",
    )
    ck.add_argument(
        "--max-drop", action="append", default=[], metavar="METRIC=VALUE",
        help="per-metric allowed degradation; repeatable",
    )
    ck.add_argument(
        "--paired-method", choices=["bootstrap", "auto"], default="bootstrap",
        help="paired interval: bootstrap (default) or auto (exact interval for 0/1 metrics)",
    )
    ck.add_argument(
        "--require-ci", action="store_true",
        help="only fail when the paired confidence interval also excludes zero",
    )
    ck.add_argument(
        "--p-adjust", choices=["none", "holm"], default="none",
        help="with --require-ci, also require a Holm-adjusted p-value below alpha (default: none)",
    )
    ck.add_argument(
        "--max-new-errors", type=int, default=0, metavar="N",
        help="allowed increase in failed examples per metric before failing (default 0)",
    )
    ck.add_argument(
        "--missing-baseline", choices=["fail", "warn"], default="fail",
        help="what to do if the baseline does not exist yet (default fail)",
    )
    ck.add_argument("--json", action="store_true")
    ck.set_defaults(func=cmd_check)

    pw = sub.add_parser(
        "power",
        help="how big an accuracy gap a benchmark can resolve (exact McNemar power)",
    )
    pw.add_argument("--questions", type=int, metavar="N",
                    help="number of paired questions; prints the minimum detectable gap")
    pw.add_argument("--gap", type=float, metavar="G",
                    help="accuracy gap as a fraction (0.02 = 2 points); prints questions needed")
    pw.add_argument("--disagreement", type=float, metavar="R",
                    help="fraction of questions on which the two systems' 0/1 scores differ")
    pw.add_argument("--from-runs", nargs=2, metavar=("BASELINE", "CURRENT"),
                    help="estimate the disagreement rate from two runs (IDs or file paths)")
    pw.add_argument("--metric", help="0/1 metric to use with --from-runs")
    pw.add_argument("--power", type=float, default=0.8, help="target power (default 0.8)")
    pw.add_argument("--alpha", type=float, default=0.05, help="test level (default 0.05)")
    pw.add_argument("--json", action="store_true")
    pw.set_defaults(func=cmd_power)

    ag = sub.add_parser(
        "agreement",
        help="how well two raters agree on the same items (e.g. human labels vs an LLM judge)",
    )
    ag.add_argument("a", metavar="A", help="run file / run ID, or label file (JSON object, array or JSONL)")
    ag.add_argument("b", metavar="B", help="second run or label file, keyed by the same example IDs")
    ag.add_argument("--metric", help="metric to read from run files (needed if a run has several)")
    ag.add_argument("--field", default="label",
                    help="label field in JSON array / JSONL label files (default: label)")
    ag.add_argument("--kind", choices=["auto", "categorical", "ordinal", "numeric"], default="auto",
                    help="label type (default auto: text or 0/1 = categorical, <=10 integer"
                         " levels = ordinal, else numeric)")
    ag.add_argument("--reference", choices=["a", "b"],
                    help="treat A or B as ground truth: adds sensitivity/specificity of the other")
    ag.add_argument("--positive", metavar="LABEL",
                    help="positive label for --reference and binary summaries (default 1 for 0/1)")
    ag.add_argument("--names", nargs=2, metavar=("NAME_A", "NAME_B"),
                    help="display names (default: file names or run names)")
    ag.add_argument("--confidence", type=float, default=0.95, help="interval level (default 0.95)")
    ag.add_argument("--resamples", type=int, default=1000, help="bootstrap resamples (default 1000)")
    ag.add_argument("--seed", type=int, default=0, help="bootstrap seed (default 0)")
    ag.add_argument("--json", action="store_true")
    ag.set_defaults(func=cmd_agreement)
    return p


def main(argv: Sequence[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(errors="replace")
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except OselError as exc:
        _err(f"error: {exc}")
        return exc.exit_code
    except KeyboardInterrupt:
        _err("interrupted")
        return EXIT_INTERNAL_ERROR
    except Exception as exc:  # noqa: BLE001
        _err(f"internal error: {type(exc).__name__}: {exc}")
        _err("This is a bug in osel. Please report it (remove any secrets from the output).")
        if os.environ.get("OSEL_DEBUG"):
            traceback.print_exc()
        return EXIT_INTERNAL_ERROR


if __name__ == "__main__":
    raise SystemExit(main())
