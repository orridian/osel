# Adoption checklist

Copy into your internal tracking ticket. Each line links to the detail.

## Before a trial

- [ ] Someone has read the trust model: osel executes configured Python with the runner's privileges and is not a sandbox ([security-privacy.md](security-privacy.md))
- [ ] Data classification of evaluation data and predictions agreed; decision on `record_predictions` ([data-handling.md](data-handling.md))
- [ ] License (MIT) acceptable to legal/open-source office
- [ ] Install source chosen and pinned to a commit or reviewed wheel ([installation.md](installation.md))
- [ ] Alpha status understood: interfaces and schemas may change before 1.0 ([docs/known-limitations.md](../../docs/known-limitations.md))

## Trial (2–4 weeks)

- [ ] Quick start reproduced on a team machine with the documented output
- [ ] One real evaluation converted: dataset validates, baseline recorded
- [ ] At least 30 evaluation examples (or the small-sample warning is accepted and noted)
- [ ] One primary metric and its threshold chosen and written down before gating
- [ ] CI job in `warn` mode, `pull_request` trigger, read-only token, no secrets ([ci-integration.md](ci-integration.md))
- [ ] `.osel/` ignored; only the baseline committed
- [ ] Evaluation results filled in [internal-evaluation-template.md](internal-evaluation-template.md)

## Go-live

- [ ] Switched to `fail` mode; baseline owner and backup named ([example-workflow.md](example-workflow.md))
- [ ] Escalation path known, including private vulnerability reporting ([support-escalation.md](support-escalation.md))
- [ ] Upgrade procedure documented (new osel version → dedicated PR, baselines regenerated)
- [ ] Review date set (suggest quarterly)

## Exit plan

- [ ] Run records are plain JSON ([docs/run-record.md](../../docs/run-record.md)); they stay readable without osel
- [ ] Removing osel = deleting the CI step and `pip uninstall osel`; nothing else is installed
