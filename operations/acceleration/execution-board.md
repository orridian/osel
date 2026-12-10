# 30-day execution board, product backlog and 60-day roadmap

Ordered by the adoption chain: discover → understand → install → first success → return → recommend → contribute → maintain.

## Days 1–7 (week of 2026-12-09)
| # | Task | Owner | Needs human? | Status |
|---|---|---|---|---|
| 1 | Merge acceleration branch (docs fixes, metadata, robots, demos, tests) | Maintainer | **Yes**, review + merge | PR open |
| 2 | Release dry run: test #9 + #39 on a fork or tag `v0.1.0a2rc0` to TestPyPI | Agent prepares, maintainer approves | Yes | Not started |
| 3 | Release 0.1.0a2 (ships the statistical-safety fix, metadata, Markdown report) | Maintainer | **Yes**, PyPI gate | Blocked on 2 |
| 4 | Recruit 3–5 testers using `programs/testers/` | Maintainer | Yes, sending | Not started |
| 5 | Merge #32 when the license box is ticked | Maintainer | Yes | Waiting on contributor |

## Days 8–14
| 6 | Implement `osel.evaluate` against `tests/test_sdk_acceptance.py` (remove xfail) | Agent | Review | Ready |
| 7 | Export `find_regressions` / `config_from_mapping` (#27, could go to a contributor) | Contributor | — | Open issue |
| 8 | File the drafted issues from `contributors/issue-drafts.md` | Maintainer | Yes, public | Drafted |
| 9 | Send the first outreach emails (2/day) after parent review | Maintainer | **Yes** | Drafted |

## Days 15–30
| 10 | Seek one independent statistical reviewer (`statistics/review-checklist.md`) | Maintainer | Yes | Drafted |
| 11 | Publish articles 1–2 (blog) after review | Maintainer | Yes | Drafted |
| 12 | Workshop pilot with one teacher or club (`programs/workshop/pilot-plan.md`) | Maintainer + adult | Yes | Drafted |
| 13 | Run-record JSON Schema file | Agent/contributor | Review | Backlog |
| 14 | Weekly growth report, every Monday | Maintainer | — | Template ready |

## Prioritized product backlog
1. P0 Release 0.1.0a2 (statistics fix to PyPI users).
2. P1 `osel.evaluate` in-memory SDK.
3. P1 Decide `check` default semantics / `DEGRADED (CI includes 0)` wording (first-use F6, F7).
4. P1 Run-record JSON Schema.
5. P2 Schema v2: predictions/config identity, `model` field (reproducibility proposal).
6. P2 `osel run list` names and dates (#25), `--json` (#26).
7. P3 `--quiet` (#2), `regex_match` (#3), HF datasets doc recipe.
8. Gated: pytest helper, MLflow recipe (need user evidence).

## 60-day roadmap after the board (days 31–90)
- **Learn from testers:** fix the top 3 frictions they report; measure time to first success.
- **0.1.0a3:** SDK stabilization, schema v2 if testers need it, the JSON Schema.
- **Credibility:** publish the proposed paired-comparison study scripts (`research/`) once an independent reviewer has looked at them. Don't call it validated before then.
- **Contributors:** aim for 2 repeat contributors; write the maintainer onboarding doc when someone has 3+ merged non-trivial PRs (`programs/contributors/pathway.md`).
- **Education:** deliver one pilot workshop, revise the materials from feedback, then offer it to a second group.
- **Not doing:** Products B/C, hosted services, telemetry, accounts. Revisit only with user evidence.
