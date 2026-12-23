"""Turn a small pilot into a written plan: how many questions, and what rule decides.

    python plan.py --gap 0.05 --questions 700

Reads runs/pilot_v1.json and runs/pilot_v2.json, prints how many questions the gap needs, and
saves plan.json. Save the plan BEFORE running the full eval.
"""

import argparse
import json

import osel
from osel.stats import questions_needed, wilson

METRIC = "exact_match"


def disagreements(run_a, run_b):
    """(questions where exactly one of the two runs is right, questions answered by both)."""
    a, b = run_a.scores_by_id(METRIC), run_b.scores_by_id(METRIC)
    shared = a.keys() & b.keys()
    return sum(a[i] != b[i] for i in shared), len(shared)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Plan the full eval from a pilot.")
    parser.add_argument("--gap", type=float, required=True, help="smallest gap worth finding, e.g. 0.05")
    parser.add_argument("--questions", type=int, required=True, help="how many questions you will run")
    args = parser.parse_args(argv)

    differ, total = disagreements(osel.load_run("runs/pilot_v1.json"), osel.load_run("runs/pilot_v2.json"))
    likely = wilson(differ, total)
    print(f"Pilot: the prompts disagreed on {differ} of {total} questions ({differ / total:.1%}).")
    print(f"That is a small sample: rates from {likely.low:.1%} to {likely.high:.1%} fit it (95% interval).")
    print()
    print(f"Questions needed to find a {100 * args.gap:g}-point gap 80% of the time:")
    for label, rate in [("low", likely.low), ("pilot", differ / total), ("high", likely.high)]:
        if rate < args.gap:
            print(f"  {label:<6}{rate:>6.1%} disagreement  not possible: a gap cannot exceed this rate")
        else:
            print(f"  {label:<6}{rate:>6.1%} disagreement  {questions_needed(args.gap, rate):>6} questions")

    plan = {
        "metric": METRIC,
        "smallest_gap_worth_finding": args.gap,
        "questions": args.questions,
        "rule": "switch to v2 only if its paired 95% interval is entirely above 0; otherwise keep v1",
    }
    with open("plan.json", "w", encoding="utf-8") as f:
        json.dump(plan, f, indent=2)
    print(f"\nSaved plan.json: run {args.questions} new questions, then {plan['rule']}.")


if __name__ == "__main__":
    main()
