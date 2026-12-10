# Workshop starter files

Everything participants need for the hands-on part of
[Reproducible AI Evaluation with Python and OSEL](../README.md). No network, no API keys, no model downloads.

| File | What it is |
|---|---|
| `reviews.jsonl` | 40 short, invented product reviews labelled `positive` / `negative` / `neutral` |
| `reviews_broken.jsonl` | A deliberately broken copy (duplicate id, misspelled field, invalid JSON) for Exercise 1 |
| `predictions_v1.jsonl` | Saved outputs of "model v1" (the baseline): 34/40 correct |
| `predictions_v2.jsonl` | "Model v2": fixes 1 example, breaks 7 neutral ones: 28/40 correct |
| `predictions_v3.jsonl` | "Model v3": fixes 2 examples, breaks 1: 35/40 correct |
| `config_v1.yaml` … `config_v3.yaml` | One osel config per model version |
| `make_starter.py` | Regenerates all of the above. No randomness: the files are identical on every run |

The "models" are fixed prediction files, so every participant gets exactly the same numbers. The configs
use `predictions:` only and do not import any Python code. Running osel on them executes nothing but osel itself.

Run osel from this folder. It creates a local run store in `.osel/runs/` (ignored by git). Delete it to start over.
