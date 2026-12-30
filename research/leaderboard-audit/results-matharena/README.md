# MathArena first-attempt audit

## AIME 2025

All **65 adjacent pairs** are unresolved among the 66 models with first attempts on all 30 questions.
The audit also leaves 37 other models unresolved against the top model. With so few questions,
many statistical ties are expected. A pair needs a lead of at least six correct answers (20 percentage
points) to separate under the [paired test](../README.md#method). Even that gap can be unresolved
if both models win on different questions. Each pair is tested at the 5% level, with no correction for
making many comparisons; a correction could only leave more pairs
unresolved. A tie here leaves their relative abilities uncertain.

MathArena records up to four attempts per question and averages them. This audit uses only the first
attempt (`idx_answer == 0`), because its test needs one pass or fail per question. It therefore uses
1,980 of the 7,915 published answers, and its scores and ranks can differ from MathArena's.

Models missing any first attempt are reported and excluded. Grok 4 Fast (Reasoning) (Selfcheck Agent)
has only 1 of 30, so including it would leave just one question common to all models. Later attempts
never fill gaps.

Two models share first place with 30 of 30, and 42 of the 65 adjacent pairs have equal scores.

[Summary](summary.csv) · [Adjacent pairs](adjacent_pairs.csv) · [Comparisons with the top model](tied_with_top.csv)

## Reproduce

Use Python 3.12 (the audit uses `random.binomialvariate`) with osel and pyarrow installed.
Run from the repository root with an empty input directory dedicated to MathArena.
Keep the Parquet and per-question JSONL files out of Git.

```sh
work=$(mktemp -d)
audit=research/leaderboard-audit
curl -fL 'https://huggingface.co/datasets/MathArena/aime_2025_outputs/resolve/3a7dea4a6b4a1f16fe132b0279dac1136e8dcc9f/data/train-00000-of-00001.parquet' -o "$work/aime_2025.parquet"
python "$audit/convert_matharena.py" "$work/aime_2025.parquet" "$work/input"
python "$audit/audit.py" "$work/input" "$audit/results-matharena"
python "$audit/tied_groups.py" "$work/input" "$audit/results-matharena"
```

The converter defaults to `--contest aime_2025 --questions 30`. For another contest, set both
arguments and put its JSONL in the same input directory before running the two audit scripts.
Each script rebuilds its tables from all the JSONL files in that directory.

## Data

[MathArena AIME 2025 outputs, revision 3a7dea4a6b4a1f16fe132b0279dac1136e8dcc9f](https://huggingface.co/datasets/MathArena/aime_2025_outputs/tree/3a7dea4a6b4a1f16fe132b0279dac1136e8dcc9f)
· [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/)

Statistics computed by osel from MathArena data (CC BY-NC-SA 4.0). MathArena has not reviewed or endorsed them.

The CSV files in this folder are adapted from that data and are shared under
[CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/), not under the repository's MIT licence.
The code stays MIT. To reuse the tables, credit MathArena, use them for non-commercial purposes only,
and share adaptations under the same licence.
