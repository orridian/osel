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

## AIME 2026

All **30 adjacent pairs** are unresolved. Of 32 models, 31 have a first attempt on all 30 questions.
The converter excludes one model, Qwen3.5-4B (24/30). With so few questions, many ties are expected.

The six questions outside the shared set account for **43 of 48 errors**. Holding the same 31
complete models fixed shows why the choice of questions matters:

| First attempts | Perfect scores | Adjacent pairs resolved | Other models separated from #1 |
|---|---:|---:|---:|
| 24 questions also answered by Qwen3.5-4B | 28/31 | 0/30 | 0/30 |
| All 30 questions (CSV tables) | 4/31 | 0/30 | 1/30 |

Four models tied at 30/30. The audit sorts ties by name, so Claude-Opus-4.8 (max) appears
first in the CSV and serves as the reference model.

Only Qwen3-4B-2507-Think separates from that reference. Claude wins 6–0 on their discordant
questions (two-sided McNemar p = 0.03125). On the shared questions the same pair splits 3–0
(p = 0.25). The audit tests each pair separately without adjusting for multiple comparisons.
The data do not establish why the six questions are missing.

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
curl -fL 'https://huggingface.co/datasets/MathArena/aime_2026_outputs/resolve/0af815624720a079534608f0fa2a66dffe96a7b6/data/train-00000-of-00001.parquet' -o "$work/aime_2026.parquet"
python "$audit/convert_matharena.py" "$work/aime_2026.parquet" "$work/input" --contest aime_2026 --questions 30
python "$audit/audit.py" "$work/input" "$audit/results-matharena"
python "$audit/tied_groups.py" "$work/input" "$audit/results-matharena"
```

The converter defaults to `--contest aime_2025 --questions 30`. For another contest, set both
arguments and put its JSONL in the same input directory before running the two audit scripts.
Each script rebuilds its tables from all the JSONL files in that directory.

For the 24-question check, take the `problem_idx` values with `idx_answer == 0` for Qwen3.5-4B.
In a separate directory, filter the converted AIME 2026 JSONL to those IDs (prefixed with
`aime_2026/`) and rerun both scripts there. Keep the same 31 models. Both analyses use
MathArena's published `correct` flags and pair by question ID. Some IDs have more than one
recorded prompt version. For the one separated pair, the first-attempt `user_message` fields
match on all 30 questions.

[MathArena #50](https://github.com/eth-sri/matharena/issues/50) reports two prompt versions
for AIME 2026 question 10 and asks why 165 counts as correct when `gold_answer` is 156.
[MathArena accepted both answers](https://github.com/eth-sri/matharena/issues/31#issuecomment-4669597037)
because of a typo in the original wording. In the pinned revision, all 12 rows marked correct
for 165 are later attempts, so neither analysis includes them.

## Data

[MathArena AIME 2025 outputs, revision 3a7dea4a6b4a1f16fe132b0279dac1136e8dcc9f](https://huggingface.co/datasets/MathArena/aime_2025_outputs/tree/3a7dea4a6b4a1f16fe132b0279dac1136e8dcc9f)
· [MathArena AIME 2026 outputs, revision 0af815624720a079534608f0fa2a66dffe96a7b6](https://huggingface.co/datasets/MathArena/aime_2026_outputs/tree/0af815624720a079534608f0fa2a66dffe96a7b6)
· [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/)

Statistics computed by osel from MathArena data (CC BY-NC-SA 4.0). MathArena has not reviewed or endorsed them.

The CSV files in this folder are adapted from that data and are shared under
[CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/), not under the repository's MIT licence.
The code stays MIT. To reuse the tables, credit MathArena, use them for non-commercial purposes only,
and share adaptations under the same licence.
