"""Every docs page named in website/public/llms.txt must exist."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_llms_txt_links_to_existing_docs_pages() -> None:
    text = (ROOT / "website/public/llms.txt").read_text(encoding="utf-8")
    pages = re.findall(r"https://orridian\.github\.io/osel/docs/([^)\s]*?)/?\)", text)
    assert len(pages) > 10
    assert [p for p in pages if not (ROOT / "docs" / f"{p}.md").is_file()] == []
