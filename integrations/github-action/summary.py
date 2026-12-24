"""Turn osel's JSON into a Markdown table, and optionally keep one comment with it on the pull request.

  summary.py table CHECK_JSON EXACT_JSON EXIT_CODE CONFIG   prints Markdown
  summary.py comment MARKDOWN_FILE                          creates or updates this action's comment

Standard library only. The only address it contacts is the GitHub API, and only for "comment".
"""

from __future__ import annotations

import hashlib
import html
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

VERDICT = {
    0: "✅ No regression found by the configured rule",
    1: "❌ Regression by the configured rule",
    2: "⚠️ The runs could not be compared",
    3: "⚠️ osel stopped with an internal error",
}
LIMIT = 40


def load(path: str) -> dict[str, Any]:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def text(value: object) -> str:
    """Metric names come from the pull request, so they may not add Markdown, HTML, links or mentions."""
    clean = html.escape(re.sub(r"[\x00-\x1f\x7f]", " ", str(value))[:80], quote=False)
    # Entities stop Markdown and web addresses. GitHub decodes them before it links @names and #numbers,
    # but not inside <code>. The invisible space after @ stops email links.
    safe = re.sub(r"([\\`*_\[\]()|~#!@:.])", lambda m: f"&#{ord(m[1])};", clean)
    return "<code>" + safe.replace("&#64;", "&#64;&#8203;") + "</code>"


def num(value: object, sign: bool = False) -> str:
    return "n/a" if not isinstance(value, (int, float)) else f"{value:{'+' if sign else ''}.4f}"


def p_value(value: object) -> str:
    return "" if not isinstance(value, (int, float)) else "<0.001" if value < 0.001 else f"{value:.3f}"


def marker(config: str) -> str:
    return f"<!-- osel-action:{hashlib.sha256(config.encode()).hexdigest()[:12]} -->"


def table(check: dict[str, Any], exact: dict[str, Any], code: int, config: str) -> str:
    metrics = (check.get("comparison") or {}).get("metrics") or []
    verdict = VERDICT.get(code, VERDICT[3])
    if code == 0 and not metrics:  # for example, no baseline yet
        verdict = "⚠️ Nothing was compared"
    out = [marker(config), "### osel regression check", "", f"**{verdict}**", ""]
    exact_p = {m.get("metric"): m.get("mcnemar_p") for m in exact.get("metrics") or []}
    if metrics:
        out += [
            "<details open><summary>Results per metric</summary>",
            "",
            "| Metric | Baseline | Current | Change | 95% paired interval | McNemar p | Questions |",
            "|---|---:|---:|---:|---:|---:|---:|",
        ]
        for m in metrics[:LIMIT]:
            low, high = m.get("paired_ci_low"), m.get("paired_ci_high")
            interval = "n/a" if low is None or high is None else f"{num(low, True)} to {num(high, True)}"
            out.append(
                f"| {text(m.get('metric'))} | {num(m.get('baseline_mean'))} | {num(m.get('current_mean'))} | {num(m.get('delta'), True)} | {interval} | "  # noqa: E501
                f"{p_value(exact_p.get(m.get('metric'))) or '–'} | {m.get('paired_n', 'n/a')} |"
            )
        if len(metrics) > LIMIT:
            out.append(f"\n{len(metrics) - LIMIT} more metrics are in the job log.")
        out += [
            "",
            "An interval that includes 0 means that luck could explain the change. It does not prove that nothing changed. "  # noqa: E501
            "The exact McNemar p-value is shown only for metrics scored 0 or 1. "
            "The interval is a bootstrap and the p-value is a separate exact test, so they can disagree near the borderline. "  # noqa: E501
            "The check does not use the p-value.",
            "",
            "</details>",
        ]
    else:
        out.append("There is no table to show. The job log has the reason.")
    return "\n".join([*out, "", "<sub>Checked with [osel](https://github.com/orridian/osel)</sub>", ""])


def api(method: str, path: str, body: dict[str, Any] | None = None) -> Any:
    base = os.environ.get("GITHUB_API_URL", "https://api.github.com")
    req = urllib.request.Request(  # noqa: S310  GitHub API address set by the runner
        f"{base}{path}",
        method=method,
        data=None if body is None else json.dumps(body).encode(),
        headers={
            "Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
            "Accept": "application/vnd.github+json",
            "Content-Type": "application/json",
            "User-Agent": "osel-action",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as r:  # noqa: S310
        return json.loads(r.read() or b"null")


def comment(body: str) -> str:
    event = load(os.environ.get("GITHUB_EVENT_PATH", ""))
    number = (event.get("pull_request") or {}).get("number")
    if not number:
        return "not a pull request, so no comment was posted"
    repo, mark = os.environ["GITHUB_REPOSITORY"], body.splitlines()[0]
    for page in range(1, 11):
        found = api("GET", f"/repos/{repo}/issues/{int(number)}/comments?per_page=100&page={page}")
        for c in found:
            if c["body"].startswith(mark) and c["user"]["type"] == "Bot":
                api("PATCH", f"/repos/{repo}/issues/comments/{c['id']}", {"body": body})
                return "the comment was updated"
        if len(found) < 100:
            break
    api("POST", f"/repos/{repo}/issues/{int(number)}/comments", {"body": body})
    return "the comment was posted"


def main(argv: list[str]) -> int:
    match argv:
        case ["table", check, exact, code, config]:
            sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
            print(table(load(check), load(exact), int(code), config))
        case ["comment", path]:
            # A comment is a convenience: it never changes the result of the check.
            try:
                print(comment(Path(path).read_text(encoding="utf-8")))
            except urllib.error.HTTPError as e:
                why = (
                    "add 'pull-requests: write' to the job's permissions; pull requests from forks cannot be commented on"  # noqa: E501
                    if e.code in (401, 403, 404)
                    else f"GitHub answered {e.code}"
                )
                print(f"::notice::osel could not comment on the pull request: {why}")
            except (OSError, KeyError, ValueError) as e:
                print(f"::notice::osel could not comment on the pull request: {type(e).__name__}")
        case _:
            print(__doc__)
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
