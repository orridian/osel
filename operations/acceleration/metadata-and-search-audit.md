# PyPI metadata and search-discovery audit (Tasks 2.1, 2.2, 2.4)

## PyPI metadata (`pyproject.toml`)

| Field | Before | After (this branch) | Check |
|---|---|---|---|
| Documentation URL | GitHub tree (#24) | `https://orridian.github.io/osel/docs/` | HTTP 200 |
| Homepage | GitHub repo | Project website | HTTP 200 |
| Source, Changelog | missing | added | HTTP 200 |
| Python classifiers | `3` only | 3.10–3.13 + `3 :: Only` (matches the CI matrix and `requires-python`) | ci.yml |
| OS classifier | missing | `OS Independent` (CI covers Linux/macOS/Windows) | ci.yml |
| Topic | Testing | + `Scientific/Engineering :: Artificial Intelligence` | |
| Keywords | 4 generic | 9, all describing real features | |
| License | `MIT` SPDX + `license-files` | unchanged (correct under PEP 639) | |

Verification: `python -m build` then `twine check dist/*` gave **PASSED** for both the wheel and the sdist, and METADATA contains the new fields. PyPI only shows the new metadata after the next release.

## Website / search

| Check | Finding | Action |
|---|---|---|
| robots.txt | Sitemap pointed to `osel.example` | Fixed: generated at build time from `site` + `BASE_URL` |
| Meta description | Generic | Fixed: positioning line from the mandate |
| Homepage | No install command; organization-first | Fixed: promise + `pip install osel` + quickstart link |
| Canonical URLs | Present (`<link rel="canonical">`) | OK |
| Sitemap | 12 URLs (verified after Astro 7) | OK. Docs (MkDocs) have their own sitemap; consider linking it in robots.txt |
| Docs `site_url` default | `https://osel.example/docs/` fallback in `mkdocs.yml` | Only used outside CI; low risk, but set a real default |
| Titles | `OSEL — Open Source Engineering Lab` on the homepage | Consider `OSEL — reproducible AI evaluation in Python` |
| Search intent | People search "compare two LLM outputs statistically", "LLM regression test CI", "bootstrap confidence interval accuracy" | The four article drafts target these; no keyword stuffing |
| Broken links | `website/scripts/check-links.mjs` runs in CI | OK |
