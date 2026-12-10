# Technical audit and gap report

**Verified 2026-12-09** against the live GitHub repository, PyPI and the website (not against the supplied baseline).

## Verified state

| Area | State | Evidence |
|---|---|---|
| Release | `0.1.0a1` on PyPI and GitHub Releases | `pip install osel` → 0.1.0a1 |
| Unreleased work on `main` | Statistical-safety fix (#19/#22), `n` column (#21), Markdown reports (#33), integration guide (#31), Astro 7 | `CHANGELOG.md` "Unreleased" |
| CI | 3 OS × Python 3.10–3.13, ruff, mypy strict, build, docs, website, action integration; green on `main` | `gh run list --branch main` |
| Open PRs | #32 (contributor; waiting on license confirmation box), #39 and #9 (release-only Dependabot bumps, held for a release dry run) | `gh pr list` |
| Open issues | #2, #3, #6, #24–#27 (good first issues). #24 is fixed in this branch | `gh issue list` |
| Stars / forks | 2 / 3. The supplied baseline said 3 stars; the API returned 2 on 2026-12-09 | `gh api repos/orridian/osel` |
| Downloads | pypistats: 142 last month, 18 last week. This includes mirrors and CI, so it is **not** a user count | pypistats.org API |
| Confirmed users / testers | 0 | private metric ledger |
| Project board | `operations/project-board.md` (file-based; no GitHub Projects board) | repo |

## Gaps (ranked by the discover → understand → install → succeed → return chain)

1. **The release is behind `main`** (P0). Install-and-succeed users get the pre-safety-fix statistics. Fix: release 0.1.0a2. This needs human approval of the PyPI environment gate. Blocker: release dry run for #9/#39 first.
2. **Install docs were wrong** (P0). Fixed in this branch.
3. **Discoverability** (P1): placeholder sitemap URL in robots.txt; generic meta description; PyPI Documentation URL pointed at a GitHub tree (#24). Fixed in this branch; PyPI metadata takes effect at the next release.
4. **No in-memory SDK** (P1 for the "use it again" step). Acceptance tests have been written (`tests/test_sdk_acceptance.py`); see `sdk-acceptance.md`.
5. **Run records do not capture dependency versions** (P2). Fixed (additive field); see `reproducibility-proposal.md`.
6. **No independent statistical review** (P1 for credibility). A review package has been prepared; see `statistics/`.
7. **Zero confirmed testers** (P0 for the strategy). Everything downstream depends on getting real first-use data. Tester package: `programs/testers/`.

## Dependencies and blockers

| Blocked item | Blocked on | Who |
|---|---|---|
| 0.1.0a2 release | Release dry run (#9, #39), approval of the PyPI environment gate | Maintainer (human) |
| PyPI metadata live | 0.1.0a2 release | Maintainer |
| Merging this branch | Human review + merge | Maintainer |
| #32 merge | Contributor ticks the license box | @henrivalle |
| Any outreach, posts, emails, workshops | Human send/approval, parent review | Maintainer + parent |
| MLCommons participation | Membership form + CLA (legal agreement → adult) | Parent |
| Statistical review | Finding a willing reviewer | Maintainer |
