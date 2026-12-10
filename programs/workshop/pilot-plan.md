# Pilot plan: running the workshop with a teacher or club

A plan for the **first** run of this workshop with one school class, university club or study group. Its purpose
is to find out whether the material works, not to grow numbers. Nothing here has happened yet. Record what
actually happens in the "Results" section after the pilot.

## Who it's for

- A teacher, club lead or TA who already runs sessions for 5–20 people comfortable with a terminal.
- Participants: high-school (with an adult supervisor present), undergraduate, or early-career developers.

## Roles

| Role | Who | Responsibility |
|---|---|---|
| Host | The teacher / club lead | Room or meeting link, schedule, their group's rules; adult supervisor if anyone is under 18 |
| Instructor | OSEL maintainer or the host | Runs the [instructor guide](instructor-guide.md) |
| Moderator | Someone who is not the instructor | Code of Conduct, helps stuck participants, counts completions |

## Timeline

| When | Step |
|---|---|
| 3–4 weeks before | Host agrees on date, format, group size. Share this plan and the [event checklist](event-checklist.md) |
| 2 weeks before | Instructor runs `pytest tests/test_workshop.py` and the solutions by hand on the version that will be used. Pin it: note the exact commit (`git rev-parse HEAD`) and have participants install that commit. The `v0.1.0a1` tag predates some output shown in the solutions (the `n` column in `compare`) |
| 1 week before | Host tests the setup on one school/club machine (locked-down machines often block installs). If installs are blocked, plan pairing or a pre-built lab machine |
| 3 days before | Setup instructions sent (participant guide → Setup) |
| Day of | Run the 90-minute agenda. Moderator records attended/completed |
| Within 3 days | [Follow-up email](follow-up-email.md); feedback summary to the host |
| Within 2 weeks | Retro with the host (30 min): what to change. File issues for material fixes |

## Adaptations

- **Two 45-minute class periods:** day 1 = welcome to Exercise 2; day 2 = recap slide, Exercises 3–5, wrap-up.
- **No installs allowed:** instructor screen-shares; participants answer the questions from
  [solutions/README.md](solutions/README.md). Count as "attended", not "completed".
- **Advanced group:** add a second metric to a config and discuss the multiple-comparisons warning; or evaluate a
  tiny Python function with `system:` using `examples/function-eval` (explain that this executes code).

## Privacy and safety

- Collect only what the [feedback form](feedback-form.md) asks. No names, no ages, no school records.
- Don't photograph or record participants without the consent process in the event checklist. With minors, follow
  the host institution's rules and don't post the meeting link publicly.
- The host owns any list of participants. OSEL does not receive it.

## What we measure (pilot success criteria)

Decided before the pilot, so the result can't be argued into success afterwards:

| Measure | Target for "material works" |
|---|---|
| Install working before Exercise 1 | ≥ 80% of attendees (with help counts) |
| Completed Exercise 3 (pasted `compare` output or moderator check) | ≥ 70% of attendees |
| Feedback Q4 ("can explain CI includes 0"): agree or strongly agree | ≥ 60% of respondents |
| Timing | Every segment within ±5 min of the agenda |

If a target is missed, the retro decides which material changes first. Don't run a second pilot before those
changes are made.

## Results (fill in after the pilot)

| Field | Value |
|---|---|
| Date / format / osel version | |
| Registered / attended / completed | |
| Install success | |
| Top 3 sticking points | |
| Issues filed | |
| Changes made before the next run | |
