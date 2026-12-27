"""The maintainer script that finds SWE-bench ties. No network: every download is faked."""

from __future__ import annotations

import importlib.util
import io
import json
import urllib.error
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "programs/leaderboard-auditor/audit.py"
spec = importlib.util.spec_from_file_location("leaderboard_audit", SCRIPT)
assert spec and spec.loader
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)

SHA = "a" * 40


def ids(n: int, start: int = 0) -> list[str]:
    return [f"task-{i}" for i in range(start, start + n)]


def fake(monkeypatch: pytest.MonkeyPatch, files: dict[str, object]) -> None:
    def get(url: str) -> bytes:
        for end, body in files.items():
            if url.endswith(end):
                return body if isinstance(body, bytes) else json.dumps(body).encode()
        raise urllib.error.HTTPError(url, 404, "Not Found", {}, io.BytesIO())  # type: ignore[arg-type]

    monkeypatch.setattr(audit, "get", get)


def test_ties_use_the_exact_paired_test() -> None:
    rows = audit.compare(
        [
            {"folder": "20250101_a", "name": "A", "date": "20250101", "solved": ids(300)},
            {"folder": "20250101_b", "name": "B", "date": "20250101", "solved": ids(295, 5)},
            {"folder": "20250101_c", "name": "C", "date": "20250101", "solved": ids(290)},
        ]
    )
    assert [r["entry"] for r in rows] == ["A", "B", "C"]
    # B loses 5 tasks and wins none: p = 2 * 0.5**5. C loses 10 and wins none: p = 2 * 0.5**10.
    assert rows[1]["p"] == pytest.approx(0.0625) and rows[1]["tied"]
    assert rows[2]["p"] == pytest.approx(2 * 0.5**10, rel=1e-3) and not rows[2]["tied"]
    assert (rows[2]["only_first_solved"], rows[2]["only_this_solved"]) == (10, 0)


def test_reads_both_kinds_of_result_file(monkeypatch: pytest.MonkeyPatch) -> None:
    records = {t: {"resolved": i < 100} for i, t in enumerate(ids(500))}
    fake(
        monkeypatch,
        {
            "old/results/results.json": {"resolved": ids(100)},
            "new/per_instance_details.json": records,
            "new/metadata.yaml": b"info:\n  name: 'New | <b>x</b>'\n  resolved: 20.0\n",
        },
    )
    assert audit.entry(SHA, "old")["solved"] == audit.entry(SHA, "new")["solved"]
    assert not set("|<>") & set(audit.entry(SHA, "new")["name"])


@pytest.mark.parametrize(
    "files",
    [
        {"results.json": {"resolved": ids(501)}},
        {"results.json": {"resolved": []}},
        {"per_instance_details.json": {"task-1": {"resolved": True}}},
        {"results.json": {"resolved": ids(100)}, "metadata.yaml": b"info: {resolved: 52.8}"},
    ],
)
def test_refuses_data_that_cannot_be_right(monkeypatch: pytest.MonkeyPatch, files: dict[str, object]) -> None:
    fake(monkeypatch, files)
    with pytest.raises(ValueError):
        audit.entry(SHA, "x")


def test_page_names_its_source_and_its_limits(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    listing = [{"name": n, "type": "dir"} for n in ("20250101_a", "20250102_b", "20250103_c")]
    fake(
        monkeypatch,
        {
            f"ref={SHA}": listing,
            "20250101_a/results/results.json": {"resolved": ids(300)},
            "20250102_b/results/results.json": {"resolved": ids(299)},
        },
    )
    assert audit.main(["--commit", SHA, "--out", str(tmp_path)]) == 0
    text = (tmp_path / "swe-bench-ties.md").read_text(encoding="utf-8")
    assert "1 of the other 1 entries" in text and SHA in text and "2 entries read. 1 left out" in text
    assert "One run per entry" in text


def test_too_little_data_writes_nothing(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    fake(monkeypatch, {f"ref={SHA}": [{"name": "20250101_a", "type": "dir"}]})
    assert audit.main(["--commit", SHA, "--out", str(tmp_path)]) == 1
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("code,stops", [(404, False), (503, True)])
def test_only_missing_files_are_skipped(monkeypatch: pytest.MonkeyPatch, code: int, stops: bool) -> None:
    def get(url: str) -> bytes:
        if "/contents/" in url:
            return json.dumps([{"name": "20250101_a", "type": "dir"}]).encode()
        raise urllib.error.HTTPError(url, code, "no", None, io.BytesIO())  # type: ignore[arg-type]

    monkeypatch.setattr(audit, "get", get)
    if stops:
        with pytest.raises(urllib.error.HTTPError):
            audit.fetch("a" * 40)
    else:
        assert audit.fetch("a" * 40)[2] == {"20250101_a": "it has no results file"}


def test_odd_metadata_falls_back_to_the_folder_name(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(audit, "solved_tasks", lambda base: ["t"])
    monkeypatch.setattr(audit, "get", lambda url: b"info: hello")
    assert audit.entry("a" * 40, "20250101_a")["name"] == "20250101_a"
