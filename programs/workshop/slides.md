# Reproducible AI Evaluation
### with Python and OSEL
90-minute hands-on workshop · osel 0.1.0a1 (alpha) · Code of Conduct applies

---

## Before we start
- Code of Conduct: [link]. Report concerns to the moderator: [name]
- Recording: [yes/no]. How to opt out: [how]
- Stuck? Raise a hand / post in chat. The moderator will help
- Check: `osel --version`

---

## A familiar story
"v2 scores 0.82, v1 scored 0.80. Ship it!"
- Which data? Which config? Which metric code?
- Is +0.02 real, or noise?

---

## Why evaluation matters
- Evaluation results drive decisions: ship, roll back, publish, buy
- A wrong number is worse than no number: it creates false confidence
- Most evaluation mistakes are boring: wrong file, changed data, too few examples

---

## Three ways results go wrong
1. **Lost context.** You can't reproduce the number later
2. **Changed ground.** The dataset or metric changed between runs
3. **Noise read as signal.** Small test sets swing a lot

---

## What a trustworthy result carries
- Dataset identity (a content hash)
- Config and metric versions
- Environment and code commit
- Per-example scores, not just an average
- An uncertainty interval, with its assumptions

---

## Step 1: validate the data
`osel dataset validate reviews.jsonl`
- Every problem, with its row number, in one pass
- Unknown fields are errors (`refrence` ≠ `reference`)
- Identity = SHA-256 of the content. Change one label → new identity

---

## Exercise 1 (10 min)
Participant guide → Exercise 1

---

## Step 2: run and record
`osel eval run config_v1.yaml --output baseline.json`
- Mean, 95% interval, n, errors, direction
- A run record: data identity, config, versions, seed, per-example scores
- Same inputs + same seed → same numbers

---

## Local-first, and not a sandbox
- No accounts, no telemetry, nothing uploaded
- A config can name Python code (`system:`, custom metrics)
- osel runs it **with your permissions**. Only run configs you trust

---

## Step 3: compare on the same examples
`osel compare baseline.json candidate_v2.json`
- Paired: each example is compared with itself
- Exercise 2 + 3 (25 min)

---

## What the comparison told us
- v2: −0.15, paired 95% CI [−0.30, −0.025] → **DEGRADED**
- 7 broken examples, all `neutral`
- An average hides *where* a model fails

---

## Step 4: how sure are we?
- v3: +0.025, CI [−0.05, +0.10] → **IMPROVED (CI includes 0)**
- = fixed 2, broke 1. One example net
- "Improved" is the direction of the mean, not a verdict

---

## The paired bootstrap, in one slide
- Per-example difference: current − baseline
- Resample those differences 1,000 times (seeded), take the mean each time
- Middle 95% of those means = the interval
- Includes 0 → can't tell the change apart from noise at this confidence

---

## Honest limitations
- n < 30: osel warns. Intervals are unreliable
- Assumes examples are independent
- More metrics → more chance of a false alarm. Pick one primary metric first
- Statistics don't decide what *matters*. You do

---

## Step 5: gate it in CI
`osel check --baseline baseline.json --current candidate_v2.json`
Exit 0 ok · 1 regression · 2 invalid input · 3 osel bug

---

## Choose the threshold first
- `--max-drop exact_match=0.2` lets v2's real regression pass
- Decide the tolerance before you look at the result
- `--require-ci`: fail only when the interval also excludes 0
- Changed dataset → exit 2, not a misleading delta

---

## CI safety
- Use `pull_request`, never `pull_request_target`
- No secrets in the eval job
- Commit `baseline.json`; refresh it deliberately in a reviewed PR

---

## Recap
- Validate → run → compare → quantify uncertainty → gate
- Every number traceable to data, config, code and seed

---

## Next steps
- Try it on your own evaluation (participant guide → Next steps)
- Feedback form (2 minutes). It changes the next workshop
- Good first issues in the repository. Thank you!
