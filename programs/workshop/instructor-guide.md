# Instructor guide: Reproducible AI Evaluation with Python and OSEL

**Length:** 90 minutes · **Format:** in person or online · **Group size:** up to 20 per moderator
**Level:** comfortable in a terminal, basic Python; no ML background needed
**Materials:** [slides](slides.md) · [participant guide](participant-guide.md) · [starter files](starter/) ·
[solutions with expected outputs](solutions/README.md) · [troubleshooting](troubleshooting.md) ·
[feedback form](feedback-form.md) · [follow-up email](follow-up-email.md) · [event checklist](event-checklist.md) ·
[pilot plan for a teacher or club](pilot-plan.md)

This guide replaces the agenda in [outline.md](outline.md), which used `examples/quickstart` (10 examples). The
workshop now uses its own 40-example starter set so that one comparison is clearly a regression and another is
clearly noise. The learning objectives in the outline still apply.

## Learning objectives

Participants can:

1. explain why an accuracy number without its data, config and version context can't be trusted or reproduced;
2. validate a dataset and read a validation error;
3. run a recorded evaluation and find the information that makes it reproducible;
4. compare two runs on the same examples and read a paired confidence interval;
5. say whether a change is distinguishable from noise, and why sample size matters;
6. gate a change in CI with an explicit threshold chosen in advance, and know the exit codes.

## Before the session

- [ ] Work through [event-checklist.md](event-checklist.md) (Code of Conduct, moderator, recording, accessibility).
- [ ] 3 days before: send the setup section of the participant guide. Ask people to run `osel --version`.
- [ ] 48 hours before: on a clean machine, run every command in [solutions/README.md](solutions/README.md) and
      check the numbers match. `pytest tests/test_workshop.py` does the same automatically.
- [ ] Have the solutions page open in a second tab so you can share expected output if someone's install fails.
- [ ] Decide your backup: participants without a working install pair with a neighbour (in person) or follow the
      instructor's shared screen (online).

## Timed agenda

| Min | Segment | Slides | What participants do | Instructor notes |
|---|---|---|---|---|
| 0–8 | Welcome | 1–2 | Read the CoC slide; open the participant guide | Moderator covers CoC, recording opt-out, how to ask for help. Quick poll: "who has a working `osel --version`?" Send anyone who doesn't to the troubleshooting page now, with the moderator. |
| 8–18 | **Why evaluation matters** | 3–6 | Discussion: "v2 scores 0.82, v1 scored 0.80. Ship it?" | Collect 2–3 answers. Land on: which data, which config, is +0.02 real? Introduce the three failure modes. |
| 18–28 | **Dataset validation** (Ex. 1) | 7–8 | `osel dataset validate` on good and broken files; change a label, watch the identity change | Point out that *all* problems are reported in one pass, with rows. Ask: "why reject an unknown field instead of ignoring it?" |
| 28–40 | **Running an evaluation** (Ex. 2) | 9–10 | Run v1, open `baseline.json`, find dataset identity, seed, environment | Show that a re-run gives a new ID but identical numbers. Stress: predictions are saved files here; in real use `system:` can call your code, and **osel runs that code with your permissions. It is not a sandbox.** |
| 40–55 | **Comparing runs** (Ex. 3) | 11–12 | Run v2, `osel compare`, list changed examples | v2 is worse by 0.15 and the interval excludes 0. The 7 broken examples are all neutral. Averages hide failure modes. |
| 55–68 | **Statistical uncertainty** (Ex. 4) | 13–15 | Run v3, compare, discuss "IMPROVED (CI includes 0)" | +0.025 = one example net. Ask the room: "would you ship v3 because it's better?" Then explain the paired bootstrap at the level of slide 14. Mention multiple metrics → more false alarms. Do not over-claim: the interval assumes independent examples. |
| 68–82 | **CI regression checks** (Ex. 5) | 16–18 | `osel check` on v2 (exit 1) and v3 (exit 0); try a loose `--max-drop` | Exit codes 0/1/2/3. A threshold chosen after seeing the result is not a gate. Show [solutions/osel-eval.yml](solutions/osel-eval.yml) and the fork-PR security note. |
| 82–90 | Wrap-up | 19–20 | Feedback form (2 min); next steps | Point to [good first issues](../good-first-issues.md) and the tester quickstart in [../testers/](../testers/). Don't promise roadmap features. |

**If you're running late**, cut Exercise 4's discussion to 5 minutes and do Exercise 5 as a demo. Do not cut
Exercise 3. It's what the rest depends on.

**If you're early**, do the stretch in Exercise 5 (edit the dataset, watch `check` exit 2) or have participants
write a `config_v4.yaml` with a second metric (`token_f1`) and see the multiple-comparisons warning appear.

## Key points to say out loud

- A result is reproducible only if someone else can get the same number from the same data, config and code.
  osel records those. It does not make a bad dataset good.
- The paired interval answers "is the difference between these two runs on *these* examples larger than resampling
  noise?" It does not say whether the difference *matters*. That's a human decision.
- Small n means wide, unreliable intervals. osel warns below 30 paired examples.
- osel is local-first: no accounts, no telemetry, nothing uploaded. It also executes the configs and Python you
  point it at, with your privileges. Only run configs you trust.

## Counting (for METRICS.md)

Record **registered**, **attended** and **completed** separately. *Completed* = finished Exercise 3, confirmed by
a pasted `osel compare` output or the moderator's check. Don't report counts you didn't record.

## After the session

- [ ] Send the [follow-up email](follow-up-email.md) within 3 days.
- [ ] Summarize the feedback form: top 3 sticking points, each with a proposed doc or code fix.
- [ ] File sticking points as issues (with the participant's consent if their words are quoted).
- [ ] Delete accessibility notes within 30 days (see event checklist).
