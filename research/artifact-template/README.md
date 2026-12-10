# Study artifact template

Copy this folder to `benchmarks/<study-id>/` and fill it in.

| File | Purpose |
|---|---|
| `README.md` | Replace with exact rerun instructions on a clean machine |
| `manifest.template.json` | Rename to `MANIFEST.json`; list every artifact with SHA-256 |
| `capture_environment.py` | Writes environment facts as JSON to stdout |

Also add, per [../benchmark-methodology.md](../benchmark-methodology.md): `PROTOCOL.md`, `DATA.md`, scripts, `results/`, `RESULTS.md`.

Rerun instructions should cover: commit to check out, Python version, install command, commands in order, expected runtime, expected outputs and their hashes.
