# Security and privacy review notes

For a security or privacy reviewer. Source of truth: [SECURITY.md](../../SECURITY.md),
[docs/known-limitations.md](../../docs/known-limitations.md), [docs/config.md](../../docs/config.md).

## Trust model (read this first)

- **osel is not a sandbox.** It runs in-process, locally, with the full privileges of the user or CI job that
  starts it. There is no isolation, no resource limits, no timeouts.
- A config's `system:`, custom metrics (`module:Class`) and `python_path` cause osel to **import and execute
  Python code**. Running a config is equivalent to running a script. Running an untrusted config is running
  untrusted code; the project documents this as expected behavior, not a vulnerability.
- Configs that use only `predictions:` and built-in metrics read files and compute scores; they don't import
  user code. Prefer this form when evaluation inputs come from less-trusted sources.
- If you need isolation, provide it yourself: a container or VM with no credentials and no network.

## What osel does and doesn't do

| Property | Status | How you can check |
|---|---|---|
| Network access at run time | None in the osel package | `grep -rn "urllib\|requests\|socket\|http" src/osel` returned no matches (2026-12-09, commit 08f83b6). Your system code can of course use the network |
| Telemetry / analytics | None | Same check; MIT-licensed source is reviewable |
| Accounts / hosted service | None | — |
| Runtime dependencies | PyYAML only | `pyproject.toml` |
| Secrets in run records | Values under secret-looking keys and common API-key patterns are replaced with `[REDACTED]`; environment variables are never recorded | [docs/config.md](../../docs/config.md). Redaction is pattern-based and can miss secrets: **don't put secrets in configs** |
| Tracebacks in run records | Not stored (only error type and message) | [docs/run-record.md](../../docs/run-record.md) |

## Privacy

osel doesn't collect anything about its users. It writes **your** data to local files: see
[data-handling.md](data-handling.md). The privacy question for your organization is where those files go
(git, CI artifacts, shared drives), not osel itself.

## Supply chain

- Install from a pinned commit or a wheel you built from a reviewed commit ([installation.md](installation.md)).
- Release artifacts are built by `release.yml`, with checksums and attestations
  ([release checklist](../../operations/release-checklist.md), step 7).
- Report vulnerabilities only through GitHub private vulnerability reporting (see [support-escalation.md](support-escalation.md)).
