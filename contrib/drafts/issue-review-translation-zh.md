<!-- DRAFT — not posted. A maintainer decides whether and when to open this issue. -->
Title: Help review the 简体中文 (Chinese, Simplified) translation / 帮忙审校中文翻译

Labels (suggested): good first issue, documentation, translation

OSEL has a **machine-assisted** 简体中文 (Chinese, Simplified) translation of its onboarding pages. **No native speaker has reviewed it yet**, and every page says so. We would love help from a native or fluent speaker.

帮忙审校中文翻译

**Pages to review** (each has its English original linked at the top):

- [ ] `docs/zh/index.md` (README quick start)
- [ ] `docs/zh/quickstart.md`
- [ ] `docs/zh/teaching.md`
- [ ] Class notebook text: `examples/notebooks/i18n/zh.json` (rebuild with `python scripts/build_translated_notebooks.py zh`)

**What to check:** natural wording, correct terminology, same meaning as the English page. Keep commands, code, numbers and program output exactly as they are.

**How:** see [docs/translations.md](https://github.com/orridian/osel/blob/main/docs/translations.md). You can review one page per pull request. No coding needed.

After a page is reviewed by a native speaker, a maintainer updates its review note. The English version stays authoritative.
