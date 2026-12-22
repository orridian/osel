"""Build translated copies of the class notebook.

Reads examples/notebooks/i18n/<lang>.json (markdown cell index -> translated text) and writes
examples/notebooks/<lang>/is-my-model-really-better.ipynb. Code cells (and their outputs) are
copied unchanged from the English notebook; only markdown cells are replaced. Fails if a
translation targets a non-markdown cell or if any markdown cell is left untranslated.

Usage: python scripts/build_translated_notebooks.py [lang ...]
Re-execute afterwards with: jupyter nbconvert --to notebook --execute --inplace <file>
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NB_DIR = ROOT / "examples" / "notebooks"
SOURCE = NB_DIR / "is-my-model-really-better.ipynb"


def build(lang: str) -> Path:
    nb = json.loads(SOURCE.read_text(encoding="utf-8"))
    tr = json.loads((NB_DIR / "i18n" / f"{lang}.json").read_text(encoding="utf-8"))
    md = {i for i, c in enumerate(nb["cells"]) if c["cell_type"] == "markdown" and "".join(c["source"]).strip()}
    for key, text in tr.items():
        i = int(key)
        if nb["cells"][i]["cell_type"] != "markdown":
            raise SystemExit(f"{lang}: cell {i} is not markdown")
        nb["cells"][i]["source"] = text.splitlines(keepends=True)
    missing = md - {int(k) for k in tr}
    if missing:
        raise SystemExit(f"{lang}: untranslated markdown cells {sorted(missing)}")
    out = NB_DIR / lang / SOURCE.name
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(nb, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return out


if __name__ == "__main__":
    langs = sys.argv[1:] or sorted(p.stem for p in (NB_DIR / "i18n").glob("*.json"))
    for lang in langs:
        print(build(lang))
