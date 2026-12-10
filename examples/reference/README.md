# Reference demos

Three self-contained, end-to-end demos of the workflows osel is built for. Each has a seeded,
standard-library data generator, exact commands, the real output those commands print, and the
limits of what the output means. Their claims are checked by `tests/test_reference_demos.py`.

All data here is **synthetic**. It demonstrates the method, not the performance of any real model.

| Demo | Question it answers | Key commands |
|---|---|---|
| [A. prompt-regression](prompt-regression/README.md) | Did a prompt change regress, and how does the gate decide? What can 30 examples tell you? | `compare`, `check --max-drop`, `check --require-ci` |
| [B. model-comparison](model-comparison/README.md) | Which of two models is better on the same examples, with what uncertainty? | `compare`, `report --format markdown` |
| [C. ci-regression](ci-regression/README.md) | How do I gate pull requests in GitHub Actions, and what do exit codes 0/1/2/3 mean? | `check` in an example workflow |

New to osel? Start with the [quick start](../../docs/quickstart.md) and the smaller
[demos](../demos/README.md) (reproducibility, a regression, uncertainty). The
[paired-CI tutorial](../../docs/tutorial-paired-ci.md) explains why the comparisons here are paired.
