# Contributor pathway

How someone goes from first visit to (possibly) maintainer, and what the project does at each stage. It
connects existing material: [contributor-programs.md](../contributor-programs.md) (the programs),
[GOVERNANCE.md](../../GOVERNANCE.md) (roles and decision rights), [CONTRIBUTING.md](../../CONTRIBUTING.md)
(mechanics) and [good-first-issues.md](../good-first-issues.md).

**Principles**

- **No automatic promotions.** Moving to a new stage is never triggered by a count alone (commits, PRs, days). Counts
  are signals that prompt a maintainer to *consider* an invitation; the person must want it and consent.
- Every stage is a fine place to stay. Most people should never be asked to do more.
- Non-code work (docs, testing, feedback, triage, teaching) counts the same as code.
- Recognition only with consent, never by ranking, never implying jobs, credentials or accreditation.
- Contributors may be minors: no personal details beyond a handle are ever required or published.

## Stages

| Stage | Who | What helps them | Signals a maintainer looks for before suggesting the next stage | Recognition (with consent) |
|---|---|---|---|---|
| **1. Visitor** | Reads the README, docs or website | A clear one-paragraph "what is this", the quick start, honest limitations | — | — |
| **2. First-time user** | Installs osel and runs an evaluation | [docs/quickstart.md](../../docs/quickstart.md), [workshop](../workshop/README.md), [tester quickstart](../testers/quickstart.md), [troubleshooting](../../docs/troubleshooting.md) | Got to a first result; expressed an opinion | — |
| **3. Feedback contributor** | Files feedback, a bug report, a question, or a tester form | [Tester feedback form](../testers/feedback-form.md), issue templates, a thank-you within days ([follow-up message](../testers/follow-up-message.md)) | Report was reproducible / specific; responded to follow-up questions | Thanked in the issue; "testing & feedback" credit in release notes |
| **4. Code/docs contributor** | First merged PR (code, docs, examples, tests) | [Good first issues](../good-first-issues.md), [issue drafts](../../operations/acceleration/contributors/issue-drafts.md), PR template, first response target 14 days | PR followed the template, added tests/docs, handled review well | README Contributors list (as the README already does), release notes, CHANGELOG mention |
| **5. Repeat contributor** | Several substantive contributions over time | Larger issues, design context (decision log), pairing on a design discussion; optional "contributor-owned" area in [ownership.md](../../operations/ownership.md) | Sustained, reliable work (e.g. 3+ substantive merged contributions as a *prompt to consider*, not a threshold); good judgement in reviews of others' issues; follows security and privacy rules | Named area ownership (if accepted); highlighted in release notes |
| **6. Maintainer** | Shares responsibility for reviews, triage, releases | [Maintainer Development Program](../contributor-programs.md#maintainer-development-program): pairing, triage permission first, one component, release and security dry runs | Demonstrated review quality, triage, conduct; existing maintainers agree; the person consents | Listed in GOVERNANCE.md role map; decision-log entry |

## How a transition actually happens

1. A maintainer notices signals and privately asks the person whether they're interested. "No" or "not now" is
   always fine and has no consequences.
2. For stages 5–6, the maintainer writes a short note in the decision log (what they've done, what's offered).
3. Permissions are the minimum needed (e.g. Triage before Write) and reviewed quarterly
   ([access review](../../operations/access-review.md)).
4. Stepping back is normal. Inactive permissions are removed quietly and respectfully; the person keeps all
   recognition already given.

## Recognition recommendations

- Ask before crediting: "May we credit you as @handle in the release notes?" Use exactly the name they give.
- Credit categories in release notes: code, docs, examples, tests, testing & feedback, triage, teaching/workshops.
- Keep the README Contributors section (already in use) and add non-code contributors to it too.
- Specific thanks beat generic thanks: name what changed for users because of their work.
- No leaderboards, commit-count rankings, or "top contributor" badges.
- Any certificate or letter must describe exactly what the person did, be factual, and never imply accreditation,
  employment, or an institutional endorsement. Letters for minors go through their parent/guardian if requested.

## What the project commits to at every stage

- A response to every issue and PR, and an explanation of what happened (merged, changes requested, or closed with a reason).
- First-response target 14 days (best-effort, volunteer-run).
- The Code of Conduct applies everywhere.
