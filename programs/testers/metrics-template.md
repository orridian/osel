# Tester metrics template

One row per tester. Use a pseudonymous ID (T01, T02, …) and **no names, emails, handles, employers, schools,
ages or locations** in this file. The ID-to-contact mapping (only for testers who consented to contact) is kept
separately and privately. Leave cells blank rather than guessing. Don't add rows for testers who don't exist.

## Per-tester rows

| ID | Date | osel version + install method | OS / Python | Install success (Y / Y-with-fix / N) | First eval completed (Y/N) | Minutes to first success (or "DNF") | First friction point (step + short description) | Output understood? (Y / partly / N, from form Q6) | Main reason to use / not use | Repeat use within 14 days (Y/N/unknown) | Requested improvements | Issues filed | Consent: quote / credit / contact |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| T01 | | | | | | | | | | | | | |

### Field definitions

- **Install success:** `osel --version` (or `python -m osel --version`) printed a version.
- **First eval completed:** a results table from `osel eval run`.
- **Minutes to first success:** checklist step 0 to step 5. Self-reported; record the range if that's all they gave.
- **Output understood:** "Y" only if their one-sentence explanation of `CI includes 0` is essentially right
  (the change can't be told apart from noise at that confidence). Judge before discussing it with them.
- **Repeat use:** only from what they tell you (follow-up or interview). osel has no telemetry; never infer it.

## Summary (per round)

| Measure | Value | n |
|---|---|---|
| Testers who started | | |
| Install success rate | | |
| First-eval completion rate | | |
| Median minutes to first success (completers only) | | |
| Most common first friction point | | |
| Output understood (Y) rate | | |
| Would use again (yes / maybe / no) | | |
| Repeat use (known Y) | | |
| Top 3 requested improvements (with issue links) | | |

Report rates with their n (e.g. "3 of 5"), not percentages alone. With fewer than 10 testers, treat every number
as anecdote.
