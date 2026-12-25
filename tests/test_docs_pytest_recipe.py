"""Execute the exact pytest recipe shown in the API documentation."""

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("degrade,expected_code", [(False, 0), (True, 1)])
def test_documented_pytest_recipe(tmp_path: Path, degrade: bool, expected_code: int) -> None:
    document = (ROOT / "docs" / "api.md").read_text(encoding="utf-8")
    section = document.split("## Gate an evaluation from pytest", 1)[1].split("\n## ", 1)[0]
    snippet = section.split("```python\n", 1)[1].split("```", 1)[0]
    if degrade:
        target = '"b": "4"'
        assert snippet.count(target) == 1
        snippet = snippet.replace(target, '"b": "5"')
    recipe = tmp_path / "test_evaluation.py"
    recipe.write_text(snippet, encoding="utf-8")
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", str(recipe)],
        cwd=tmp_path,
        capture_output=True,
        encoding="utf-8",
        timeout=30,
        check=False,
    )
    assert result.returncode == expected_code, (result.stdout, result.stderr)
    if degrade:
        assert "assert 0.5 >= 0.75" in result.stdout
    else:
        assert "1 passed" in result.stdout
