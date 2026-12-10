"""Empirical coverage of osel's paired percentile-bootstrap CI for Bernoulli (0/1) metrics.

Stdlib + osel only, fully seeded, runs in well under a minute on a laptop.

Model: each example yields a pair (baseline, current) of 0/1 scores drawn i.i.d. from a joint
distribution with cell probabilities p11, p10, p01, p00. The true mean paired difference is
p01 - p10. For each scenario and sample size we draw ``REPS`` datasets, call
``osel.stats.paired_difference`` exactly as ``osel compare`` does, and count how often the
interval contains the true difference.

This is a small, exploratory check, not a validation. Monte Carlo standard error of each
coverage estimate is about sqrt(c(1-c)/REPS) (~1.5 percentage points at c=0.95, REPS=200).

Usage:  python operations/acceleration/statistics/coverage_sim.py [--reps N] [--resamples B]
"""

from __future__ import annotations

import argparse
import math
import random
import time

from osel import stats

# name: (p11, p10, p01, p00)
SCENARIOS: dict[str, tuple[float, float, float, float]] = {
    "null, acc~0.70, 20% discordant": (0.60, 0.10, 0.10, 0.20),
    "+5pt, acc~0.70, 15% discordant": (0.625, 0.05, 0.10, 0.225),
    "null, acc~0.95, 4% discordant": (0.93, 0.02, 0.02, 0.03),
}
SIZES = (10, 30, 100, 300)


def draw(rng: random.Random, cells: tuple[float, float, float, float], n: int):
    pairs = rng.choices([(1, 1), (1, 0), (0, 1), (0, 0)], weights=cells, k=n)
    return [float(b) for b, _ in pairs], [float(c) for _, c in pairs]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=200)
    ap.add_argument("--resamples", type=int, default=500)
    ap.add_argument("--confidence", type=float, default=0.95)
    ap.add_argument("--seed", type=int, default=20261209)
    args = ap.parse_args()

    rng = random.Random(args.seed)  # noqa: S311 - simulation, not cryptography
    t0 = time.perf_counter()
    print(
        f"reps={args.reps} resamples={args.resamples} confidence={args.confidence} seed={args.seed}"
    )
    header = ('scenario', 'n', 'coverage', 'mc_se', 'zero_width', 'mean_width')
    print("{:34s} {:>4s} {:>9s} {:>6s} {:>10s} {:>10s}".format(*header))
    for name, cells in SCENARIOS.items():
        true_diff = cells[2] - cells[1]
        for n in SIZES:
            covered = zero_width = 0
            widths = 0.0
            for r in range(args.reps):
                base, cur = draw(rng, cells, n)
                pd = stats.paired_difference(
                    base, cur, confidence=args.confidence, n_resamples=args.resamples, seed=r
                )
                assert pd is not None and pd.interval is not None
                iv = pd.interval
                covered += iv.low <= true_diff <= iv.high
                zero_width += (iv.high - iv.low) <= 1e-12
                widths += iv.high - iv.low
            c = covered / args.reps
            se = math.sqrt(c * (1 - c) / args.reps)
            print(
                f"{name:34s} {n:4d} {c:9.3f} {se:6.3f} {zero_width / args.reps:10.3f} "
                f"{widths / args.reps:10.3f}"
            )
    print(f"elapsed {time.perf_counter() - t0:.1f}s")


if __name__ == "__main__":
    main()
