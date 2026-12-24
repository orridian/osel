# Leaderboard auditor

Compares every readable public [SWE-bench Verified](https://github.com/SWE-bench/experiments) entry with the first one, task by task, and lists those that are statistically tied with it. The result is [this page](../../docs/swe-bench-ties.md).

```bash
pip install -e .
python programs/leaderboard-auditor/audit.py --out build/leaderboard
```

It takes a few seconds and downloads about 3 MB. Set `GITHUB_TOKEN` if GitHub limits your requests. `--commit SHA` repeats an older result exactly.

**Every Monday** a workflow runs it and attaches the new page and table to the run. It never changes the site by itself. A maintainer reads the difference and opens a pull request.

**Left out on purpose.** An entry is skipped, and named in the output, when it has no task list or when its list does not match the score it states.

**Why only this leaderboard?** The test needs to know which questions each system solved.

| Leaderboard | Why it is not here yet |
|---|---|
| 27 benchmarks in eval-arena | Already in the [leaderboard audit](../../research/leaderboard-audit/); its data has not changed since December 2025 |
| Chatbot Arena | Ranks by votes between pairs of models, so this test does not fit |
| Open LLM Leaderboard | No updates since March 2025 |
| LiveBench | Its public judgments were last updated in April 2025 |
| MathArena | Reserved as [first contributions](https://github.com/orridian/osel/issues?q=is%3Aissue+is%3Aopen+MathArena) |

The SWE-bench repository states no licence, so its lists are downloaded when needed and never copied here.
