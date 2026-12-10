"""Exercise 3 solution: list examples whose score changed between two run records.

Usage:  python changed_examples.py baseline.json candidate_v2.json [metric]
Reads only the run-record JSON (docs/run-record.md); does not import osel.
"""

import json
import sys


def scores(path, metric):
    with open(path, encoding="utf-8") as f:
        record = json.load(f)
    return {ex["id"]: ex["scores"].get(metric) for ex in record["examples"]}


def main(argv):
    base_path, cur_path = argv[1], argv[2]
    metric = argv[3] if len(argv) > 3 else "exact_match"
    base, cur = scores(base_path, metric), scores(cur_path, metric)
    fixed = sorted(i for i in base if base[i] == 0.0 and cur.get(i) == 1.0)
    broken = sorted(i for i in base if base[i] == 1.0 and cur.get(i) == 0.0)
    print(f"fixed  ({len(fixed)}): {' '.join(fixed)}")
    print(f"broken ({len(broken)}): {' '.join(broken)}")


if __name__ == "__main__":
    main(sys.argv)
