# Workshop troubleshooting

For general osel problems see [docs/troubleshooting.md](../../docs/troubleshooting.md). This page covers what
tends to go wrong *during the workshop*.

| Symptom | Likely cause | Fix |
|---|---|---|
| `osel: command not found` / `'osel' is not recognized` | venv not activated, or Scripts folder not on PATH | Activate the venv, or use `python -m osel ...` (same commands, same output) |
| `pip install .` fails with a Python version error | Python older than 3.10 | Install Python 3.10+; recreate the venv with it |
| PowerShell: `.venv\Scripts\activate` is blocked | Execution policy | Run `python -m osel ...` with the venv's python: `.venv\Scripts\python -m osel --version` |
| `error: config not found: config_v1.yaml` (exit 2) | Wrong folder | `cd programs/workshop/starter` first |
| `echo $?` prints `True` / `False` | PowerShell | Use `echo $LASTEXITCODE` |
| Numbers differ from the solutions | Starter files edited (Exercise 1 asks you to edit a *copy*) | `git checkout -- programs/workshop/starter` or `python make_starter.py` in the starter folder |
| Run IDs / timestamps differ from the solutions | Expected | IDs and times are unique per run. Only numbers must match |
| `Saved run ... -> .osel\runs\...` vs `.osel/runs/...` | Expected | Windows vs macOS/Linux path separator |
| `compare`/`check`: `error: runs are not comparable ... dataset changed` (exit 2) | Baseline and candidate used different data | Intended in the Exercise 5 stretch. Otherwise re-run both from the unedited `reviews.jsonl` |
| `no run file or stored run matches 'baseline.json'` (exit 2) | `baseline.json` was never written, or you're in another folder | Re-run Exercise 2 in the starter folder |
| `python ../solutions/changed_examples.py` not found | Not in the starter folder | Run from `programs/workshop/starter` |
| Old runs clutter `osel run list` | The local run store keeps every run | Delete the `.osel` folder in the starter directory |
| No internet in the room | Install needs network once | Install beforehand; the exercises need no network |

**Can't get it installed in time?** Pair with a neighbour or follow the instructor's screen. Every expected output
is in [solutions/README.md](solutions/README.md), so you can answer every question from there.

**Found an actual osel bug (exit code 3, or a traceback)?** Tell the moderator and, afterwards, file it with the
[bug report template](https://github.com/orridian/osel/issues/new/choose). Remove anything private first.
Security problems go to [private vulnerability reporting](https://github.com/orridian/osel/security/advisories/new),
not a public issue.
