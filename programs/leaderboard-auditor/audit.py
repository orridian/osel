"""Which SWE-bench Verified entries are statistically tied with the one ranked first?

Downloads each entry's list of solved tasks from the public SWE-bench/experiments repository, compares every
entry with the first one using osel's exact paired test, and writes a table with its source commit.

    python programs/leaderboard-auditor/audit.py --out build/leaderboard

This is a maintainer script. The osel package itself makes no network calls.
"""

from __future__ import annotations

import argparse
import concurrent.futures as cf
import csv
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

import yaml

from osel.stats import paired_binary, wilson

REPO = "SWE-bench/experiments"
FOLDER = "evaluation/verified"
TASKS = 500  # SWE-bench Verified has 500 tasks; a task missing from "resolved" was not solved
MAX_BYTES = 5_000_000


def get(url: str) -> bytes:
    headers = {"User-Agent": "leaderboard-auditor"}
    if url.startswith("https://api.github.com/") and os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=60) as r:  # noqa: S310
        data: bytes = r.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError(f"unexpectedly large file: {url}")
    return data


def clean(name: object) -> str:
    """Names come from strangers: keep them on one line, with nothing that Markdown or HTML would act on."""
    return re.sub(r"[^\w .,+()/:&-]", " ", str(name)).strip()[:90] or "unnamed"


def solved_tasks(base: str) -> list[str]:
    """Most entries list the solved tasks in one file; the mini-SWE-agent entries have one record per task."""
    try:
        data = json.loads(get(f"{base}/results/results.json"))
        solved = data.get("resolved") if isinstance(data, dict) else None
    except urllib.error.HTTPError as e:
        e.close()
        if e.code != 404:
            raise
        data = json.loads(get(f"{base}/per_instance_details.json"))
        if not isinstance(data, dict) or len(data) != TASKS:
            raise ValueError(f"the task records do not cover {TASKS} tasks") from None
        solved = [k for k, v in data.items() if v["resolved"] is True]
    if not isinstance(solved, list) or not solved or not all(isinstance(x, str) for x in solved):
        raise ValueError("no list of solved tasks")
    if len(set(solved)) > TASKS:
        raise ValueError(f"more than {TASKS} solved tasks")
    return sorted(set(solved))


def entry(commit: str, folder: str) -> dict[str, Any]:
    base = f"https://raw.githubusercontent.com/{REPO}/{commit}/{FOLDER}/{folder}"
    solved = solved_tasks(base)
    try:
        meta = yaml.safe_load(get(f"{base}/metadata.yaml"))
    except urllib.error.HTTPError as e:
        e.close()
        if e.code != 404:
            raise
        meta = None
    except (ValueError, yaml.YAMLError):
        meta = None
    info = meta.get("info") if isinstance(meta, dict) else None
    if not isinstance(info, dict):
        info = {}
    stated = info.get("resolved")
    if isinstance(stated, (int, float)) and abs(stated - 100 * len(solved) / TASKS) > 0.25:
        raise ValueError(f"states {stated}% but its task list gives {100 * len(solved) / TASKS:.1f}%")
    name = clean(info.get("name") or folder)
    return {"folder": folder, "name": name, "date": folder[:8], "solved": solved}


def fetch(commit: str | None) -> tuple[str, list[dict[str, Any]], dict[str, str]]:
    api = f"https://api.github.com/repos/{REPO}"
    commit = commit or json.loads(get(f"{api}/commits?path={FOLDER}&per_page=1"))[0]["sha"]
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("the commit must be a full 40-character SHA")
    listing = json.loads(get(f"{api}/contents/{FOLDER}?ref={commit}"))
    folders = [x["name"] for x in listing if x["type"] == "dir" and re.fullmatch(r"[\w.+-]+", x["name"])]
    good, skipped = [], {}
    with cf.ThreadPoolExecutor(8) as pool:
        jobs = {f: pool.submit(entry, commit, f) for f in folders}
        for f, job in jobs.items():
            try:
                good.append(job.result())
            except urllib.error.HTTPError as e:
                if e.code != 404:  # a network problem must stop the run, not look like missing data
                    raise
                skipped[f] = "it has no results file"
            except (ValueError, KeyError, TypeError) as e:
                skipped[f] = f"{type(e).__name__}: {e}"[:120]
    return commit, good, skipped


