"""Regenerate the Phoenix and Langfuse fixtures (needs pandas; run once, output is committed).

    python tests/fixtures/make_phoenix_langfuse.py tests/fixtures

No real export files from either platform were found in public repositories, so these are built
from the platforms' own source:

- Phoenix records follow ``get_experiment_json`` / ``get_experiment_csv`` in
  ``src/phoenix/server/api/routers/v1/experiments.py`` (Arize-ai/phoenix at 3e607da, 2026-12-22)
  and the assertions in ``tests/unit/server/api/routers/v1/test_experiments.py``. The CSV is
  written with pandas exactly as the server does (``DataFrame.from_records(...).to_csv(index=False)``).
- Langfuse items follow ``ExperimentItem`` and ``ScoreV3`` in
  ``fern/apis/server/definition/experiments.yml`` / ``scores.yml`` (langfuse/langfuse) as
  serialized by the Python SDK's ``item.json()`` (camelCase aliases).
"""

import base64
import json
import sys
from pathlib import Path

import pandas as pd

QUESTIONS = [
    ("What is the capital of France?", "Paris"), ("What is 7 x 8?", "56"),
    ("Who wrote Hamlet?", "Shakespeare"), ("Boiling point of water in C?", "100"),
    ("Largest planet?", "Jupiter"), ("Chemical symbol for gold?", "Au"),
    ("Square root of 81?", "9"), ("Capital of Japan?", "Tokyo"),
    ("How many continents?", "7"), ("Author of 1984?", "Orwell"),
    ("Fastest land animal?", "Cheetah"), ("Smallest prime?", "2"),
    ("Capital of Canada?", "Ottawa"), ("H2O is?", "Water"),
    ("Days in a leap year?", "366"), ("Painter of the Mona Lisa?", "da Vinci"),
    ("Speed of light (km/s, approx)?", "300000"), ("Capital of Kenya?", "Nairobi"),
    ("Freezing point of water in F?", "32"), ("Longest river?", "Nile"),
]
N = len(QUESTIONS)
# Correct/incorrect per example: baseline 12/20, current 18/20, with 2 worse and 8 better.
BASE = [1] * 12 + [0] * 8
CUR = [0, 0] + [1] * 18
# 5 examples x 3 repetitions: correct per repetition.
REP_OK = [[1, 1, 1], [1, 0, 1], [0, 0, 1], [1, 1, 0], [0, 0, 0]]
REL_B = [round(0.5 + 0.025 * i, 3) for i in range(N)]
REL_C = [round(0.55 + 0.02 * i, 3) for i in range(N)]


def dump(obj: object) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=2) + "\n"


def gid(i: int) -> str:
    return base64.b64encode(f"DatasetExample:{i}".encode()).decode()


def ts(i: int, rep: int = 1, off: int = 0) -> str:
    return f"2026-12-20T10:{i:02d}:{rep * 7 + off:02d}.123456+00:00"


def annotation(name, label, score, i, rep=1):
    return {
        "name": name, "annotator_kind": "LLM", "label": label, "score": score,
        "explanation": f"{name} judged {label}", "trace_id": f"eval{i:02d}{rep}{name[:3]}",
        "error": None, "metadata": {}, "start_time": ts(i, rep, 1), "end_time": ts(i, rep, 2),
    }


def phoenix_run(i, rep, ok, relevance, tone, error=None):
    q, a = QUESTIONS[i]
    anns = [] if error else [
        annotation("correctness", "correct" if ok else "incorrect", float(ok), i, rep),
        annotation("relevance", None, relevance, i, rep),
        annotation("tone", tone, None, i, rep),
    ]
    return {
        "example_id": gid(i + 1), "repetition_number": rep,
        "input": {"question": q}, "reference_output": {"answer": a},
        "output": None if error else (a if ok else "I am not sure"),
        "error": error, "latency_ms": 812.5 + i,
        "start_time": ts(i, rep), "end_time": ts(i, rep, 1), "trace_id": f"trace{i:02d}{rep}",
        "prompt_token_count": 31 + i, "completion_token_count": None if error else 6,
        "annotations": anns,
    }


