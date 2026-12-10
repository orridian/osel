# Workshop: "Reproducible AI Evaluation with Python and OSEL" (90 minutes)

One repeatable, hands-on workshop: validate a dataset, run a recorded evaluation, compare runs, read the
uncertainty, and gate a regression in CI. It uses its own deterministic starter files, so every participant
gets the same numbers.

| Asset | File |
|---|---|
| Instructor guide: objectives, timed agenda, notes | [instructor-guide.md](instructor-guide.md) |
| Slides (Markdown, one `---` per slide) | [slides.md](slides.md) |
| Participant guide: setup and five exercises | [participant-guide.md](participant-guide.md) |
| Starter files (dataset, predictions, configs) | [starter/](starter/) |
| Solutions with real expected outputs | [solutions/](solutions/README.md) |
| Troubleshooting | [troubleshooting.md](troubleshooting.md) |
| Feedback form | [feedback-form.md](feedback-form.md) |
| Follow-up email draft | [follow-up-email.md](follow-up-email.md) (checklist: [follow-up.md](follow-up.md)) |
| Event checklist: accessibility, moderation, recording consent, time zone, backup plan | [event-checklist.md](event-checklist.md) |
| Pilot plan for a teacher or club | [pilot-plan.md](pilot-plan.md) |
| Earlier outline (uses `examples/quickstart`) | [outline.md](outline.md) |

The starter and solution commands are tested by `tests/test_workshop.py`. Run it before each session:

```bash
python -m pytest tests/test_workshop.py -q
```

Status: the materials exist and are tested; the workshop has **not** been run with participants yet.
