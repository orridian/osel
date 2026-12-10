# Installation and upgrading

## Requirements

Python 3.10–3.13 on Linux, macOS or Windows. The only runtime dependency is PyYAML.

## Install (alpha, from PyPI)

Use a virtual environment so osel doesn't affect other projects:

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install "osel==0.1.0a1"
osel --version
```

Pin the version. Alpha releases may change behavior between versions.

Some features in these docs (the `n` column and warnings in `osel compare`, "CI not informative", Markdown reports) are on the `main` branch and arrive in the next release. To try them now, install from source: `pip install "git+https://github.com/orridian/osel.git"`.

If `osel` isn't found after installing, the virtual environment probably isn't active. You can always use `python -m osel ...` instead.

## Upgrading

```bash
pip install --upgrade "osel==<new-version>"
```

Before upgrading:

1. Read the changelog for **Breaking changes** (pre-1.0 minor versions may contain them).
2. If a metric's `version` changed, old and new runs are no longer comparable. Regenerate your baseline with the new version in the same change.
3. Run `osel check` against your existing baseline once. If it exits `2`, read the message: it tells you what became incompatible.

## Uninstall

```bash
pip uninstall osel
```

Run records you created (`.osel/runs/`, `--output` files) are plain JSON. They stay where they are until you delete them.
