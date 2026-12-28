---
title: "Compare two result files in your browser"
description: "Drop two promptfoo result files, or two CSV or JSONL files of pass/fail scores, and see whether the difference is larger than chance. Nothing to install."
---

# Is the difference between these two files real?

Drop two result files from the **same items**, A and B. The page matches the items, counts the
**flips** (items where one passes and the other fails) and tells you whether the difference could
easily be chance. There is nothing to install.

Your files never leave your browser. The page reads them on your computer: comparing them makes no
network request, and neither the files nor the results are stored. It shows item ids, provider names
and prompt labels, which in promptfoo can include the start of the prompt. It does not show model
outputs. A link copied from a result holds only the four counts.

<style>
.osel-files { margin: 1em 0 2em; }
.osel-files-grid { display: grid; gap: .8rem; grid-template-columns: repeat(auto-fit, minmax(min(15rem, 100%), 1fr)); }
.osel-files-drop { border: 2px dashed var(--md-default-fg-color--light); border-radius: .2rem; min-width: 0; padding: .8rem; }
.osel-files label { display: block; font-weight: 700; margin-bottom: .2rem; }
.osel-files input, .osel-files select { box-sizing: border-box; font: inherit; max-width: 100%; width: 100%; }
.osel-files select { background: var(--md-default-bg-color); color: var(--md-default-fg-color); font-size: max(16px, .8rem); padding: .3rem; }
.osel-files .md-button { margin: 0 .6rem .6rem 0; }
.osel-files button[disabled] { cursor: not-allowed; opacity: .5; }
.osel-files :is(input, select, button):focus-visible { outline: 3px solid var(--md-typeset-a-color); outline-offset: 2px; }
.osel-files p, .osel-files li, .osel-files td, .osel-files th { overflow-wrap: anywhere; }
.osel-files pre code { overflow-x: auto; }
.osel-files-warning { border-left: .25rem solid currentcolor; padding-left: .6rem; }
.osel-calc-verdict { font-size: 1.15em; }
.osel-calc-share .md-button { margin: 0 .6rem .6rem 0; }
</style>
<noscript><p><strong>This page needs JavaScript.</strong> Without it, use <code>osel compare --paired-method auto</code>.</p></noscript>

<div class="osel-files">
<div class="osel-files-grid">
<div class="osel-files-drop" id="osel-files-drop-a">
<label for="osel-files-file-a">File A (before, or baseline)</label>
<input type="file" id="osel-files-file-a" accept=".json,.jsonl,.ndjson,.csv,.tsv,.tab" disabled>
<p>Choose a file or drop it here.</p>
<div id="osel-files-choice-a"></div>
</div>
<div class="osel-files-drop" id="osel-files-drop-b">
<label for="osel-files-file-b">File B (after, or new version)</label>
<input type="file" id="osel-files-file-b" accept=".json,.jsonl,.ndjson,.csv,.tsv,.tab" disabled>
<p>Choose a file or drop it here.</p>
<div id="osel-files-choice-b"></div>
</div>
</div>
<div id="osel-files-choice-columns"></div>
<p><button type="button" class="md-button md-button--primary" id="osel-files-example" disabled>Try it with example files</button>
<button type="button" class="md-button" id="osel-files-clear" disabled>Clear</button></p>
<p>The example files are small made up data, not results of a real model.</p>
<div id="osel-files-error" role="alert"></div>
<div id="osel-files-status" role="status"></div>
<div class="osel-calc-share" id="osel-files-share"></div>
<p id="osel-files-copied" role="status"></p>
<div id="osel-files-details"></div>
</div>

<script src="../javascripts/paired-calculator.js"></script>
<script src="../javascripts/compare-files.js"></script>

## Which files work

- **promptfoo results** written with `promptfoo eval -o results.json`. If a file has several
  prompts or providers, you choose one for A and one for B. You may drop the same file twice.
- **CSV or JSON Lines** (also TSV) with one row per question, an id column and a pass/fail column, as
  [`osel import scores`](compare-scores.md) reads them. Pass/fail means `1`/`0`, `true`/`false` or
  `pass`/`fail`. The columns are `id` and `score`, or the two you choose.

Items are matched by id, never by row order. For promptfoo the id is the test's position plus a
hash of its `vars`, as in [Compare two promptfoo runs](howto-promptfoo.md).

## What the page refuses

The page is never meant to accept a file that osel refuses.

- **Items that are only in one file.** `osel compare` calls such runs not comparable.
- **Graded scores**, such as 0.7. Use `osel import scores` and `osel compare`.
- Duplicate or empty ids, broken files, runs made with `--repeat`, and files over 50 MB or
  1,000,000 items, or promptfoo files with more than 500 prompt and provider columns.

Items with a provider or grader error in promptfoo count as fails, as `osel import` counts them. Rows
with an empty score are left out of the comparison. Both are announced above the result.

## Where osel does more

The page compares one pass/fail result. osel also compares named metrics and graded scores, pairs ids
made of several columns, filters rows with `--where`, reads JSON arrays and gzip files, and saves each
run with its settings. See [Quick start](quickstart.md). For the method behind the result, see
[Comparing runs & statistics](statistics.md).
