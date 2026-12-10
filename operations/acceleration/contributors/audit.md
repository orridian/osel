# Contributor experience audit

**Date:** 2026-12-09 · **Repo state:** branch `acceleration-2026-12`, commit 08f83b6 · **Scope:** CONTRIBUTING,
issue/PR templates, labels, open issues, review expectations, release procedure, governance.
Data from `gh label list -R orridian/osel`, `gh issue list -R orridian/osel --state all`,
`gh pr list -R orridian/osel --state all`, `gh pr view 32`, `gh api repos/orridian/osel/private-vulnerability-reporting`,
and reading the files listed. Nothing was changed outside `programs/` and this folder.

## Summary

The basics a newcomer needs exist and are better than typical for a project this young: a working setup guide
whose checks match CI, structured issue forms with secret warnings, a PR template with AI-disclosure and
licensing checkboxes, a 14-day response target, private vulnerability reporting **enabled** (API returned
`{"enabled":true}`), and three external contributors with merged PRs (#20/#21, #31, #33). Main gaps: no
difficulty signal beyond `good first issue`, a thin queue of open starter issues (6, all CLI/docs), no labels for
testing/examples/statistics, and a single maintainer as the review bottleneck.

## Findings

| # | Area | Finding | Evidence | Severity | Recommendation |
|---|---|---|---|---|---|
| 1 | CONTRIBUTING | Setup + checks match CI exactly (ruff, mypy, pytest, build, mkdocs strict) | `CONTRIBUTING.md` §2 vs `.github/workflows/ci.yml` | ✅ | Keep. Add Windows PowerShell equivalents for `echo $?` where docs use exit codes |
| 2 | CONTRIBUTING | No "how to claim an issue" convention beyond "comment to claim" in contributor-programs.md; no guidance on stale claims | `programs/contributor-programs.md` | Low | Add: comment to claim; if no PR/update in 14 days, the issue is open again |
| 3 | CONTRIBUTING | No mention of non-code paths (testing, workshop, feedback) in the file itself beyond §7 | §7 | Low | Link [pathway.md](../../../programs/contributors/pathway.md) and [testers](../../../programs/testers/README.md) from §7 |
| 4 | Issue templates | Bug form lacks install method/commit and exit code; `osel --version` is `0.1.0a1` for both the tag and current source, which behave differently | `.github/ISSUE_TEMPLATE/bug_report.yml` | Medium | Apply [proposed-bug-report-template-change.md](../../../programs/testers/proposed-bug-report-template-change.md) |
| 5 | Issue templates | Blank issues disabled; security and usage routed correctly via `config.yml` | `config.yml` | ✅ | Keep |
| 6 | PR template | Good: issue link, tests, docs, changelog, breaking changes, AI disclosure, license + no-secrets confirmation | `PULL_REQUEST_TEMPLATE.md` | ✅ | Optionally add "May we credit you as @handle?" checkbox to make consent explicit |
| 7 | Labels | 21 labels exist. No difficulty levels (`good first issue` is the only one); no `testing`, `examples`, `statistics`, `integrations`, `packaging` areas | `gh label list` | Medium | Add `difficulty: beginner/intermediate/advanced` and area labels; update `.github/labels.yml` to match (it is the source for `scripts/create_labels.py`) |
| 8 | Labels | `dependencies`, `github_actions`, `javascript` exist on GitHub but not in `.github/labels.yml` (created by Dependabot) | diff of both lists | Low | Add them to `labels.yml` so the file is the full source of truth |
| 9 | Open issues | 6 open starter issues (#2, #3, #6, #24–#27), all `good first issue`, 0 comments each except #6; none assigned. All are CLI/packaging/docs; none in testing, examples, statistics, accessibility or integrations | `gh issue list`, `gh issue view` | Medium | File from [issue-drafts.md](issue-drafts.md) after maintainer review; keep 3–5 beginner + a few intermediate open |
| 10 | Open issues | #6 has an external PR (#32, opened 2026-11-30) that was **approved 2026-12-07 but not merged** | `gh pr view 32` | Medium | Merge or explain the hold; an approved-but-idle PR is the most discouraging state for a newcomer |
| 11 | Review | First review on #32 came 7 days after opening, within the 14-day target. One maintainer (CODEOWNERS `*` → one handle) is a single point of failure | `.github/CODEOWNERS`, GOVERNANCE role map | Medium (structural) | Track time-to-first-response per PR in the metric ledger; grow a second reviewer via the pathway |
| 12 | Review | CONTRIBUTING says "you can't approve your own PR" and requires ≥1 maintainer review; with one maintainer, maintainer PRs have no independent reviewer | CONTRIBUTING §4, GOVERNANCE | Low (known) | Document the exception explicitly (as GOVERNANCE does for backup access) |
| 13 | Release | Release checklist is clear and safe (freeze, full CI, alerts, clean-env examples, signed/attested artifacts, never rewrite) | `operations/release-checklist.md`, `policies/release.md` | ✅ | Add "credit contributors (with consent) in release notes" as an explicit step |
| 14 | Release / docs | `pip index versions osel` hides pre-releases (it needs `--pre`), so osel can look missing from PyPI. `pip install osel` works (verified in a clean venv on 2026-12-09) | command output | Low | Draft issue D1: document `--pre` |
| 15 | Governance | Clear decision rights, role map lists only filled roles honestly, conflict resolution and succession documented | `GOVERNANCE.md` | ✅ | Link the pathway from "Becoming a maintainer" |
| 16 | Recognition | README Contributors section credits external PRs by handle | README | ✅ | Extend to testers/docs/feedback contributors (with consent) |
| 17 | Security | Private vulnerability reporting enabled; secret scanning + push protection enabled | `gh api` | ✅ | — |

## Proposed changes outside this folder (for a maintainer; not applied)

1. `.github/ISSUE_TEMPLATE/bug_report.yml`: see finding 4.
2. `.github/labels.yml` + GitHub labels: add `difficulty: beginner`, `difficulty: intermediate`, `difficulty: advanced`,
   `testing`, `examples`, `statistics`, `integrations`, `packaging`; add the three Dependabot labels.
3. `CONTRIBUTING.md` §7: link the contributor pathway and tester onboarding; add the claim convention.
4. `operations/release-checklist.md`: add a contributor-credit step.
