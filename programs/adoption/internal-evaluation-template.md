# Internal evaluation: osel

Template for a team's decision memo. Fill in with **your own** results; leave a field "not tested" rather than
assuming.

| Field | Value |
|---|---|
| Evaluated by (team/role) | |
| Dates | |
| osel version and install source (commit SHA / wheel hash) | |
| Python / OS / CI system | |

## 1. Problem we're trying to solve

(What evaluation process exists today, and what goes wrong with it?)

## 2. What we tested

| Test | Result | Evidence (link to run record / CI log) |
|---|---|---|
| Quick start reproduces documented output | | |
| Our dataset validates (or errors were understandable) | | |
| Baseline recorded for our system | | |
| Re-run gives identical numbers (same seed) | | |
| Compare on a known-worse candidate detects it | | |
| `osel check` exit codes behave as documented in our CI | | |
| Time for a new team member to get a first result | | |

## 3. Fit

| Criterion | Assessment |
|---|---|
| Our data fits JSON/JSONL schema | |
| Built-in metrics sufficient, or custom metric needed | |
| Dataset size vs. memory / bootstrap time | |
| Statistical approach appropriate (n, independence) | |

## 4. Risk review

| Risk | Our mitigation | Accepted by |
|---|---|---|
| Executes configured code with runner privileges; no sandbox | | |
| Run records contain predictions | | |
| Alpha: breaking changes before 1.0 | | |
| Small volunteer maintainer team; response targets are best-effort | | |
| PyPI availability (verify) | | |

## 5. Recommendation

☐ Adopt ☐ Adopt for a limited scope: ____ ☐ Re-evaluate on version ____ ☐ Don't adopt

Reasons:

## 6. Feedback to the project (optional)

Problems found, filed as issues (links). Remove internal names and data before filing.
