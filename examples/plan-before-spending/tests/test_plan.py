"""The example's own checks: python -m pytest"""

import json
from pathlib import Path

import decide
import make_data
import plan
import pytest

import osel

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def runs(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for folder in ("pilot", "full"):
        for version in ("v1", "v2"):
            run = osel.run_evaluation(osel.load_config(ROOT / folder / f"prompt_{version}.yaml"))
            osel.save_run(run, f"runs/{folder}_{version}.json")


def test_committed_data_is_what_make_data_writes(tmp_path):
    make_data.main(tmp_path)
    for path in sorted(tmp_path.rglob("*.jsonl")):
        assert path.read_bytes() == (ROOT / path.relative_to(tmp_path)).read_bytes()


def test_plan_then_switch(runs, capsys):
    plan.main(["--gap", "0.05", "--questions", "700"])
    assert "20.0% disagreement     658 questions" in capsys.readouterr().out
    assert decide.main(["runs/full_v1.json", "runs/full_v2.json"]) == 0
    assert "DECISION: switch to v2." in capsys.readouterr().out


def test_no_clear_gain_keeps_v1(runs, capsys):
    plan.main(["--gap", "0.05", "--questions", "40"])
    assert decide.main(["runs/pilot_v1.json", "runs/pilot_v2.json"]) == 0
    out = capsys.readouterr().out
    assert "DECISION: keep v1." in out and "does not show" in out


def test_run_that_does_not_match_the_plan_is_refused(runs, capsys):
    plan.main(["--gap", "0.05", "--questions", "700"])
    assert json.loads(Path("plan.json").read_text(encoding="utf-8"))["questions"] == 700
    assert decide.main(["runs/pilot_v1.json", "runs/pilot_v2.json"]) == 2
    assert "STOP" in capsys.readouterr().out
