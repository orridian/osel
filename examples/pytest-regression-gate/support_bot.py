"""Stand-in for your LLM app. It replays SYNTHETIC recorded answers, so it needs no API key.

Replace `answer` with a call to your real app.
"""

import json
from functools import cache
from pathlib import Path

HERE = Path(__file__).parent
CURRENT_VERSION = "v2"  # the version under development; pytest tests this one by default


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


@cache
def _recorded(version):
    return {row["id"]: row["answer"] for row in read_jsonl(HERE / "answers" / f"{version}.jsonl")}


def answer(case, version):
    return _recorded(version)[case["id"]]
