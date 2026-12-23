"""The three example projects: run every README command and compare it with the output shown there."""

from __future__ import annotations

import json
import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"
PROJECTS = ["pytest-regression-gate", "choose-a-judge", "plan-before-spending"]
# Commands that are documented to end with another exit code than 0.
EXIT_CODES = {"python -m pytest -q --app-version v3": 1}


def _copy(project: str, tmp_path: Path) -> Path:
    # Outside the repository, so nothing can depend on files next to the folder.
    return Path(shutil.copytree(
        EXAMPLES / project, tmp_path / project,
        ignore=shutil.ignore_patterns(".venv", ".osel", "runs", "plan.json", "__pycache__", ".pytest_cache"),
    ))


def _run(command: str, cwd: Path, expected: int = 0) -> str:
    program, *args = shlex.split(command, comments=True)
    argv = {"python": [sys.executable], "osel": [sys.executable, "-m", "osel"]}[program] + args
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PYTEST_", "COV_"))}
    env.update(PYTHONPATH=str(ROOT / "src"), PYTHONIOENCODING="utf-8", COLUMNS="80")
    done = subprocess.run(
        argv, cwd=cwd, env=env, capture_output=True, encoding="utf-8", timeout=120, check=False
    )
    assert done.returncode == expected, (command, done.returncode, done.stdout, done.stderr)
    return done.stdout


def _normalize(text: str) -> str:
    text = re.sub(r"\b\d{8}T\d{6}Z-[0-9a-f]{8}\b", "RUN_ID", text)
    text = re.sub(r"\b(passed|deselected) in \d+\.\d+s", r"\1 in TIME", text)
    # pytest pads its headings to the terminal width.
    lines = text.strip("\n").splitlines()
    return "\n".join(re.sub(r"^([=_])\1+ (.*) \1+$", r"\1 \2 \1", line) for line in lines)


def _assert_shown(shown: str, real: str, command: str) -> None:
    """Every part of the shown block (split at `...` lines) must appear in the output, in order."""
    real, position = "\n" + _normalize(real) + "\n", 0
    for part in re.split(r"^\.\.\.$", shown, flags=re.MULTILINE):
        wanted = "\n" + _normalize(part) + "\n"
        found = real.find(wanted, position)
        assert found >= 0, f"README output for `{command}` is out of date.\nShown:{wanted}\nReal:{real}"
        position = found + len(wanted) - 1


@pytest.mark.parametrize("project", PROJECTS)
def test_readme_commands_and_outputs(project: str, tmp_path: Path) -> None:
    cwd = _copy(project, tmp_path)
    readme = (cwd / "README.md").read_text(encoding="utf-8")
    blocks = re.findall(r"^```(\w*)\n(.*?)^```$", readme, re.MULTILINE | re.DOTALL)
    checked, last_command, output = 0, "", ""
    for language, body in blocks:
        if language == "bash":
            if "pip install" in body:  # the set-up block
                assert "-r requirements.txt" in body
                continue
            commands = body.strip().splitlines()
            outputs = [_run(c, cwd, EXIT_CODES.get(c, 0)) for c in commands]
            last_command, output = commands[-1], outputs[-1]
        else:
            assert language == "text" and last_command, f"unexpected {language!r} block"
            _assert_shown(body, output, last_command)
            if last_command.startswith(("osel", "python plan", "python decide", "python compare")):
                assert _normalize(body) == _normalize(output), f"only part of `{last_command}` is shown"
            checked += 1
    assert checked == {"pytest-regression-gate": 3, "choose-a-judge": 5, "plan-before-spending": 6}[project]
    if project == "pytest-regression-gate":
        # Prose claim in "Limits": the drop that the cases can catch, estimated after step 2.
        _run("python -m pytest -q --app-version v2", cwd)
        power = _run("osel power --from-runs baseline.json runs/current.json", cwd)
        assert "a gap of 8.5 points or more with 80% power" in power and "8.5 points" in readme


@pytest.mark.parametrize("project", PROJECTS)
def test_own_tests_pass(project: str, tmp_path: Path) -> None:
    assert " passed" in _run("python -m pytest -q", _copy(project, tmp_path))


def test_committed_baseline_holds_the_v1_scores(tmp_path: Path) -> None:
    cwd = _copy("pytest-regression-gate", tmp_path)
    committed = json.loads((cwd / "baseline.json").read_text(encoding="utf-8"))
    _run("python -m pytest -q --app-version v1 --record-baseline", cwd)
    fresh = json.loads((cwd / "baseline.json").read_text(encoding="utf-8"))
    for key in ("dataset", "metrics", "aggregates", "examples"):
        assert committed[key] == fresh[key], key


@pytest.mark.parametrize("project", PROJECTS)
def test_synthetic_data_is_labelled(project: str) -> None:
    folder = EXAMPLES / project
    assert "**The data is synthetic.**" in (folder / "README.md").read_text(encoding="utf-8")
    files = [p for p in folder.rglob("*.jsonl") if ".osel" not in p.parts]
    assert files
    for path in files:
        for line in path.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            assert row.get("synthetic") is True or row["metadata"]["synthetic"] is True, path


def test_docs_page_lists_every_project() -> None:
    page = (ROOT / "docs" / "example-projects.md").read_text(encoding="utf-8")
    assert all(f"/tree/main/examples/{project})" in page for project in PROJECTS)
