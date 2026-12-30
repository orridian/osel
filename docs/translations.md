# Translations

!!! warning "Community translation — machine-assisted, awaiting review by a native speaker; the English version is authoritative"
    Every translated page below was produced with machine assistance. **None has been reviewed by a native speaker yet.**
    If a translation and the English page disagree, the English page is correct.

## Available languages

| Language | Pages | Class notebook | Review status |
|---|---|---|---|
| 简体中文 (Chinese, Simplified) | [首页 / README 快速上手](zh/index.md) · [快速上手](zh/quickstart.md) · [教学](zh/teaching.md) | [zh notebook](https://github.com/orridian/osel/blob/main/examples/notebooks/zh/is-my-model-really-better.ipynb) | awaiting native review |
| Português (Brasil) | [Início / README](pt-BR/index.md) · [Início rápido](pt-BR/quickstart.md) · [Ensino](pt-BR/teaching.md) | [pt-BR notebook](https://github.com/orridian/osel/blob/main/examples/notebooks/pt-BR/is-my-model-really-better.ipynb) | awaiting native review |
| 日本語 (Japanese) | [トップ / README](ja/index.md) · [クイックスタート](ja/quickstart.md) · [授業](ja/teaching.md) | [ja notebook](https://github.com/orridian/osel/blob/main/examples/notebooks/ja/is-my-model-really-better.ipynb) | awaiting native review |

Only onboarding pages are translated. Reference pages (CLI, config, statistics) stay English-only,
so links from translated pages to them go to the English version.

## Help review a translation (good first contribution)

If you are a native or fluent speaker of one of these languages, reviewing a translation is one of
the most useful first contributions you can make. You do not need to know the code.

1. Open a translated page next to its English original (the link is in the note at the top of every page).
2. Check that the prose reads naturally and says the same thing as the English. Fix wording,
   terminology and tone. Keep common technical terms recognisable (for example
   "confidence interval", "baseline", "exit code" may stay in English or appear in parentheses).
3. **Do not change** commands, code blocks, numbers, file names or program output. They must stay
   identical to the English page.
4. Edit the Markdown file under `docs/<lang>/` (use the pencil icon on the page) and open a pull request.
5. For the notebook, edit `examples/notebooks/i18n/<lang>.json` (markdown cell index → text), then run
   `python scripts/build_translated_notebooks.py <lang>`. Code cells are copied unchanged from the English notebook.
6. In the pull request, say which pages you reviewed. When a native speaker has reviewed a whole page,
   a maintainer updates the note at its top and the status in the table above. Until then the
   "awaiting review" note stays.

**Keeping in sync:** a pull request that changes an English onboarding page or notebook cell should update the matching `docs/<lang>/` page or `examples/notebooks/i18n/<lang>.json` entry (rebuilding with the script), or open an issue tagging the translation as out of date.

When an English page changes, its translation can fall behind. If you notice that, open an issue
or a pull request; the English version always wins.

## Adding a new language

Open an issue first. A new language is added as a folder `docs/<lang>/` with the same three pages
and the same review note, plus a row in the table above. OSEL adds no i18n plugin and no runtime
dependency for translations: the pages are ordinary MkDocs pages.
