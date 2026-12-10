# Bug report template (for testers)

Copy this into a new issue with the **Bug report** form at https://github.com/orridian/osel/issues/new/choose,
or into an email if you prefer privacy.

> **Before posting:** remove API keys, passwords, tokens, personal data, private file paths and confidential
> datasets. Run records and configs can contain your data and file paths. **Security vulnerabilities are never
> filed here**: use [private vulnerability reporting](https://github.com/orridian/osel/security/advisories/new).

```markdown
**osel version:** (output of `osel --version`)
**OS and Python:** (e.g. Windows 11, Python 3.12.4)
**How installed:** (pip install . from a clone at commit ___ / pip install from git / other)

**What I was doing:** (which guide and step, e.g. tester quickstart step 3)

**Exact commands, in order:**
1.
2.

**What I expected:**

**What happened:** (paste the full output; note the exit code: `echo $?` or PowerShell `$LASTEXITCODE`)

**Smallest input that reproduces it:** (a few invented lines of JSONL / YAML, not your real data)

**Does it happen with the repository's own examples?** yes / no / not tried

**Exit code category:** 0 ok / 1 regression / 2 invalid input / 3 internal error (exit 3 is always a bug)
```

A good report lets a maintainer reproduce the problem on their machine in under 5 minutes. If you can't share
the input, describe its shape (number of lines, field names, types) instead.
