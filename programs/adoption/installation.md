# Installation for teams

User-level instructions: [docs/installation.md](../../docs/installation.md). This page covers what changes when a
team installs it.

## Requirements

- Python 3.10–3.13 (the range tested in osel's CI) on Linux, macOS or Windows.
- One runtime dependency: PyYAML. Check with `pip show osel` after installing.
- No services, databases, accounts or network access at run time.

## Where to install from

| Source | Command | Notes |
|---|---|---|
| A pinned commit of the source repo | `pip install "git+https://github.com/orridian/osel.git@<commit-sha>"` | Recommended during alpha. Pin a full commit SHA, not a branch |
| A release tag | `pip install "git+https://github.com/orridian/osel.git@v0.1.0a1"` | Tags are immutable by project policy ([release checklist](../../operations/release-checklist.md)). The `0.1.0a1` tag lacks some output shown in current docs |
| PyPI | `pip install "osel==<version>"` | The docs describe a PyPI alpha. At the time of writing (2026-12-09), `pip index versions osel` returned "No matching distribution found". Verify before relying on it |
| Internal mirror | Build a wheel from a reviewed commit: `python -m build`, then host it on your package index | Lets you review the exact code once and reuse it |

Always install into a virtual environment or a container image, never into a system Python.

## Verify the install

```bash
osel --version            # e.g. osel 0.1.0a1
python -m osel --version  # same, works when the Scripts/bin folder isn't on PATH
```

Then run the repository's quick-start example once ([docs/quickstart.md](../../docs/quickstart.md)) and confirm
`osel dataset validate data.jsonl` prints `VALID: data.jsonl: 10 examples, identity sha256:d989320b...`.

## Upgrades

Follow [docs/installation.md#upgrading](../../docs/installation.md#upgrading). Pre-1.0, minor versions may break
compatibility; a metric version change makes old and new runs incomparable (`osel check` exits 2), so upgrade in
a dedicated PR that also regenerates baselines.