def compare(entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Every entry against the first one. Only the order of `entries` with equal scores depends on their name."""
    ranked = sorted(entries, key=lambda e: (-len(e["solved"]), e["folder"]))
    tasks = sorted({t for e in ranked for t in e["solved"]})
    if len(tasks) > TASKS:
        raise ValueError(f"the entries name {len(tasks)} different tasks, more than {TASKS}")
    # Tasks that nobody solved count too: they are 0 for both sides.
    rest = [0.0] * (TASKS - len(tasks))
    top = set(ranked[0]["solved"])
    rows = []
    for rank, e in enumerate(ranked, 1):
        mine, n = set(e["solved"]), len(e["solved"])
        ci = wilson(n, TASKS)
        r = paired_binary([float(t in mine) for t in tasks] + rest, [float(t in top) for t in tasks] + rest)
        if r is None:
            raise ValueError("there are no tasks")
        rows.append({
            "rank": rank, "entry": e["name"], "submitted": e["date"], "folder": e["folder"], "solved": n,
            "percent": round(100 * n / TASKS, 1), "ci_low": round(100 * ci.low, 1), "ci_high": round(100 * ci.high, 1),
            "only_first_solved": r.discordant_c, "only_this_solved": r.discordant_b,
            "p": float(f"{r.mcnemar_p:.4g}"), "tied": rank == 1 or r.mcnemar_p >= 0.05,
        })
    return rows


def page(rows: list[dict[str, Any]], commit: str, skipped: dict[str, str]) -> str:
    tied = [r for r in rows if r["tied"]]
    others = len(tied) - 1
    same = sum(r["solved"] == rows[0]["solved"] for r in rows)
    lines = [
        "---",
        'title: "SWE-bench Verified: who is statistically tied with #1?"',
        f'description: "{len(rows)} public SWE-bench Verified entries compared task by task with the first one, '
        'using an exact paired test."',
        "---",
        "",
        "# SWE-bench Verified: who is tied with #1?",
        "",
        f"**{others} of the other {len(rows) - 1} entries cannot be separated from the first one** at the 5% level. "
        f"The lowest-ranked tied entry is number {max(r['rank'] for r in tied)}, "
        f"{(rows[0]['solved'] - min(r['solved'] for r in tied)) / TASKS:.1%} behind."
        if others else "**No other entry is tied with the first one** at the 5% level.",
        "",
        "Tied does not mean equally good. It means that these results cannot tell which one is better.",
        "",
        "| Rank | Entry | Submitted | Solved | 95% interval | Only #1 solved | Only this solved | McNemar p |",
        "|---:|---|---|---:|---:|---:|---:|---:|",
    ]
    for r in tied:
        day = f"{r['submitted'][:4]}-{r['submitted'][4:6]}-{r['submitted'][6:]}"
        p = "–" if r["rank"] == 1 else "<0.001" if r["p"] < 0.001 else f"{r['p']:.3f}"
        lines.append(
            f"| {r['rank']} | {r['entry']} | {day} | {r['percent']:.1f}% | {r['ci_low']:.1f}–{r['ci_high']:.1f}% "
            f"| {r['only_first_solved'] if r['rank'] > 1 else '–'} | {r['only_this_solved'] if r['rank'] > 1 else '–'} | {p} |"
        )
    lines += [
        "",
        "## How to read this",
        "",
        "- Each entry is compared with #1 on the same 500 tasks, with an exact McNemar test.",
        "- The tests are not corrected for the number of comparisons. #1 was also picked because it scored highest, "
        "which makes it look a little better than it is. Both make the tied group, if anything, too small.",
        *([f"- {same} entries share the highest score. The one submitted first is used as #1."] if same > 1 else []),
        "- An entry is a model together with its agent, so this does not rank models alone.",
        "- One run per entry. Running the same system again would change its score, and this table does not include that.",
        "- A task that an entry does not list as solved counts as not solved, also when it crashed.",
        "",
        "## Source",
        "",
        f"Public results from [{REPO}](https://github.com/{REPO}/tree/{commit}/{FOLDER}), "
        f"commit `{commit[:12]}`: "
        f"{len(rows)} entries read. {len(skipped)} left out, because their task list is missing "
        "or does not match the score they state. "
        "The lists themselves are not copied here. osel is not affiliated with SWE-bench.",
        "",
        "Rebuild this page:",
        "",
        "```bash",
        f"python programs/leaderboard-auditor/audit.py --commit {commit} --out build/leaderboard",
        "```",
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Compare every SWE-bench Verified entry with the first one.")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--commit", help="use this commit of the source instead of the newest")
    a = p.parse_args(argv)
    commit, entries, skipped = fetch(a.commit)
    if len(entries) < 2 or len(skipped) > len(entries):
        print(f"Too little data: {len(entries)} entries read, {len(skipped)} skipped", file=sys.stderr)
        return 1
    rows = compare(entries)
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "swe-bench-ties.md").write_text(page(rows, commit, skipped), encoding="utf-8", newline="\n")
    with (a.out / "swe-bench-verified.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} entries, {sum(r['tied'] for r in rows) - 1} tied with #1, commit {commit[:12]}")
    for k, why in skipped.items():
        print(f"skipped {k}: {why}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
