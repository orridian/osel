"""Convert BigCodeBench per-question results into the JSONL rows ``audit.py`` reads.

Source: https://huggingface.co/datasets/bigcode/bigcodebench-perf (revision
``249b3054d25ae61746e8fbe014782ebe4526f844``). It has two parquet files, ``complete`` and
``instruct``, with one row per model and one 0/1 column per question (``BigCodeBench/<n>``).
The dataset page states no licence, so the raw data is not committed. Download the two files and
run this script; only the audit results are published.

Writes ``bigcodebench-complete.jsonl`` and ``bigcodebench-instruct.jsonl`` to OUT_DIR, one line per
(model, question): ``{"benchmark_id": ..., "model": ..., "example_id": "BigCodeBench/4", "pass1": 1}``.

Usage::

    python bigcodebench_to_jsonl.py PARQUET_DIR OUT_DIR

PARQUET_DIR holds ``complete-00000-of-00001.parquet`` and ``instruct-00000-of-00001.parquet``.
Needs pyarrow (``pip install pyarrow``).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pyarrow.parquet as pq

SPLITS = ("complete", "instruct")


def convert(parquet: Path, benchmark_id: str, out: Path) -> int:
    table = pq.read_table(parquet).to_pydict()
    models = table.pop("Model")
    if len(set(models)) != len(models):
        raise ValueError(f"{parquet.name}: duplicate model names")
    rows = 0
    with out.open("w", encoding="utf-8") as f:
        for i, model in enumerate(models):
            for example_id in sorted(table):
                value = table[example_id][i]
                if value not in (0, 1):
                    raise ValueError(f"{parquet.name}: {model} / {example_id} is {value!r}, not 0 or 1")
                row = {"benchmark_id": benchmark_id, "model": model, "example_id": example_id, "pass1": value}
                f.write(json.dumps(row) + "\n")
                rows += 1
    return rows


def main(parquet_dir: str, out_dir: str) -> None:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    for split in SPLITS:
        name = f"bigcodebench-{split}"
        n = convert(Path(parquet_dir) / f"{split}-00000-of-00001.parquet", name, out / f"{name}.jsonl")
        print(f"{name}: {n} rows")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
