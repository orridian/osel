# Support and escalation

osel is maintained by volunteers. There is no paid support, no SLA, and response targets are best-effort
(see [CONTRIBUTING.md](../../CONTRIBUTING.md#5-review-expectations), [SECURITY.md](../../SECURITY.md) and
[programs/support.md](../support.md)).

| Situation | Where | Target |
|---|---|---|
| **Security vulnerability** (any suspected) | **GitHub private vulnerability reporting only:** https://github.com/orridian/osel/security/advisories/new. Never a public issue, discussion or the general email | Acknowledgement target 7 days; follow up through the same channel after 14 days |
| Reproducible bug, incl. any exit code 3 | [Bug report form](https://github.com/orridian/osel/issues/new/choose) (sanitized; see [tester bug template](../testers/bug-report-template.md)) | First response target 14 days |
| Usage question | [GitHub Discussions](https://github.com/orridian/osel/discussions) | Best-effort |
| Documentation gap | Documentation issue form | Best-effort |
| Feature request | Feature request form; describe the problem, not just the solution | Considered against the [roadmap](../../ROADMAP.md) |
| Code of Conduct concern | Contacts in [CODE_OF_CONDUCT.md](../../CODE_OF_CONDUCT.md) | Private process |

Reminder: running an untrusted config is running untrusted code. The project treats this as documented
behavior, not a vulnerability ([SECURITY.md](../../SECURITY.md#scope-notes)).

## Internal escalation (fill in for your organization)

| Level | Who | When |
|---|---|---|
| 1 | Eval owner | CI eval fails or behaves unexpectedly |
| 2 | Platform / tooling team | Install, pinning, runner permissions |
| 3 | Security team | Anything that may expose credentials or data; they decide on upstream private report |

Before filing anything upstream, remove internal names, paths, datasets and credentials.
