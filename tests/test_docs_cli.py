import argparse
import re
from pathlib import Path

from osel.cli import build_parser


def _leaf_commands(parser: argparse.ArgumentParser, prefix: str = "osel") -> set[str]:
    commands = set()
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            for name, child in action.choices.items():
                commands.update(_leaf_commands(child, f"{prefix} {name}"))
    return commands or {prefix}


def test_cli_docs_lists_every_command() -> None:
    docs = Path(__file__).resolve().parents[1] / "docs" / "cli.md"
    rows = re.findall(r"^\|\s*`(osel [^`]+)`\s*\|", docs.read_text(encoding="utf-8"), re.MULTILINE)
    missing = sorted(
        command
        for command in _leaf_commands(build_parser())
        if not any(row == command or row.startswith(command + " ") for row in rows)
    )
    assert not missing, f"Missing CLI documentation: {', '.join(missing)}"
