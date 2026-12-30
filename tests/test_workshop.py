"""The workshop starter + solution commands produce the outputs documented in
programs/workshop/solutions/README.md."""

from __future__ import annotations

import filecmp
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

WORKSHOP = Path(__file__).parent.parent / "programs" / "workshop"
STARTER = WORKSHOP / "starter"
SOLUTIONS = WORKSHOP / "solutions"
IDENTITY = "sha256:bb0ecd051f2839393feaa45f21bbc48405ac50959967a52dc5f3052eeaadaad3"


def osel(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "osel", *args], cwd=cwd, capture_output=True, text=True
    )


@pytest.fixture(scope="module")
def ws(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A fresh copy of the starter folder with baseline + candidate runs recorded."""
    d = tmp_path_factory.mktemp("workshop")
    for f in STARTER.iterdir():
        if f.suffix in {".jsonl", ".yaml", ".py"}:
            shutil.copy(f, d)
    for cfg, out in [
        ("config_v1.yaml", "baseline.json"),
        ("config_v2.yaml", "candidate_v2.json"),
        ("config_v3.yaml", "candidate_v3.json"),
    ]:
        r = osel(d, "eval", "run", cfg, "--output", out)
        assert r.returncode == 0, r.stderr
    return d


def test_starter_is_regenerated_identically(tmp_path: Path) -> None:
    shutil.copy(STARTER / "make_starter.py", tmp_path)
    subprocess.run([sys.executable, "make_starter.py"], cwd=tmp_path, check=True)
    for f in tmp_path.glob("*.jsonl"):
        assert filecmp.cmp(f, STARTER / f.name, shallow=False), f.name


def test_validate(ws: Path) -> None:
    r = osel(ws, "dataset", "validate", "reviews.jsonl")
    assert r.returncode == 0
    assert f"VALID: reviews.jsonl: 40 examples, identity {IDENTITY}" in r.stdout

    r = osel(ws, "dataset", "validate", "reviews_broken.jsonl")
    assert r.returncode == 2
    out = r.stdout + r.stderr
    assert "3 problem(s)" in out
    assert "duplicate id 'r01'" in out
    assert "unknown field(s) 'refrence'" in out
    assert "row 7: invalid JSON" in out


def test_identity_ignores_line_order_but_not_content(ws: Path, tmp_path: Path) -> None:
    lines = (ws / "reviews.jsonl").read_text(encoding="utf-8").splitlines(keepends=True)
    (tmp_path / "reordered.jsonl").write_text("".join(reversed(lines)), encoding="utf-8")
    assert IDENTITY in osel(tmp_path, "dataset", "validate", "reordered.jsonl").stdout

    edited = "".join(lines).replace('"positive"}', '"neutral"}', 1)
    (tmp_path / "edited.jsonl").write_text(edited, encoding="utf-8")
    r = osel(tmp_path, "dataset", "validate", "edited.jsonl")
    assert "sha256:7d61554700f764014d9a4ac8faddd7de5877524a37b220171bbafc80e5ad2ae2" in r.stdout


@pytest.mark.parametrize(
    ("run", "mean", "ci"),
    [
        ("baseline.json", 0.85, (0.725, 0.95)),
        ("candidate_v2.json", 0.70, (0.55, 0.8256)),
        ("candidate_v3.json", 0.875, (0.775, 0.975)),
    ],
)
def test_run_records(ws: Path, run: str, mean: float, ci: tuple[float, float]) -> None:
    rec = json.loads((ws / run).read_text(encoding="utf-8"))
    agg = rec["aggregates"]["exact_match"]
    assert agg["mean"] == pytest.approx(mean)
    assert (agg["ci_low"], agg["ci_high"]) == pytest.approx(ci, abs=1e-4)
    assert agg["n"] == 40 and agg["n_errors"] == 0
    assert rec["dataset"]["identity"] == IDENTITY


def test_rerunning_the_baseline_gives_the_same_numbers(ws: Path, tmp_path: Path) -> None:
    again = osel(ws, "eval", "run", "config_v1.yaml", "--output", str(tmp_path / "again.json"))
    page = (SOLUTIONS / "README.md").read_text(encoding="utf-8")
    table = again.stdout[again.stdout.index("  metric "):again.stdout.index("\nSaved run")]
    assert "[0.709, 0.929]" in table and table in page
    old = json.loads((ws / "baseline.json").read_text(encoding="utf-8"))
    new = json.loads((tmp_path / "again.json").read_text(encoding="utf-8"))
    assert new["run_id"] != old["run_id"] and new["aggregates"] == old["aggregates"]


def test_compare(ws: Path) -> None:
    r = osel(ws, "compare", "baseline.json", "candidate_v2.json")
    assert r.returncode == 0
    assert "-0.1500" in r.stdout and "[-0.3000, -0.0250]  DEGRADED" in r.stdout

    r = osel(ws, "compare", "baseline.json", "candidate_v3.json")
    assert "+0.0250" in r.stdout
    assert "[-0.0500, 0.1006]  IMPROVED (CI includes 0)" in r.stdout


def test_changed_examples(ws: Path) -> None:
    script = str(SOLUTIONS / "changed_examples.py")
    out = subprocess.run(
        [sys.executable, script, "baseline.json", "candidate_v2.json"],
        cwd=ws, capture_output=True, text=True, check=True,
    ).stdout
    assert "fixed  (1): r40" in out
    assert "broken (7): r06 r09 r12 r15 r21 r27 r39" in out
    out = subprocess.run(
        [sys.executable, script, "baseline.json", "candidate_v3.json"],
        cwd=ws, capture_output=True, text=True, check=True,
    ).stdout
    assert "fixed  (2): r25 r40" in out and "broken (1): r02" in out


def test_check_exit_codes(ws: Path) -> None:
    r = osel(ws, "check", "--baseline", "baseline.json", "--current", "candidate_v2.json")
    assert r.returncode == 1
    assert "exact_match: mean degraded by 0.15 (allowed 0)" in r.stdout

    r = osel(ws, "check", "--baseline", "baseline.json", "--current", "candidate_v3.json")
    assert r.returncode == 0 and "CHECK PASSED" in r.stdout

    r = osel(ws, "check", "--baseline", "baseline.json", "--current", "candidate_v2.json",
             "--max-drop", "exact_match=0.2")
    assert r.returncode == 0

    r = osel(ws, "check", "--baseline", "nobase.json", "--current", "candidate_v2.json",
             "--missing-baseline", "warn")
    assert r.returncode == 0 and "check skipped" in r.stdout + r.stderr

    r = osel(ws, "check", "--baseline", "nobase.json", "--current", "candidate_v2.json")
    assert r.returncode == 2


def test_changed_dataset_is_not_comparable(ws: Path, tmp_path: Path) -> None:
    for f in ws.iterdir():
        if f.suffix in {".jsonl", ".yaml"}:
            shutil.copy(f, tmp_path)
    data = (tmp_path / "reviews.jsonl").read_text(encoding="utf-8")
    (tmp_path / "reviews.jsonl").write_text(
        data.replace('"positive"}', '"neutral"}', 1), encoding="utf-8"
    )
    assert osel(tmp_path, "eval", "run", "config_v2.yaml", "--output", "edited.json").returncode == 0
    r = osel(tmp_path, "check", "--baseline", str(ws / "baseline.json"), "--current", "edited.json")
    assert r.returncode == 2
    assert "runs are not comparable" in r.stdout + r.stderr
