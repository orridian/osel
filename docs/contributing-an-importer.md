# Contributing an importer

An *importer* turns another evaluation tool's results file into an osel run, so two runs of that
tool can be compared example by example with osel's paired statistics. osel already imports
[lm-evaluation-harness](howto-lm-eval.md) and [promptfoo](howto-promptfoo.md). We would like
importers for many more tools, and we can't write them all, so this page is the full recipe.

## Quick start

```bash
python scripts/new_importer.py ragas
```

This writes, without overwriting anything:

| File | What to do with it |
|---|---|
| `src/osel/importers/ragas.py` | the importer skeleton, built on the shared kit; fill in the TODOs |
| `tests/test_import_ragas.py` | skipped test stubs for the cases reviewers will ask about |
| `tests/fixtures/ragas/README.md` | record where each fixture came from |
| `docs/howto-ragas.md` | the user guide skeleton |
| `CHANGELOG.md` | a line under *Unreleased / Added* |
| `tests/test_importer_conformance.py` | a commented-out conformance case to enable |

Then export the function in `src/osel/importers/__init__.py` and `src/osel/__init__.py`, add an
`osel import ragas` sub-command in `src/osel/cli.py` (copy `import promptfoo`), and add the docs
page to `mkdocs.yml`.

## The contract

### 1. osel never re-scores

Import the tool's own per-example scores. If a metric only exists at corpus level (BLEU over a
corpus, F1 aggregations), refuse it with a message that says so; don't invent a per-example value.
The mean of each imported metric must equal the summary the tool itself prints or writes for the
same file. Test this.

### 2. The pairing key

Each example ID must identify *the same test case* in two runs of the tool, and nothing else.

- Use the tool's own stable test or sample ID if it has one.
- If it only has a position (row index, `testIdx`), combine it with a hash of the test's content:
  `_kit.pair_id(position, content)`. A position alone silently mis-pairs rows once a test is added,
  removed or reordered; a hash alone can't tell apart two tests with identical inputs.
- Never include the model, prompt template, provider or run ID. Those are what users compare.
- Refuse a test case when every content field that goes into the key is empty (`null`, `""`,
  `{}`): the ID would then be only a position, which is exactly the silent mis-pairing the hash
  is there to prevent.
- Put content hashes, not raw inputs, in `example["input"]`, so dataset identity changes when
  the test set changes and run files don't copy user data.

### 3. Refuse, don't guess

Every malformed input raises `osel.errors.InvalidInputError`, which the CLI turns into exit code 2
with a one-line message. No tracebacks, no silent skipping. In particular, refuse:

- **duplicates**: one ID twice usually means several runs concatenated (`_kit.refuse_duplicates`);
- **repeats**: `--repeat`, epochs, trials or samples-per-item give several results per test, which
  are not independent examples. Detect the tool's own repeat markers and point users to
  `osel compare-repeated`;
- **non-finite or non-numeric scores** (`_kit.finite_number`): `NaN`, `inf`, `null`, strings;
- **unsupported format versions**: check the version field and list the supported ones;
- **ambiguous selections**: if a file holds several models, prompts or filters, require the user to
  choose one and list the choices in the error.

### 4. Metric direction

Never infer whether higher or lower is better from the data (for example from the values' range
or a metric's name). Default to higher-is-better, let the user override per metric
(`--lower-is-better NAME`), and if the tool's file itself declares a direction, use it and refuse
a user override that contradicts it. An override naming a metric that is not imported is an error.

### 5. Untrusted input

Results files come from other people. Read them with `_kit.read_text` / `read_json` /
`read_jsonl`, which cap the file size and turn decode errors and absurdly deep JSON into
`InvalidInputError`. Never `eval`, unpickle or import anything from the file. Don't follow paths
found inside the file. The kit also handles three traps of Python's own JSON handling that every
importer must survive (the conformance suite checks them):

- split JSON Lines on `\n` only. `str.splitlines()` also splits on U+2028, U+2029 and U+0085,
  which are legal raw inside JSON strings, so it breaks valid files written with
  `ensure_ascii=False`;
- `json.loads` raises a plain `ValueError` (not `JSONDecodeError`) for integers over 4300 digits
  and `RecursionError` for very deep nesting: catch both;
- an escaped unpaired surrogate (`"\ud800"`) loads fine but cannot be UTF-8 encoded for hashing:
  refuse it, don't hash it some other way.

### 6. Real files in tests

Fixtures must be produced by the real tool (trimmed to a few examples), with
`tests/fixtures/<tool>/README.md` saying the tool version and the exact command. Hand-written
fixtures are only for edge cases the tool can't easily produce (and must be labelled as such).
Past reviews found importers that passed every hand-written test and failed on the first real file.

### 7. Conformance suite

`tests/test_importer_conformance.py` runs the same checks on every registered importer: unique
string IDs, finite scores, `record.config["importer"]` set, deterministic output, duplicate test
refused, twelve kinds of garbage refused, missing file refused, Unicode line separators inside strings accepted, huge integers,
deep nesting and unpaired surrogates refused, and `osel import NAME garbage` exiting with code 2. Enable your `Case` there; your PR can't be merged until it passes.

## Reviewer checklist

These are the issues our independent reviews of the lm-eval and promptfoo importers actually found.
Reviewers will go through them; check them yourself first.

- [ ] IDs pair the same test across two real runs, and stop pairing when the test list changes
      (insert or reorder a test in a fixture and check).
- [ ] A repeated run (`--repeat` / epochs / trials), including older versions of the tool that
      record repeats differently, is refused or detected and warned about.
- [ ] Duplicate IDs in one file are refused.
- [ ] Legacy and stringified formats: older format versions are parsed or refused with a version
      message; a single string where a list is expected (e.g. one metric name) is not split into
      letters; numbers serialised as strings are handled deliberately.
- [ ] `bool` is not accepted where an integer index is expected (`True` is an `int` in Python).
- [ ] Size and depth caps apply to the untrusted file; huge integers, deep nesting and unpaired
      surrogates are refused with exit 2; JSON Lines are not split with `str.splitlines()`.
- [ ] Metric direction is never inferred from the data: higher-is-better by default, explicit
      `--lower-is-better` override, error on a contradiction with what the file declares.
- [ ] A test case whose pairing-key content fields are all empty is refused (the ID would be only
      a position).
- [ ] The mean of each imported metric matches the tool's own summary for the fixture.
- [ ] Every error message says what is wrong and what to do (which flag, which command).
- [ ] The how-to page shows the exact tool command that writes the file, the metric table, the
      pairing key, and what is refused.
- [ ] `CHANGELOG.md` has a line under *Unreleased*.

## How reviews work

1. Open a draft PR early; say which tool version you tested with. Write other projects' issue
   and PR numbers as plain text (`promptfoo issue 1234`), not as links or `owner/repo#1234`:
   GitHub cross-references notify their maintainers.
2. CI runs tests (including conformance), `ruff`, `mypy --strict` and `mkdocs build --strict`.
3. A maintainer reviews the contract and the checklist above, then an independent reviewer runs
   the importer on fresh real output from the tool (not your fixtures).
4. Findings come back as review comments; we aim for a first response within 14 days.
5. Importers are credited in the release notes (with your consent).

Code you can copy from: `src/osel/importers/_kit.py` (shared helpers),
`src/osel/importers/promptfoo.py` (position + content-hash pairing, repeat detection, column
selection) and `src/osel/importers/lm_eval.py` (the tool's own IDs and hashes).
