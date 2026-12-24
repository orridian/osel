<!-- DRAFT — not posted. A maintainer decides whether and when to open this issue. -->
Title: Help review the 日本語 (Japanese) translation / 日本語訳のレビューにご協力ください

Labels (suggested): good first issue, documentation, translation

OSEL has a **machine-assisted** 日本語 (Japanese) translation of its onboarding pages. **No native speaker has reviewed it yet**, and every page says so. We would love help from a native or fluent speaker.

日本語訳のレビューにご協力ください

**Pages to review** (each has its English original linked at the top):

- [ ] `docs/ja/index.md` (README quick start)
- [ ] `docs/ja/quickstart.md`
- [ ] `docs/ja/teaching.md`
- [ ] Class notebook text: `examples/notebooks/i18n/ja.json` (rebuild with `python scripts/build_translated_notebooks.py ja`)

**What to check:** natural wording, correct terminology, same meaning as the English page. Keep commands, code, numbers and program output exactly as they are.

**How:** see [docs/translations.md](https://github.com/orridian/osel/blob/main/docs/translations.md). You can review one page per pull request. No coding needed.

After a page is reviewed by a native speaker, a maintainer updates its review note. The English version stays authoritative.