def to_csv(runs, path: Path) -> None:
    """Mirror get_experiment_csv (the revision metadata is not in the JSON export: use {})."""
    records = []
    for r in runs:
        out = r["output"]
        rec = {
            "example_id": r["example_id"], "repetition_number": r["repetition_number"],
            "input": json.dumps(r["input"]), "reference_output": json.dumps(r["reference_output"]),
            "output": json.dumps(out) if isinstance(out, dict) else out,
            "metadata": json.dumps({}), "error": r["error"], "latency_ms": r["latency_ms"],
            "start_time": r["start_time"], "end_time": r["end_time"], "trace_id": r["trace_id"],
            "prompt_token_count": r["prompt_token_count"],
            "completion_token_count": r["completion_token_count"],
        }
        for a in r["annotations"]:
            p = f"annotation_{a['name']}"
            rec.update({
                f"{p}_label": a["label"], f"{p}_score": a["score"],
                f"{p}_explanation": a["explanation"], f"{p}_metadata": json.dumps(a["metadata"]),
                f"{p}_annotator_kind": a["annotator_kind"], f"{p}_trace_id": a["trace_id"],
                f"{p}_error": a["error"], f"{p}_start_time": a["start_time"],
                f"{p}_end_time": a["end_time"],
            })
        records.append(rec)
    path.write_bytes(pd.DataFrame.from_records(records).to_csv(index=False).encode())


def lf_score(name, dtype, value, string_value, i, run):
    s = {
        "dataType": dtype, "value": value, "id": f"sc-{run}-{i:02d}-{name}",
        "projectId": "proj-demo", "name": name, "source": "EVAL",
        "timestamp": f"2026-12-20T11:{i:02d}:05.000Z", "environment": "default",
        "createdAt": f"2026-12-20T11:{i:02d}:05.100Z",
        "updatedAt": f"2026-12-20T11:{i:02d}:05.100Z",
        "comment": None, "configId": None, "metadata": {}, "authorUserId": None,
        "queueId": None, "subject": {"type": "TRACE", "traceId": f"tr-{run}-{i:02d}"},
    }
    if string_value is not None:
        s["stringValue"] = string_value
    return s


def lf_item(i, run, run_id, ok, helpful, level="DEFAULT"):
    q, a = QUESTIONS[i]
    verdict = "pass" if ok else "fail"
    scores = [] if level == "ERROR" else [
        lf_score("exact_match", "BOOLEAN", ok, "True" if ok else "False", i, run),
        lf_score("helpfulness", "NUMERIC", helpful, None, i, run),
        lf_score("verdict", "CATEGORICAL", 1.0 if ok else 0.0, verdict, i, run),
        lf_score("judge_notes", "TEXT", None, "looks fine", i, run),
    ]
    return {
        "id": f"obs-{run}-{i:02d}", "traceId": f"tr-{run}-{i:02d}",
        "startTime": f"2026-12-20T11:{i:02d}:00.000Z",
        "endTime": f"2026-12-20T11:{i:02d}:01.000Z",
        "level": level, "environment": "sdk-experiment",
        "experimentId": run_id, "experimentName": run,
        "experimentItemId": f"cm4item{i:04d}", "experimentDatasetId": "cm4dataset0001",
        "experimentItemVersion": "2026-12-01T09:00:00.000Z",
        "input": {"question": q}, "output": a if ok else "not sure", "expectedOutput": a,
        "scores": scores,
    }


def main(out: Path) -> None:
    px, lf = out / "phoenix", out / "langfuse"
    px.mkdir(parents=True, exist_ok=True)
    lf.mkdir(parents=True, exist_ok=True)

    tone = ["neutral" if i % 3 == 0 else "friendly" for i in range(N)]
    base = [phoenix_run(i, 1, BASE[i], REL_B[i], tone[i]) for i in range(N)]
    cur = [
        phoenix_run(i, 1, CUR[i], REL_C[i], tone[i],
                    error="openai.RateLimitError: 429" if i == 19 else None)
        for i in range(N)
    ]
    # One failed evaluation in the current run: correctness errored on example 4.
    cur[3]["annotations"][0].update(
        label=None, score=None, explanation=None, error="LLM judge returned unparseable output"
    )
    (px / "experiment_baseline.json").write_text(dump(base), encoding="utf-8", newline="\n")
    (px / "experiment_current.json").write_text(dump(cur), encoding="utf-8", newline="\n")
    to_csv(base, px / "experiment_baseline.csv")
    reps = [
        phoenix_run(i, rep, REP_OK[i][rep - 1], 0.6, "friendly")
        for i in range(5) for rep in (1, 2, 3)
    ]
    (px / "experiment_repetitions.json").write_text(dump(reps), encoding="utf-8", newline="\n")

    lf_base = [lf_item(i, "qa-baseline", "exp-base-0001", bool(BASE[i]), REL_B[i])
               for i in range(N)]
    lf_cur = [lf_item(i, "qa-candidate", "exp-cand-0002", bool(CUR[i]), REL_C[i],
                      level="ERROR" if i == 19 else "DEFAULT") for i in range(N)]
    (lf / "items_baseline.jsonl").write_text(
        "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in lf_base),
        encoding="utf-8", newline="\n",
    )
    (lf / "items_current.json").write_text(
        dump({"data": lf_cur, "meta": {}}), encoding="utf-8", newline="\n"
    )


if __name__ == "__main__":
    main(Path(sys.argv[1]))
