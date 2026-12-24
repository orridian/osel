---
title: "SWE-bench Verified: who is statistically tied with #1?"
description: "173 public SWE-bench Verified entries compared task by task with the first one, using an exact paired test."
---

# SWE-bench Verified: who is tied with #1?

**8 of the other 172 entries cannot be separated from the first one** at the 5% level. The lowest-ranked tied entry is number 9, 2.8% behind.

Tied does not mean equally good. It means that these results cannot tell which one is better.

| Rank | Entry | Submitted | Solved | 95% interval | Only #1 solved | Only this solved | McNemar p |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | Sonar Foundation Agent + Claude 4.5 Opus | 2025-12-05 | 79.2% | 75.4–82.5% | – | – | – |
| 2 | live-SWE-agent + Claude 4.5 Opus medium (20251101) | 2025-12-15 | 79.2% | 75.4–82.5% | 18 | 18 | 1.000 |
| 3 | TRAE + Doubao-Seed-Code | 2025-09-28 | 78.8% | 75.0–82.2% | 33 | 31 | 0.901 |
| 4 | OpenHands + Claude Opus 4.5 | 2025-11-27 | 77.6% | 73.7–81.0% | 22 | 14 | 0.243 |
| 5 | live-SWE-agent + Gemini 3 Pro Preview (2025-11-18) | 2025-11-20 | 77.4% | 73.5–80.8% | 29 | 20 | 0.253 |
| 6 | EPAM AI/Run Developer Agent v20250719 + Claude 4 Sonnet | 2025-08-04 | 76.8% | 72.9–80.3% | 36 | 24 | 0.155 |
| 7 | Atlassian Rovo Dev (2025-09-02) | 2025-09-02 | 76.8% | 72.9–80.3% | 33 | 21 | 0.134 |
| 8 | Claude 4.5 Opus (high) | 2026-02-17 | 76.8% | 72.9–80.3% | 28 | 16 | 0.096 |
| 9 | ACoder | 2025-08-19 | 76.4% | 72.5–79.9% | 41 | 27 | 0.114 |

## How to read this

- Each entry is compared with #1 on the same 500 tasks, with an exact McNemar test.
- The tests are not corrected for the number of comparisons. #1 was also picked because it scored highest, which makes it look a little better than it is. Both make the tied group, if anything, too small.
- 2 entries share the highest score. The one submitted first is used as #1.
- An entry is a model together with its agent, so this does not rank models alone.
- One run per entry. Running the same system again would change its score, and this table does not include that.
- A task that an entry does not list as solved counts as not solved, also when it crashed.

## Source

Public results from [SWE-bench/experiments](https://github.com/SWE-bench/experiments/tree/92c5a4f1cfe7a81345db140f055dc57b535b2f58/evaluation/verified), commit `92c5a4f1cfe7`: 173 entries read. 9 left out, because their task list is missing or does not match the score they state. The lists themselves are not copied here. osel is not affiliated with SWE-bench.

Rebuild this page:

```bash
python programs/leaderboard-auditor/audit.py --commit 92c5a4f1cfe7a81345db140f055dc57b535b2f58 --out build/leaderboard
```
