"""Capture the environment of a study run as JSON (stub; stdlib only).

Usage: python capture_environment.py > environment.json
Extend per study (e.g. GPU details, model revisions) and document additions in the README.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import platform
import subprocess  # noqa: S404 - fixed command, no user input
import sys
from importlib import metadata


def _git_commit() -> str | None:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "HEAD"],  # noqa: S603, S607 - fixed git command, no user input
            capture_output=True,
            text=True,
            check=True,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return out.stdout.strip() or None


def _version(pkg: str) -> str | None:
    try:
        return metadata.version(pkg)
    except metadata.PackageNotFoundError:
        return None


def capture() -> dict[str, object]:
    return {
        "captured_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "python": sys.version,
        "implementation": platform.python_implementation(),
        "platform": platform.platform(),
        "machine": platform.machine(),
        "processor": platform.processor(),
        "cpu_count": os.cpu_count(),
        "git_commit": _git_commit(),
        "osel_version": _version("osel"),
        "packages": sorted(f"{d.metadata['Name']}=={d.version}" for d in metadata.distributions()),
        # TODO(study): add GPU/accelerator info, model identifiers and revisions, inference settings.
    }


if __name__ == "__main__":
    json.dump(capture(), sys.stdout, indent=2)
    sys.stdout.write("\n")
