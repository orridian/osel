# Reviewer guide

Thank you for considering a review. You do not need to agree with us, and negative findings are as useful as positive ones.

## Two kinds of review
1. **Protocol review (before the main run):** is the question well posed, are the methods implemented and compared fairly, is the analysis plan sound? Read the study's `PROTOCOL.md` and, for study 001, the internal notes in `operations/acceleration/statistics/` (methodology, assumptions, limitations).
2. **Reproduction (after the run):** follow the study README on a clean machine and compare your outputs with the published ones.

## Reproduction steps
1. Fresh clone at the commit named in `MANIFEST.json`.
2. Create a new virtual environment; install exactly as the README says.
3. Run `python research/artifact-template/capture_environment.py > my-environment.json` (or the study's copy).
4. Run the documented commands; record wall-clock time.
5. Check SHA-256 of outputs against `MANIFEST.json`; if they differ, diff the summaries and note where.

## What to send back
A dated report (`review-YYYY-MM-DD.md` via pull request, or an issue) with: scope of what you checked, environment, commands, outcomes, problems found (blocking / non-blocking), and any conflicts of interest. Say whether you want to be credited by name or remain anonymous.

## What we commit to
- Publishing your report unedited (except to remove personal data you ask us to remove).
- Responding to each blocking issue before labelling the study *confirmed* or *independently reproduced*.
- Not describing your review as an endorsement.
