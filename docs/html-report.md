# Share a comparison as HTML

`osel compare` can also write its result as one HTML file, for someone who does not have osel: attach it to an email, keep it as a CI artifact, or hand it in with coursework.

```bash
osel compare baseline.json current.json --html report.html
```

The file has its styles inline, uses no JavaScript and loads nothing from the network, so it opens offline in any browser. It has light, dark and print styles, and a stacked layout for narrow screens.

`FILE` is replaced if it exists, except that `osel` refuses (exit 2) to overwrite either of the two runs being compared, or to write to something that is not a regular file (a directory or a device such as `/dev/null`).

The normal output is still printed, so `--html` combines with `--json` and `--paired-method auto`.

## What it shows

- Each metric's baseline, current, delta, paired interval, number of paired examples, method and result. p-values and flip counts appear for pass/fail metrics with `--paired-method auto`.
- A sentence per metric on how to read its interval. `DEGRADED (CI includes 0)` means the same as in the text output: the comparison does not settle whether the metric changed. It does **not** mean the runs perform the same.
- When the runs did not score the same examples (some failed in one run), the row uses only the examples scored in both, so baseline, current and delta add up. A note gives each run's own mean and count. If no example was scored in both, the result is `UNKNOWN`.
- `(stored means do not match scores)` when a run file's stored means disagree with its own per-example scores. osel does not write such files, so the file was edited or damaged. The result is not coloured.
- All warnings, from the comparison and from both runs.
- Run names and IDs, creation times, dataset identity, example counts and how many examples had errors.
- The examples that changed: those with a different score on any shared metric, or scored in only one run.

The statistics are the ones `osel compare` computed; see [Comparing runs & statistics](statistics.md).

## Large runs

At most 100 changed examples are listed, with the total stated ("Showing 100 of 412 changed examples"). Examples that got worse on any metric come first, so a capped list is not a representative sample. Change the cap with `--html-max-examples N`; `0` lists none. With `--allow-incompatible`, the "dataset changed" message can still name a few example IDs, even with `0`.

## Check before you share

| In the report | Default |
|---|---|
| Run names, example IDs, metric names, warnings, scores | included |
| Dataset file name | included, without its folder |
| Model outputs and error messages of the listed examples | left out; `--html-include-outputs` adds them |
| Example inputs and references | never included (run files do not store them) |
| Evaluation config and environment details | never included |

Example IDs, names and warnings can be sensitive too, for example if an ID is an email address. With `--html-include-outputs`, each output and each error message is cut at 2,000 characters, with the full length stated. Outputs and errors can quote the input, so read the file before sending it.

## Incompatible runs

With `--allow-incompatible`, the report starts with an INCOMPATIBLE notice and the reasons, shows aggregate deltas only, and does not list changed examples.
