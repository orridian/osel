# Proposal: changes to `.github/ISSUE_TEMPLATE/bug_report.yml`

**Status:** proposal only. `.github/` was not edited. A maintainer should review and apply it in a PR.

## Why

The current form (version, environment, steps, expected, actual, logs, latest-version dropdown, secrets
confirmation) is solid. Three things testers need are missing:

1. **Install method / commit.** `osel --version` reports `0.1.0a1` for both the released tag and the current
   source tree, which produce different output (e.g. the `n` column in `compare`). Without the install method
   a maintainer can't tell which code ran.
2. **Exit code.** osel's exit codes (0/1/2/3) classify the problem; exit 3 is always a bug.
3. **Data-content warning for run records.** Run records store predictions and config values. The form
   warns about secrets but not that a pasted run record contains the user's data.

## Proposed additions (insert after `environment`)

```yaml
  - type: input
    id: install
    attributes:
      label: How was osel installed?
      description: e.g. "pip install . from a clone at commit 08f83b6", "pip install osel==0.1.0a1"
    validations:
      required: true
  - type: dropdown
    id: exit_code
    attributes:
      label: Exit code
      description: "`echo $?` (bash) or `$LASTEXITCODE` (PowerShell)"
      options: ["0", "1 (regression)", "2 (invalid input)", "3 (internal error)", "Crashed / no exit code", "Not checked"]
    validations:
      required: true
```

And in the opening `markdown` block, add one line:

```yaml
        Run records (`*.json` from `osel eval run`) contain your predictions and config. Share a minimal invented example instead of a real record.
```

## How to verify after applying

- Open https://github.com/orridian/osel/issues/new?template=bug_report.yml and check the fields render.
- Existing `labels: ["bug", "needs-triage"]` stays unchanged.
