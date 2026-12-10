# Reproducibility checklist

Tick every item before labelling a study *confirmed*. An outside reviewer ticks the last section for *independently reproduced*.

## Protocol
- [ ] Protocol committed with a date before the main run
- [ ] Deviations log complete
- [ ] Primary outcome and analysis fixed in advance

## Data
- [ ] Every dataset has source, version, verified license (URL + access date) and hash
- [ ] Subsampling and exclusions documented with seeds
- [ ] Data published, or download script + hashes if redistribution is not allowed

## Code and environment
- [ ] All scripts in the study folder; no manual steps outside the README
- [ ] Dependencies pinned; `environment.json` captured
- [ ] Master seed and seed derivation documented
- [ ] Fresh-clone rerun by the authors reproduces `results/summary.csv` exactly (or within stated tolerance for nondeterministic parts)

## Results
- [ ] All pre-registered outcomes reported, including null and negative results
- [ ] Intervals, n and Monte Carlo error shown
- [ ] Limitations and threats to validity listed
- [ ] `MANIFEST.json` lists every artifact with SHA-256

## Independent reproduction
- [ ] Reviewer outside the work followed the README on a clean machine
- [ ] Reviewer's report (environment, commands, differences found) linked from `RESULTS.md`
