<!-- DRAFT — not posted. A maintainer decides whether and when to open this issue. -->
Title: Help review the Português (Brasil) translation / Ajude a revisar a tradução em português

Labels (suggested): good first issue, documentation, translation

OSEL has a **machine-assisted** Português (Brasil) translation of its onboarding pages. **No native speaker has reviewed it yet**, and every page says so. We would love help from a native or fluent speaker.

Ajude a revisar a tradução em português

**Pages to review** (each has its English original linked at the top):

- [ ] `docs/pt-BR/index.md` (README quick start)
- [ ] `docs/pt-BR/quickstart.md`
- [ ] `docs/pt-BR/teaching.md`
- [ ] Class notebook text: `examples/notebooks/i18n/pt-BR.json` (rebuild with `python scripts/build_translated_notebooks.py pt-BR`)

**What to check:** natural wording, correct terminology, same meaning as the English page. Keep commands, code, numbers and program output exactly as they are.

**How:** see [docs/translations.md](https://github.com/orridian/osel/blob/main/docs/translations.md). You can review one page per pull request. No coding needed.

After a page is reviewed by a native speaker, a maintainer updates its review note. The English version stays authoritative.
